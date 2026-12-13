"""Official source: hamdan.ae (website of H.H. Sheikh Hamdan bin Mohammed) — media gallery + news articles.

An "event" is one official story: its title and date, its video (a YouTube upload by the official channel, or an
mp4 hosted on hamdan.ae), its photos (full-resolution, asset.hamdan.ae) and its article text (Arabic, official).
No account or key is needed; the same public API the website itself uses is called politely and sparingly.
"""
from __future__ import annotations

import html
import json
import os
import logging
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

import requests

from .config import STATE_DIR

log = logging.getLogger("lane.hamdan")

BASE = "https://hamdan.ae"
UA = "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/140.0 Safari/537.36"
EVENTS_FILE = STATE_DIR / "events.json"
ARTICLES_DIR = STATE_DIR / "articles"


class SourceError(Exception):
    pass


def _norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def _parse_date(s: str) -> str:
    for fmt in ("%d %B, %Y", "%d %B %Y", "%d %b, %Y"):
        try:
            return datetime.strptime(s.strip(), fmt).date().isoformat()
        except (ValueError, AttributeError):
            continue
    return ""


def _clean_html(v) -> str:
    if not isinstance(v, str):
        return ""
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", v))).strip()


def _youtube_id(url: str) -> str | None:
    m = re.search(r"(?:embed/|watch\?v=|youtu\.be/)([A-Za-z0-9_-]{11})", url or "")
    return m.group(1) if m else None


class Library:
    """Private footage library: GitHub releases holding copies of the official YouTube videos (<id>.mp4).
    GitHub's servers are blocked by YouTube, but can always read from GitHub.
    A release holds at most 1000 files, so the library spans releases tagged footage, footage-2, footage-3, ...;
    reads look in all of them, uploads go to the first one with room (a new one is created when all are full)."""

    MAX_ASSETS = 1000

    def __init__(self, repo: str, token: str) -> None:
        self.repo, self.token = repo, token
        self._assets: dict[str, int] | None = None
        self._releases: dict[str, tuple[int, int]] = {}      # tag -> (release id, number of files)

    def _api(self, url: str, **kw) -> requests.Response:
        h = {"Authorization": f"Bearer {self.token}", "X-GitHub-Api-Version": "2022-11-28", **kw.pop("headers", {})}
        return requests.get(url, headers=h, timeout=60, **kw)

    @staticmethod
    def _tag(n: int) -> str:
        return "footage" if n == 1 else f"footage-{n}"

    def assets(self) -> dict[str, int]:
        if self._assets is None:
            self._assets = {}
            for n in range(1, 50):
                tag = self._tag(n)
                rel = self._api(f"https://api.github.com/repos/{self.repo}/releases/tags/{tag}")
                if rel.status_code != 200:
                    break
                rid, count = rel.json()["id"], 0
                for page in range(1, 30):
                    r = self._api(f"https://api.github.com/repos/{self.repo}/releases/{rid}/assets",
                                  params={"per_page": 100, "page": page})
                    batch = r.json() if r.status_code == 200 else []
                    self._assets.update({a["name"]: a["id"] for a in batch})
                    count += len(batch)
                    if len(batch) < 100:
                        break
                self._releases[tag] = (rid, count)
            log.info("footage library: %d videos in %d release(s)", len(self._assets), len(self._releases))
        return self._assets

    def _release_with_room(self) -> int | None:
        for tag, (rid, count) in self._releases.items():
            if count < self.MAX_ASSETS:
                return rid
        tag = self._tag(len(self._releases) + 1)
        r = requests.post(f"https://api.github.com/repos/{self.repo}/releases",
                          headers={"Authorization": f"Bearer {self.token}", "X-GitHub-Api-Version": "2022-11-28"},
                          json={"tag_name": tag, "name": tag, "body": "Footage library (continued)."}, timeout=60)
        if r.status_code != 201:
            log.warning("could not create library release %s: %s %s", tag, r.status_code, r.text[:200])
            return None
        self._releases[tag] = (r.json()["id"], 0)
        log.info("footage library: new release %s", tag)
        return r.json()["id"]

    def upload(self, name: str, path: Path) -> bool:
        """Add a video to the library (used for Instagram clips, whose links expire after a few days)."""
        if name in self.assets():
            return True
        rid = self._release_with_room()
        if rid is None:
            return False
        h = {"Authorization": f"Bearer {self.token}", "X-GitHub-Api-Version": "2022-11-28",
             "Content-Type": "video/mp4"}
        with open(path, "rb") as f:
            r = requests.post(f"https://uploads.github.com/repos/{self.repo}/releases/{rid}/assets",
                              params={"name": name}, headers=h, data=f, timeout=600)
        if r.status_code == 201:
            self._assets[name] = r.json()["id"]
            tag = next(t for t, (i, _) in self._releases.items() if i == rid)
            self._releases[tag] = (rid, self._releases[tag][1] + 1)
            return True
        log.warning("library upload of %s failed: %s %s", name, r.status_code, r.text[:200])
        return False

    # ---- photo mirror: hamdan.ae blocks GitHub's servers, so photos are copied (zips) by tools/mirror_photos.py ----
    PHOTO_TAG = "photos"

    @staticmethod
    def photo_name(url: str) -> str:
        import hashlib
        return hashlib.sha1(url.encode("utf-8")).hexdigest()[:20] + ".jpg"

    def _photo_assets(self) -> dict[str, int]:
        if getattr(self, "_photo_idx", None) is None:
            self._photo_idx, self._photo_map = {}, {}
            try:
                r = self._api(f"https://api.github.com/repos/{self.repo}/releases/tags/{self.PHOTO_TAG}")
                if r.status_code == 200:
                    rid = r.json()["id"]
                    a = self._api(f"https://api.github.com/repos/{self.repo}/releases/{rid}/assets?per_page=100").json()
                    self._photo_idx = {x["name"]: x["id"] for x in a}
                    if "index.json" in self._photo_idx:
                        d = self._api(f"https://api.github.com/repos/{self.repo}/releases/assets/{self._photo_idx['index.json']}",
                                      headers={"Accept": "application/octet-stream"})
                        self._photo_map = d.json()
            except Exception as e:  # noqa: BLE001 — the mirror is a fallback only
                log.warning("photo mirror unavailable: %s", e)
        return self._photo_idx

    def photo(self, url: str, dest: Path) -> bool:
        """Photo from the mirror zip (False when it is not mirrored)."""
        import io
        import zipfile
        self._photo_assets()
        name = self.photo_name(url)
        zname = self._photo_map.get(name)
        aid = self._photo_idx.get(zname or "")
        if not aid:
            return False
        cache = getattr(self, "_zips", None)
        if cache is None:
            cache = self._zips = {}
        if zname not in cache:
            r = self._api(f"https://api.github.com/repos/{self.repo}/releases/assets/{aid}",
                          headers={"Accept": "application/octet-stream"})
            if r.status_code != 200:
                return False
            cache[zname] = r.content
        with zipfile.ZipFile(io.BytesIO(cache[zname])) as z:
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(z.read(name))
        return dest.stat().st_size > 20_000

    def fetch(self, name: str, dest: Path) -> bool:
        aid = self.assets().get(name)
        if not aid:
            return False
        dest.parent.mkdir(parents=True, exist_ok=True)
        with self._api(f"https://api.github.com/repos/{self.repo}/releases/assets/{aid}",
                       headers={"Accept": "application/octet-stream"}, stream=True) as r:
            if r.status_code != 200:
                return False
            with open(dest, "wb") as f:
                for chunk in r.iter_content(1 << 20):
                    f.write(chunk)
        return dest.stat().st_size > 50_000


class Hamdan:
    def __init__(self, library: Library | None = None) -> None:
        self.s = requests.Session()
        self.s.headers["User-Agent"] = UA
        self.s.max_redirects = 6          # the site answers GitHub's servers with an endless redirect: give up fast
        self._warm = False
        self.library = library
        self.blocked: set[str] = set()    # hosts that looped this run ("site", "assets"): never asked again this run
        self._loops: dict[str, int] = {}

    def _looped(self, host: str, limit: int = 2) -> None:
        """A redirect loop means this machine is refused (not that one page is broken). After `limit` loops the host
        is skipped for the rest of the run, so 30 Shorts never wait 20 s per photo for an answer that cannot come."""
        self._loops[host] = self._loops.get(host, 0) + 1
        if self._loops[host] >= limit and host not in self.blocked:
            self.blocked.add(host)
            log.warning("hamdan.ae (%s) keeps redirecting: skipped for the rest of this run; the library copy is used", host)

    def _post(self, path: str, body: dict, referer: str = "/en/media-gallery"):
        if "site" in self.blocked:
            raise SourceError("hamdan.ae is not reachable from this machine (redirect loop) this run")
        if not self._warm:
            # The warm-up page only collects cookies; the API also answers without it. So a failed warm-up is no
            # longer fatal (run 49078393962: 'Exceeded 30 redirects' here stopped the whole sync): the API is tried.
            try:
                self.s.get(BASE + referer, timeout=30)
            except requests.RequestException as e:
                log.warning("hamdan.ae %s warm-up failed (%s); trying the API without it", referer, e)
            self._warm = True
        hdr = {"Content-Type": "application/json", "Referer": BASE + referer, "Origin": BASE}
        last = None
        for attempt in range(3):
            try:
                r = self.s.post(BASE + path, data=json.dumps(body), headers=hdr, timeout=60)
                r.raise_for_status()
                return r.json()
            except requests.TooManyRedirects as e:      # refused, not busy: waiting and retrying cannot help
                self._looped("site", limit=1)
                raise SourceError(f"hamdan.ae {path} failed: {e}") from e
            except (requests.RequestException, ValueError) as e:
                last = e
                time.sleep(5 * (attempt + 1))
        raise SourceError(f"hamdan.ae {path} failed: {last}")

    # ---- catalogue ---------------------------------------------------------------------------------------
    def _gallery_page(self, kind: str, page: int, size: int = 50) -> list[dict]:
        body = {"pageCount": str(size), "pageIndex": str(page), "lang": "en", "mediaType": kind, "title": "",
                "listname": "MediaGallery"}
        return self._post("/api/MediaGallery/AllMediaItems", body).get("CommonReturnObject") or []

    def sync(self, events: dict[str, dict], full: bool = False) -> int:
        """Merge the gallery into `events` (keyed by normalised title). Returns how many events are new.
        Walks pages newest-first and stops after a page with nothing new, unless `full`."""
        added = 0
        for kind in ("Video", "Image"):
            for page in range(1, 80):
                items = self._gallery_page(kind, page)
                if not items:
                    break
                fresh = 0
                for it in items:
                    key = _norm_title(it.get("Title"))
                    if not key:
                        continue
                    ev = events.get(key)
                    if ev is None:
                        ev = events[key] = {"title": it.get("Title", "").strip(), "date": _parse_date(it.get("Date", "")),
                                            "video": None, "photos": [], "news_id": None}
                        added += 1
                    before = json.dumps(ev, sort_keys=True)
                    for vm in it.get("viewMedia") or []:
                        url = (vm.get("Url") or "").strip()
                        if not url:
                            continue
                        if kind == "Video":
                            yid = _youtube_id(url)
                            if yid:
                                ev["video"] = {"kind": "youtube", "ref": yid}
                            elif url.lower().endswith(".mp4"):
                                ev["video"] = {"kind": "mp4", "ref": url.replace("//CPDAssets", "/CPDAssets")}
                        else:
                            url = url.replace("//CPDAssets", "/CPDAssets")
                            if url not in ev["photos"]:
                                ev["photos"].append(url)
                            m = re.search(r"/News/\d{4}/(\d+)/", url)
                            if m and not ev.get("news_id"):
                                ev["news_id"] = m.group(1)
                    if json.dumps(ev, sort_keys=True) != before:
                        fresh += 1
                if not fresh and not full:
                    break
                time.sleep(0.7)
        return added

    # ---- article ----------------------------------------------------------------------------------------
    def article(self, news_id: str) -> dict:
        """Official article (Arabic) — cached in state/articles so each one is fetched once."""
        cache = ARTICLES_DIR / f"{news_id}.json"
        if cache.exists():
            return json.loads(cache.read_text(encoding="utf-8"))
        d = self._post("/api/Master/GetItemDetails", {"listName": "News", "title": str(news_id)},
                       referer=f"/en/latest-news/{news_id}")
        art = {"id": str(news_id), "title_ar": _clean_html(d.get("Title")),
               "brief": _clean_html(d.get("briefDescription")), "text": _clean_html(d.get("textContent"))[:6000],
               "photos": [m.get("Url") for m in d.get("viewMedia") or [] if m.get("Url")]}
        ARTICLES_DIR.mkdir(parents=True, exist_ok=True)
        cache.write_text(json.dumps(art, ensure_ascii=False, indent=1), encoding="utf-8")
        return art

    # ---- downloads --------------------------------------------------------------------------------------
    def download_photo(self, url: str, dest: Path) -> Path:
        if dest.exists() and dest.stat().st_size > 20_000:
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        if self.library and self.library.photo(url, dest):      # mirror first: the website blocks GitHub's servers
            return dest
        if "assets" in self.blocked:
            raise SourceError("photo not in the library mirror and hamdan.ae is not reachable this run")
        try:
            r = self.s.get(url, timeout=90)
        except requests.TooManyRedirects as e:
            self._looped("assets")
            raise SourceError(f"photo unreachable (redirect loop): {url}") from e
        r.raise_for_status()
        if len(r.content) < 20_000:
            raise SourceError(f"photo too small: {url}")
        dest.write_bytes(r.content)
        return dest

    def download_video(self, video: dict, dest: Path, cookies: Path | None = None) -> Path:
        """Best quality up to 1080p, picture only (the original sound is never used)."""
        if dest.exists() and dest.stat().st_size > 200_000:
            return dest
        dest.parent.mkdir(parents=True, exist_ok=True)
        if video["kind"] == "mp4":
            with self.s.get(video["ref"], stream=True, timeout=120) as r:
                r.raise_for_status()
                with open(dest, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
            return dest
        if self.library and self.library.fetch(f"{video['ref']}.mp4", dest):
            return dest
        if os.environ.get("GITHUB_ACTIONS") == "true":
            # YouTube blocks GitHub's machines: a download here only fails slowly (up to 15 min each)
            raise SourceError("not in the footage library (YouTube downloads are blocked on GitHub)")
        cmd = ["yt-dlp", "--no-warnings", "--no-playlist", "-q", "--js-runtimes", "node", "--retries", "3",
               "-f", "bv*[height<=1080][vcodec^=avc1]/bv*[height<=1080]/b[height<=1080]/b",
               "--merge-output-format", "mp4", "--remux-video", "mp4", "-o", str(dest),
               f"https://www.youtube.com/watch?v={video['ref']}"]
        if cookies and cookies.exists():
            cmd[1:1] = ["--cookies", str(cookies)]
        p = subprocess.run(cmd, capture_output=True, text=True, timeout=900)
        if p.returncode != 0 or not dest.exists():
            msg = (p.stderr or p.stdout or "").strip().splitlines()
            raise SourceError(f"video download failed: {msg[-1] if msg else p.returncode}")
        return dest


def load_events() -> dict[str, dict]:
    return json.loads(EVENTS_FILE.read_text(encoding="utf-8")) if EVENTS_FILE.exists() else {}


def save_events(events: dict[str, dict]) -> None:
    EVENTS_FILE.parent.mkdir(parents=True, exist_ok=True)
    tmp = EVENTS_FILE.with_suffix(".tmp")
    tmp.write_text(json.dumps(events, ensure_ascii=False, indent=1, sort_keys=True), encoding="utf-8")
    tmp.replace(EVENTS_FILE)
