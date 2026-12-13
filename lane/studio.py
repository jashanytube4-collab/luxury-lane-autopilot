"""Turns official events into finished videos centred on Prince Hamdan (Fazza).

Every Short and every episode is cut from scenes and photos where face recognition confirms he is on screen, with
the vertical crop centred on him. Episodes follow fan topics (father, horseman, poet, humble moments...) instead of
government news, because that is what Prince Hamdan's fans actually watch.

Usage bookkeeping (state/catalog.json, keyed by event):
    long         date of the episode that used it (each event is in at most one episode)
    shot_ranges  footage ranges [a, b] already used by Shorts (a Short never reuses footage another Short used)
    shorts_made  Shorts made from this event (max MAX_SHORTS_PER_EVENT, each a different moment; with
                 short.deep_cut on, long videos give up to one Short per 45 s of video)
    video_len    seconds of the event's footage (noted when it is first cut)
    last_short   date of its last Short (events rest COOLDOWN_DAYS between Shorts)
    no_hamdan    True when he is not clearly visible in its footage/photos (never used again)
"""
from __future__ import annotations

import hashlib
import logging
import random
import re
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

import yaml

from .brain import Brain, BrainError, image_b64
from .config import ASSETS_DIR
from .faceid import FaceID, Sighting, scene_presence
from .hamdan import Hamdan, SourceError
from .longform import EpisodeResult, Visuals, _scene_list, produce_episode
from .media import FFMPEG, probe, run, scene_cuts
from .short import produce, produce_moment
from .moments import moment_caption, moment_description, moment_runs as _moment_runs, moment_tags, moment_title

log = logging.getLogger("lane.studio")

MAX_SHORTS_PER_EVENT = 3     # one story is never told more than three times, each with different footage
DEEP_SECONDS_PER_SHORT = 45  # "deep cut" (see Studio.event_cap): a long video may give one Short per this many seconds
DEEP_MAX_SHORTS = 15
MIN_FACE = 0.07              # a moment is only used where his face is at least 7% of the frame height (clearly seen)
SEGMENT_PAD = 1.0            # seconds kept clear around footage a Short already used
COOLDOWN_DAYS = 7
MOMENT_SECONDS = (12.0, 17.0)
TOPIC_REST_DAYS = 9
EPISODE_EVENTS_MAX = 36   # events an episode may draw footage from (narrated chapters + spare footage)


def _slug(key: str) -> str:
    return hashlib.md5(key.encode("utf-8")).hexdigest()[:12]


def _overlaps(a: float, b: float, ranges: list) -> bool:
    return any(a < y and x < b for x, y in ranges)


def fact_bank() -> dict:
    return yaml.safe_load((ASSETS_DIR / "fazza_facts.yaml").read_text(encoding="utf-8"))


class Studio:
    def __init__(self, cfg: dict, brain: Brain, hamdan: Hamdan, work: Path, cookies: Path | None = None) -> None:
        self.cfg, self.brain, self.hamdan, self.work, self.cookies = cfg, brain, hamdan, work, cookies
        self.video_failures = 0
        self.video_successes = 0
        self.photo_misses = 0
        self.face = FaceID()
        self.bank = fact_bank()
        self._scenes: dict[Path, list] = {}      # his scenes per video, scanned once per run

    def event_cap(self, u: dict) -> int:
        """Shorts one event may give. Normally 3. When Instagram footage is thin (short.deep_cut, switched on by the
        pipeline) a LONG official video may give one Short per 45 s of video, each from a time range no Short used."""
        if self.cfg.get("short", {}).get("deep_cut") and u.get("video_len"):
            return max(MAX_SHORTS_PER_EVENT, min(DEEP_MAX_SHORTS, int(u["video_len"] // DEEP_SECONDS_PER_SHORT)))
        return MAX_SHORTS_PER_EVENT

    # ---- material --------------------------------------------------------------------------------------
    def video(self, key: str, ev: dict) -> Path | None:
        if not ev.get("video"):
            return None
        dest = self.work / "cache" / f"{_slug(key)}.mp4"
        blocked = self.video_failures >= 3 and not self.video_successes
        if ev["video"]["kind"] == "youtube" and blocked and not dest.exists():
            return None
        try:
            path = self.hamdan.download_video(ev["video"], dest, self.cookies)
            self.video_successes += 1
            return path
        except (SourceError, OSError) as e:
            self.video_failures += 1
            log.warning("video for %r unavailable: %s", ev["title"][:60], e)
            return None

    def photos(self, key: str, ev: dict, limit: int = 8) -> list[Path]:
        out = []
        self.photo_misses = 0        # photos of this event that could not be fetched (website refusing this machine)
        for i, url in enumerate(ev.get("photos", [])[:limit]):
            dest = self.work / "cache" / f"{_slug(key)}_{i}.jpg"
            try:
                out.append(self.hamdan.download_photo(url, dest))
            except Exception as e:  # noqa: BLE001 — one missing photo is fine
                self.photo_misses += 1
                log.warning("photo skipped: %s", e)
        return out

    def article_text(self, ev: dict) -> tuple[str, str]:
        if not ev.get("news_id"):
            return "", ""
        try:
            art = self.hamdan.article(ev["news_id"])
            return art.get("brief", ""), art.get("text", "")
        except SourceError as e:
            log.warning("article %s unavailable: %s", ev["news_id"], e)
            return "", ""

    def his_scenes(self, video: Path, exclude: list | None = None) -> list[tuple[float, float, Sighting]]:
        """Scenes of `video` where Prince Hamdan is clearly on screen, closest shots first."""
        if video not in self._scenes:       # the face scan of a long video is slow: once per run is enough
            timeline = self.face.scan(video)
            self._scenes[video] = [(a, b, scene_presence(timeline, a, b)) for a, b in _scene_list(video)]
        padded = [(x - SEGMENT_PAD, y + SEGMENT_PAD) for x, y in exclude or []]
        out = [(a, b, s) for a, b, s in self._scenes[video] if s.present and not _overlaps(a, b, padded)]
        out.sort(key=lambda x: -x[2].size)
        return out

    def his_photos(self, photos: list[Path]) -> list[tuple[Path, Sighting]]:
        found = [(p, self.face.photo(p)) for p in photos]
        found = [(p, s) for p, s in found if s.present]
        found.sort(key=lambda x: -x[1].size)
        return found

    def facts(self, groups: list[str] | None, n: int, rng: random.Random) -> list[str]:
        bank = self.bank["facts"]
        pool = [str(f) for g in (groups or list(bank)) for f in bank.get(g, []) if isinstance(f, str)]
        rng.shuffle(pool)
        return pool[:n]

    # ---- Shorts -----------------------------------------------------------------------------------------
    def _short_target(self, seed: int) -> float:
        s = self.cfg["short"]
        return random.Random(seed).uniform(s["min_seconds"] + 0.3, s["max_seconds"] - 1.2)

    def short_candidates(self, events: dict, usage: dict, day: str | None = None,
                         cooldown_days: int | None = None) -> list[str]:
        """Events that can still give a Short: newest first, footage before photo stories, each event resting a week
        between Shorts so a day never shows the same story twice."""
        now = datetime.now(timezone.utc).date().isoformat()
        day = day or now
        if cooldown_days is None:            # config short.cooldown_days (days a story rests between its Shorts)
            cooldown_days = int(self.cfg.get("short", {}).get("cooldown_days", COOLDOWN_DAYS))
        rest_until = _days_ago(day, cooldown_days - 1)
        vids, pics = [], []
        for k, ev in events.items():
            u = usage.get(k, {})
            if u.get("rejected") or u.get("no_hamdan") or u.get("fails", 0) >= 2:
                continue
            if u.get("last_short") and u["last_short"] >= rest_until:
                continue
            if u.get("shorts_made", 0) >= self.event_cap(u):
                continue
            if u.get("no_video_until", "") > now:
                continue
            if ev.get("video") and not u.get("video_exhausted"):
                vids.append(k)
            elif (len(ev.get("photos", [])) >= 3 and not u.get("photo_short") and u.get("no_photo_until", "") <= now
                  and not self.photos_exhausted(ev, u)):
                pics.append(k)
        key = lambda k: (events[k].get("date") or "0000", k)  # noqa: E731
        vids.sort(key=key, reverse=True)
        pics.sort(key=key, reverse=True)
        fresh = [k for k in vids + pics if (events[k].get("date") or "") >= _days_ago(now, 14)]
        # the newest human moments (visits, heroes, children...) go first: breaking-news Shorts get the most views
        from .moments import NEWS_HOOK
        fresh.sort(key=lambda k: (not ((events[k].get("date") or "") >= _days_ago(now, 3)
                                       and NEWS_HOOK.search(events[k].get("title", ""))),))
        rest = [k for k in vids + pics if k not in fresh]
        return fresh + rest

    @staticmethod
    def photos_exhausted(ev: dict, u: dict) -> bool:
        """Fewer than 3 photos show him: a photo story can never give a Short (photos and the face check never change).
        A photo-only event with video_exhausted got that flag from the same check before photo_exhausted existed
        (2026-12-13: 58 such events were re-tried in every run and filled the first 12 candidate places)."""
        return bool(u.get("photo_exhausted") or (u.get("video_exhausted") and not ev.get("video")))

    def make_short(self, key: str, ev: dict, usage: dict, recent: list[str], seed: int) -> dict | None:
        """Returns {"path", "plan", "unit", "ranges", "music", ...} or None if this event gave nothing usable."""
        u = usage.setdefault(key, {})
        rng = random.Random(seed)
        work = self.work / f"short_{_slug(key)}_{seed % 10000}"
        video = self.video(key, ev)
        items, cuts, portrait = [], [], False
        cfg = self.cfg
        long_share = float(cfg["short"].get("long_share", 0.0))   # EXP-D (owner 2026-12-07): ~30 s story Shorts
        if long_share and random.Random(seed + 7).random() < long_share:
            import copy
            cfg = copy.deepcopy(self.cfg)
            cfg["short"].update(min_seconds=int(cfg["short"].get("long_min_seconds", 25)),
                                max_seconds=int(cfg["short"].get("long_max_seconds", 33)),
                                min_narration_seconds=int(cfg["short"].get("long_min_narration", 20)))
            u["long_short"] = True
        exps = ["EXP-D-long"] if cfg is not self.cfg else []
        if video:
            info = probe(video)
            u["video_len"] = round(info["duration"])
            portrait = info["height"] > info["width"]
            scenes = self.his_scenes(video, exclude=u.get("shot_ranges", []))
            if len(scenes) < 2 or sum(b - a for a, b, _ in scenes) < 4:
                u["video_exhausted"] = True
                video = None
            else:
                cuts = scene_cuts(video, info["fps"])
                for a, b, s in sorted(scenes[:6], key=lambda x: x[0]):
                    items.append({"kind": "video", "start": a, "end": b, "focus": s.cx,
                                  "b64": image_b64(video, (a + b) / 2)})
        photos = self.his_photos(self.photos(key, ev, limit=6))
        if not items and (u.get("photo_short") or len(photos) < 3):
            if self.photo_misses and not u.get("photo_short"):
                # The photos could not be DOWNLOADED (hamdan.ae refuses GitHub's servers and the library mirror
                # does not hold them yet). That says nothing about him being in them: the event only rests two
                # days. (Before 2026-12-13 it was marked no_hamdan for ever: 82 photo stories were lost that way.)
                u["no_photo_until"] = (datetime.now(timezone.utc) + timedelta(days=2)).date().isoformat()
                return None
            u["no_hamdan" if not photos else "video_exhausted"] = True
            if photos:
                u["photo_exhausted"] = True
            return None
        for p, s in photos[: (2 if items else 5)]:
            items.append({"kind": "photo", "path": str(p), "focus": s.cx, "b64": image_b64(p)})
        if len(items) < 3:
            u["video_exhausted"] = True
            if len(photos) < 3:
                u["photo_exhausted"] = True
            return None
        brief, text = self.article_text(ev)
        question = random.Random(seed + 11).random() < float(cfg["short"].get("question_share", 0.0))
        if question:
            u["exp"] = "E8-question"   # logged in rocky/experiments.md; read 12-15
            exps.append("E8-question")
        plan = self.brain.plan_short(items, question=question, title=ev["title"], date=ev.get("date", ""), brief=brief, article=text,
                                     target=random.Random(seed).uniform(cfg["short"]["min_seconds"] + 0.3, cfg["short"]["max_seconds"] - 1.2),
                                     recent=recent, height_gt_width=portrait, facts=self.facts(None, 3, rng))
        if not plan["suitable"]:
            if not any(it["kind"] == "video" for it in items):
                u["rejected"] = {"score": plan["score"], "reason": plan.get("reject_reason", "")}
            else:
                u["video_exhausted"] = True
            return None
        self._fill_with_him(plan, items, video, work, cfg["short"]["max_seconds"])
        out = work / "short.mp4"
        res = produce(video if any(s["kind"] == "video" for s in plan["shots"]) else None, plan, cfg, work, out,
                      seed, shorten=self.brain.shorten, cuts=cuts, lengthen=self.brain.lengthen)
        ranges = [[s["start"], s["end"]] for s in plan["shots"] if s["kind"] == "video"]
        unit = f"{key}|{'v' if ranges else 'p'}{len(u.get('shot_ranges', []))}"
        return {"path": res.path, "plan": plan, "unit": unit, "ranges": ranges, "music": res.music, "work": work,
                "photo_only": not ranges, "exp": exps}

    def _voiceover(self, ev: dict, rng: random.Random, duration: float, voiced: bool) -> str:
        """True spoken commentary for a footage-only Short (facts from fazza_facts.yaml and the official article only)."""
        if not voiced:
            return ""
        try:
            brief, text = self.article_text(ev) if ev.get("news_id") else ("", "")
            words = max(22, int((duration - 1.4) * 2.3))
            return self.brain.voiceover(self.facts(None, 3, rng), text or brief, ev.get("title", ""), words)
        except Exception as e:  # noqa: BLE001 - never lose the Short over its voice-over
            log.warning("voice-over text unavailable: %s", e)
            return ""

    def _wants_voice(self, rng: random.Random, montage: bool = False) -> bool:
        sc = self.cfg.get("short", {})
        share = float(sc.get("fallback_voice_share" if montage else "moment_voice_share", 1.0))
        return rng.random() < share

    def make_toon(self, events: dict, usage: dict, cursors: dict, recent_titles: list[str], seed: int, day: str) -> dict | None:
        """An animated (cartoon) Short: needs no footage at all (lane/toon.py). None when no story is left."""
        from . import toon
        entry = toon.next_entry(self.cfg, cursors, events, usage, day, seed,
                                voiceover=lambda facts, text, title, words: self.brain.voiceover(facts, text, title, words),
                                article=self.article_text, recent_titles=recent_titles, facts=self.facts_for_toon)
        if not entry:
            return None
        work = self.work / f"toon_{seed}"
        item = toon.produce(entry, self.cfg, work, seed)
        item["entry"] = entry
        return item

    def facts_for_toon(self, n: int, rng: random.Random) -> list[str]:
        return self.facts(None, n, rng)

    def make_moment(self, key: str, ev: dict, usage: dict, recent_titles: list[str], seed: int) -> dict | None:
        """A 'moment' Short in the style of the most-viewed Fazza Shorts (5-27M views): real clips of him, 12-17 s,
        vertical and centred on his face, music only, made to loop. Returns the same dict as make_short."""
        u = usage.setdefault(key, {})
        video = self.video(key, ev)
        if not video:
            u["no_video_until"] = (datetime.now(timezone.utc) + timedelta(days=3)).date().isoformat()
            return None
        u["video_len"] = round(probe(video)["duration"])
        scenes = [x for x in self.his_scenes(video, exclude=u.get("shot_ranges", [])) if x[2].size >= MIN_FACE]
        sc = self.cfg.get("short", {})
        # quick cuts of him (2.5 s and up, at most 5 per Short) use footage that older Shorts left between moments
        runs = _moment_runs(sorted(scenes, key=lambda x: x[0]), float(sc.get("moment_min_piece", 4.0)))
        max_pieces = int(sc.get("moment_max_pieces", 3))
        if not runs:
            u["video_exhausted"] = True
            return None
        rng = random.Random(seed)
        lo, hi = MOMENT_SECONDS
        if sum(r["b"] - r["a"] for r in runs) < lo:      # not enough of him left in this video for a full moment
            u["video_exhausted"] = True
            return None
        recut = bool(u.get("recut"))     # recycled footage (its older Shorts' ranges were freed): never the old cut again
        if recut:
            runs = recut_runs(runs, rng, float(sc.get("moment_min_piece", 4.0)))
        want = round(rng.uniform(lo, hi), 2)              # a different length every time (never a robotic 16.0 s)
        picked: list[dict] = []
        jitter = {id(r): (rng.uniform(0.3, 1.0) if recut else 1.0) for r in runs}
        for r in sorted(runs, key=lambda r: -r["size"] * min(r["b"] - r["a"], 12.0) * jitter[id(r)]):
            if sum(x["b"] - x["a"] for x in picked) >= want or len(picked) == max_pieces:
                break
            if all(r["a"] >= x["b"] + 1 or r["b"] <= x["a"] - 1 for x in picked):
                picked.append(r)
        picked.sort(key=lambda r: r["a"])                  # moments in the order they happened
        have = sum(r["b"] - r["a"] for r in picked)
        if have < lo:
            return None
        shots = [{"kind": "video", "start": r["a"], "end": r["b"], "hard_end": r["b"], "focus_x": r["cx"]}
                 for r in picked]
        duration = round(min(want, have), 2)
        work = self.work / f"moment_{_slug(key)}_{seed % 10000}"
        out = work / "short.mp4"
        caption = moment_caption(ev.get("title", ""), rng)
        wants = recut or self._wants_voice(rng)        # re-used footage always carries a fresh true voice-over
        script = self._voiceover(ev, rng, duration, wants)
        if recut and not script:
            return None      # no true voice-over text available: no silent re-cut of old footage
        res = produce_moment(video, shots, self.cfg, work, out, seed, duration, caption, script, self.brain.shorten)
        fresh = (ev.get("date") or "")[:10] >= (datetime.now(timezone.utc).date() - timedelta(days=3)).isoformat()
        title = moment_title(ev.get("title", ""), recent_titles, rng, fresh_news=fresh,
                             descriptive_share=float(self.cfg["short"].get("descriptive_title_share", 0.0)))
        plan = {"title": title, "description": moment_description(ev, rng), "tags": moment_tags(ev),
                "hook_text": caption, "shots": shots}
        voiced = res.voice_engine != "none"
        ranges = [[s["start"], min(s["end"], s["start"] + duration)] for s in shots]
        unit = f"{key}|m{len(u.get('shot_ranges', []))}"
        return {"path": res.path, "plan": plan, "unit": unit, "ranges": ranges, "music": res.music, "work": work,
                "photo_only": False, "voiced": voiced}

    def make_montage(self, events: dict, usage: dict, recent_titles: list[str], seed: int,
                     remix: bool = False) -> dict | None:
        """FALLBACK moment Short (Instagram down or footage repeating): official videos are mostly ~1 minute with only
        a few seconds of him each, so the best 2-5 s of him from 3-6 DIFFERENT official videos are joined into one
        12-17 s Short. Wide 16:9 video is cropped to 9:16 around his face (never letterboxed), at source quality;
        every range used is remembered per event (shot_ranges), so no second of footage is ever used twice."""
        rng = random.Random(seed)
        lo, hi = MOMENT_SECONDS
        want = round(rng.uniform(lo, hi), 2)
        now = datetime.now(timezone.utc).date().isoformat()
        pool = [k for k, ev in events.items() if (ev.get("video") or {}).get("kind") in ("youtube", "mp4")
                and not usage.get(k, {}).get("no_hamdan") and not usage.get(k, {}).get("rejected")
                and usage.get(k, {}).get("fails", 0) < 2 and usage.get(k, {}).get("no_video_until", "") <= now
                and not usage.get(k, {}).get("remix_exhausted" if remix else "montage_exhausted")]
        pool.sort(key=lambda k: events[k].get("date") or "", reverse=True)
        pool = pool if remix else pool[:150]
        rng.shuffle(pool)
        rkey = "remix_ranges" if remix else "shot_ranges"      # remix: old footage re-cut in short new pieces
        picked: list[tuple[str, Path, dict]] = []
        total, scanned = 0.0, 0
        for k in pool:
            if total >= want or len(picked) >= (8 if remix else 6) or scanned >= (24 if remix else 14):
                break
            u = usage.setdefault(k, {})
            video = self.video(k, events[k])
            if not video:
                u["no_video_until"] = (datetime.now(timezone.utc) + timedelta(days=3)).date().isoformat()
                continue
            scanned += 1
            info = probe(video)
            u["video_len"] = round(info["duration"])
            if not 1.6 <= info["width"] / info["height"] <= 1.9:      # montage joins 16:9 pictures only
                continue
            scenes = [x for x in self.his_scenes(video, exclude=u.get(rkey, [])) if x[2].size >= MIN_FACE]
            runs = _moment_runs(sorted(scenes, key=lambda x: x[0]), min_len=1.6 if remix else 2.0)
            if not runs:
                u["remix_exhausted" if remix else "montage_exhausted"] = True
                continue
            if remix:      # a random 1.4-2.6 s piece of any scene of him: never the same piece twice, order always new
                r = rng.choice(runs)
                length = min(r["b"] - r["a"], rng.uniform(1.4, 2.6), want - total + 0.5)
                a = rng.uniform(r["a"], r["b"] - length)
            else:
                r = max(runs, key=lambda r: r["size"] * min(r["b"] - r["a"], 5.0))
                length = min(r["b"] - r["a"], 5.0, want - total + 0.5)
                mid = (r["a"] + r["b"]) / 2
                a = max(r["a"], min(mid - length / 2, r["b"] - length))
            picked.append((k, video, {"a": a, "b": a + length, "cx": r["cx"]}))
            total += length
        if total < lo or len(picked) < 3:
            return None
        work = self.work / f"montage_{seed % 100000}"
        work.mkdir(parents=True, exist_ok=True)
        parts, shots, t = [], [], 0.0
        for i, (k, video, r) in enumerate(picked):
            part = work / f"part{i}.mp4"
            run([FFMPEG, "-y", "-ss", f"{r['a']:.3f}", "-i", str(video), "-t", f"{r['b'] - r['a']:.3f}", "-an",
                 "-vf", "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,setsar=1",
                 "-c:v", "libx264", "-preset", "fast", "-crf", "12", "-pix_fmt", "yuv420p", str(part)])
            parts.append(part)
            shots.append({"kind": "video", "start": t, "end": t + (r["b"] - r["a"]), "hard_end": t + (r["b"] - r["a"]),
                          "focus_x": r["cx"]})
            t += r["b"] - r["a"]
        listing = work / "parts.txt"
        listing.write_text("".join(f"file '{p.as_posix()}'" + chr(10) for p in parts), encoding="utf-8")
        joined = work / "joined.mp4"
        run([FFMPEG, "-y", "-f", "concat", "-safe", "0", "-i", str(listing), "-c", "copy", str(joined)])
        duration = round(min(want, t - 0.05), 2)
        out = work / "short.mp4"
        caption = moment_caption("", rng)
        wants = self._wants_voice(rng, montage=True)
        script = self._voiceover({}, rng, duration, wants)
        if wants and not script:
            return None      # no true voice-over text available: skip rather than publish a silent re-cut
        res = produce_moment(joined, shots, self.cfg, work, out, seed, duration, caption, script, self.brain.shorten)
        title = moment_title("", recent_titles, rng)
        voiced = res.voice_engine != "none"
        plan = {"title": title, "description": moment_description({}, rng), "tags": moment_tags({}),
                "hook_text": caption, "shots": shots, "script": script or ""}
        sources = {k: [[r["a"], r["b"]]] for k, _, r in picked}
        unit = f"montage|{'+'.join(sorted(_slug(k) for k in sources))}|{len(usage.get('_montages', []))}"
        return {"path": res.path, "plan": plan, "unit": unit, "ranges": [], "music": res.music, "work": work,
                "photo_only": False, "voiced": voiced, "sources": sources, "range_key": rkey}

    def _fill_with_him(self, plan: dict, items: list[dict], video: Path | None, work: Path, need: float) -> None:
        """Make sure there is enough footage OF HIM for the whole Short: shots never run past the end of his scene,
        so any shortfall is filled with stills of him (frames from his own scenes, or his photos) with camera moves."""
        have = sum(min(s.get("hard_end", s["end"]), s["start"] + 4.5) - s["start"] if s["kind"] == "video" else 4.4
                   for s in plan["shots"])
        extra = [it for it in items if it["kind"] == "photo" and all(it["path"] != s.get("path") for s in plan["shots"])]
        grabs = [it for it in items if it["kind"] == "video"]
        k = 0
        while have < need + 1.0 and (extra or (video and k < len(grabs))):
            if extra:
                it = extra.pop(0)
                plan["shots"].append({"kind": "photo", "path": it["path"], "seconds": 3.4, "focus_x": it["focus"]})
            else:
                it = grabs[k]
                frame = work / f"still_{k}.jpg"
                work.mkdir(parents=True, exist_ok=True)
                run([FFMPEG, "-y", "-v", "error", "-ss", f"{(it['start'] + it['end']) / 2:.2f}", "-i", str(video),
                     "-frames:v", "1", "-q:v", "2", str(frame)])
                plan["shots"].insert(min(len(plan["shots"]), 2 * k + 1),
                                     {"kind": "photo", "path": str(frame), "seconds": 3.4, "focus_x": it["focus"]})
                k += 1
            have += 4.4

    # ---- long-form ---------------------------------------------------------------------------------------
    def choose_topic(self, events: dict, usage: dict, topics_used: dict, day: date
                     ) -> tuple[dict, list[str]]:
        """Today's fan topic and the events for it (unused in any episode, newest first)."""
        topics = self.bank["topics"]
        start = day.toordinal() % len(topics)
        recent = {t for t, d in topics_used.items() if d >= (day - timedelta(days=TOPIC_REST_DAYS)).isoformat()}
        order = [topics[(start + i) % len(topics)] for i in range(len(topics))]
        order = [t for t in order if t["id"] not in recent] + [t for t in order if t["id"] in recent]
        pool = {k: e for k, e in events.items()
                if not usage.get(k, {}).get("long") and not usage.get(k, {}).get("no_hamdan") and e.get("news_id")
                and (e.get("video") or len(e.get("photos", [])) >= 3)}
        for topic in order:
            kws = [k.lower() for k in topic.get("keywords", [])]
            cands = [k for k, e in pool.items()
                     if not kws or any(re.search(r"\b" + re.escape(w) + r"\b", e["title"].lower()) for w in kws)]
            cands.sort(key=lambda k: (bool(pool[k].get("video")), pool[k].get("date", "")), reverse=True)
            if len(cands) >= 6:
                return topic, cands[:EPISODE_EVENTS_MAX]
        raise BrainError("not enough unused events for an episode")

    def make_episode(self, topic: dict, candidates: list[str], events: dict, usage: dict, seed: int,
                     chapters_wanted: int = 6) -> tuple[EpisodeResult, list[str]]:
        rng = random.Random(seed)
        work = self.work / f"episode_{seed % 100000}"
        lf = self.cfg.get("longform", {})
        target_s = float(lf.get("target_minutes", 9.5)) * 60
        words = int(max(120, (target_s - 80) / chapters_wanted - 5) * 2.45)
        # 1) gather the material where he is on screen; keep the events with the most of him
        scored = []
        for k in candidates:
            ev = events[k]
            video = self.video(k, ev)
            scenes = [(a, b) for a, b, _ in self.his_scenes(video)] if video else []
            photos = self.his_photos(self.photos(k, ev, limit=12))
            seconds = sum(b - a for a, b in scenes)
            if not photos and seconds < 8:
                usage.setdefault(k, {})["no_hamdan"] = True
                continue
            scored.append((seconds + 4 * len(photos), k, video, sorted(scenes), photos))
            # keep gathering until there is enough DIFFERENT footage of him for the whole episode (after
            # near-duplicates are removed roughly half the footage seconds remain) — nothing should repeat
            supply = sum(0.5 * sum(b - a for a, b in x[3]) + 4.5 * len(x[4]) for x in scored)
            if len(scored) >= chapters_wanted + 3 and supply >= target_s * 1.15:
                break
        scored.sort(key=lambda x: -x[0])
        # chapters with the most footage of him open the episode; photo-heavy ones come later
        chosen = sorted(scored[:chapters_wanted], key=lambda x: (-len(x[3]), events[x[1]].get("date", "")))
        if len(chosen) < 4:
            raise BrainError(f"too few events with Prince Hamdan on screen for '{topic['id']}'")
        # 2) words: one chapter per event, written from the official article + verified facts
        chapters, hero, hero_size = [], None, 0.0
        for i, (_, k, video, scenes, photos) in enumerate(chosen):
            ev = events[k]
            brief, text = self.article_text(ev)
            ch = self.brain.write_chapter(i + 1, title=ev["title"], date=_pretty_date(ev.get("date", "")),
                                          article=text or brief or ev["title"], words=words, angle=topic["angle"],
                                          facts=self.facts(topic.get("facts"), 4, rng))
            still = [p for p, _ in photos] or self.photos(k, ev, limit=4)
            if not still and scenes:   # footage-only event: a still of him from the footage for the title card
                a, b = scenes[0]
                frame = self.work / "cache" / f"{_slug(k)}_still.jpg"
                run([FFMPEG, "-y", "-v", "error", "-ss", f"{(a + b) / 2:.2f}", "-i", str(video), "-frames:v", "1",
                     "-q:v", "2", str(frame)])
                still = [frame]
            if not still:
                continue
            if photos and photos[0][1].size > hero_size:
                hero, hero_size = photos[0][0], photos[0][1].size
            chapters.append({"event_title": ev["title"], "date": _pretty_date(ev.get("date", "")).upper(),
                             "mood": _mood(topic["id"]), **ch,
                             "visuals": Visuals(video if scenes else None, scenes, still)})
        if len(chapters) < 4:
            raise BrainError("too few chapters with visuals")
        package = self.brain.write_episode(topic["angle"], chapters, topic.get("title_hint", ""))
        # events that did not become chapters still give footage of him, so no chapter has to repeat a picture
        reserve = [Visuals(video if scenes else None, scenes, [p for p, _ in photos])
                   for _, k, video, scenes, photos in scored[chapters_wanted:]]
        result = produce_episode(theme=topic["angle"], chapters_in=chapters, package=package, cfg=self.cfg, work=work,
                                 seed=seed, hero=hero, reserve=reserve)
        return result, [k for _, k, *_ in chosen] + [k for _, k, *_ in scored[chapters_wanted:]]


def recut_runs(runs: list[dict], rng: random.Random, min_piece: float) -> list[dict]:
    """Recycled footage: every moment is trimmed to a random inner piece (min_piece s and up), so a re-cut never
    repeats an earlier Short's exact cut (new start, new length, new order) even though the same scenes of him may be used again."""
    out = []
    for r in runs:
        span = r["b"] - r["a"]
        if span < min_piece:
            continue
        length = rng.uniform(max(min_piece, 0.6 * span), span) if span > min_piece + 0.2 else span   # 60-100% of it
        a = r["a"] + rng.uniform(0, span - length)
        out.append({**r, "a": round(a, 3), "b": round(a + length, 3)})
    return out


def _mood(topic_id: str) -> str:
    return {"father": "elegant", "humble": "elegant", "poet": "arabian", "horseman": "arabian",
            "fitness": "modern", "future": "modern", "builder": "epic", "defence": "epic",
            "world": "epic"}.get(topic_id, "epic")


def _days_ago(today_iso: str, n: int) -> str:
    return (date.fromisoformat(today_iso) - timedelta(days=n)).isoformat()


def _pretty_date(iso: str) -> str:
    try:
        return datetime.fromisoformat(iso).strftime("%d %B %Y")
    except ValueError:
        return iso
