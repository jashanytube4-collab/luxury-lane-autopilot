"""Deep channel replication analyzer (rule 82). Local, no Claude, low RAM (streams frames, keeps tiny features only).

  python -m tools.channel_clone analyze <@handle|channel url|existing dir name> --name depth_theory [--video a.mp4 ...] [--top 3] [--offline]
  -> rocky/channels/<name>/spec.json (+ spec.md numeric tables; the interpretive summary is hand-written under '## Interpretation')

Measures: (a) topic map / title formulas / length mix, (b) thumbnails (palette, brightness, face, text mass),
(c) script structure from subtitles (hook, open loops, sections, wpm, sentence length, reveal markers),
(d) visuals from frames (shots, type mix per minute, motion, longest no-change gap, hook rules, repetition),
(e) audio (silence gaps, bed level, hit density), (f) subtitle style (burned-in presence, position).
YouTube download may be bot-blocked: falls back to thumbnails + subtitles + storyboards (coarse frames), flagged in spec['sources'].
"""
import argparse
import json
import re
import statistics as st
import subprocess
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
CH = ROOT / "rocky" / "channels"
YTDLP = "C:/yt-dlp/yt-dlp"
FPS_S = 5.0                      # analysis sample rate
HASH_BITS = 256


# ---------------------------------------------------------------- helpers
def pct(a, q, default=0.0):
    a = [x for x in a if x is not None]
    return float(np.percentile(a, q)) if a else default


def _num_stats(a):
    a = [float(x) for x in a]
    if not a:
        return {"n": 0}
    return {"n": len(a), "mean": round(float(np.mean(a)), 3), "median": round(float(np.median(a)), 3),
            "p10": round(pct(a, 10), 3), "p90": round(pct(a, 90), 3), "max": round(max(a), 3), "min": round(min(a), 3)}


def ham(a, b):
    return bin(a ^ b).count("1")


# ---------------------------------------------------------------- video features
def _features(fr, prev_g, hist_g):
    mid = cv2.resize(fr, (320, 180), interpolation=cv2.INTER_AREA)
    small = cv2.resize(mid, (160, 90), interpolation=cv2.INTER_AREA)
    g = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY)
    gm = cv2.GaussianBlur(cv2.cvtColor(mid, cv2.COLOR_BGR2GRAY), (3, 3), 0)
    mag = np.hypot(cv2.Sobel(gm, cv2.CV_32F, 1, 0), cv2.Sobel(gm, cv2.CV_32F, 0, 1)) / 4
    flat, edge = float((mag < 1.0).mean()), float((mag > 12).mean())
    sd = float(gm.std())
    g64 = cv2.resize(g, (64, 36), interpolation=cv2.INTER_AREA).astype(np.int16)
    d = float(np.abs(g64 - prev_g[-1]).mean()) if prev_g else 0.0
    ch = float((np.abs(g64 - prev_g[0]) > 20).mean()) if len(prev_g) >= 5 else 1.0
    hist = cv2.calcHist([g], [0], None, [32], [0, 256]).ravel()
    hist /= hist.sum() + 1e-9
    hd = float(cv2.compareHist(hist_g.astype(np.float32), hist.astype(np.float32), cv2.HISTCMP_BHATTACHARYYA)) if hist_g is not None else 0.0
    h17 = cv2.resize(g, (17, 16), interpolation=cv2.INTER_AREA)
    bits = (h17[:, 1:] > h17[:, :-1]).ravel()
    hv = int("".join("1" if b else "0" for b in bits), 2)
    q = (small >> 4).astype(np.int32)
    key = (q[..., 0] << 8 | q[..., 1] << 4 | q[..., 2]).ravel()
    cov8 = float(np.sort(np.bincount(key, minlength=4096))[-8:].sum() / key.size)
    lap = float(np.abs(cv2.Laplacian(g, cv2.CV_16S)).mean())
    bright = float((g > 170).mean())
    zone = small[int(90 * 0.70):int(90 * 0.97)]
    white = (zone.min(axis=2) > 205)
    wf = float(white.mean())
    cap, cap_y = False, None
    if 0.006 < wf < 0.22:
        cols = np.where(white.any(axis=0))[0]
        rows = np.where(white.any(axis=1))[0]
        if len(cols) and (cols.mean() / 160 > 0.3) and (cols.mean() / 160 < 0.7) and (cols.max() - cols.min()) > 30:
            cap = True
            cap_y = float((int(90 * 0.70) + rows.mean()) / 90)
    return g64, hist, dict(g64=g64.astype(np.uint8), flat=flat, edge=edge, sd=sd, d=d, ch=ch, hd=hd, h=hv, cov8=cov8, lap=lap, bright=bright, mean=float(g.mean()), cap=cap, cap_y=cap_y)


def classify(flat, edge, sd):
    """footage / animation / text from gradient statistics (calibrated on Depth Theory + the Abyss Archive pilot).
    Real footage has texture everywhere (many strong edges, few flat pixels); vector art has big flat/smooth areas.
    Limit: very dark smooth underwater footage looks like animation."""
    if edge > 0.15 or flat < 0.12:
        return "footage"
    if flat > 0.6 and edge < 0.012 and sd < 10:
        return "text"
    return "animation"


def analyze_video(path, fps_s=FPS_S, max_seconds=None):
    cap = cv2.VideoCapture(str(path))
    src_fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    dur = n / src_fps
    stride = max(1, int(round(src_fps / fps_s)))
    limit = n if not max_seconds else min(n, int(max_seconds * src_fps))
    S = []
    prev, hist = [], None
    i = 0
    while i < limit:
        ok, fr = cap.read()
        if not ok:
            break
        g64, hist_n, f = _features(fr, prev, hist)
        f["t"] = i / src_fps
        f["type"] = classify(f["flat"], f["edge"], f["sd"])
        S.append(f)
        prev = (prev + [g64])[-5:]
        hist = hist_n
        for _ in range(stride - 1):
            if not cap.grab():
                break
        i += stride
    cap.release()
    return _build(S, dur, "video", path)


def _build(S, dur, source, path):
    """segment samples into shots (hard cuts + sustained soft changes) and derive stable per-shot facts."""
    shots, start, ref = [], 0, 0
    for k in range(1, len(S)):
        f = S[k]
        hard = f["d"] > 16 or (f["hd"] > 0.35 and f["d"] > 7)
        soft = (not hard) and ham(f["h"], S[ref]["h"]) > 0.30 * HASH_BITS and f["d"] < 3.0 and (k - start) > 6
        if hard or soft:
            shots.append((start, k, "hard" if hard else "soft"))
            start, ref = k, k
    shots.append((start, len(S), "end"))
    out = []
    step = 1.0 / FPS_S if source == "video" else None
    for a, b, kind in shots:
        seg = S[a:b]
        t0 = seg[0]["t"]
        t1 = S[b]["t"] if b < len(S) else dur
        types = [x["type"] for x in seg]
        ty = max(set(types), key=types.count)
        mot = [x["d"] for x in seg[1:]] or [0.0]
        hs = [seg[0]["h"], seg[len(seg) // 2]["h"], seg[-1]["h"]]
        mid_s = seg[len(seg) // 2]
        out.append(dict(thumb=mid_s["g64"], sd=mid_s["sd"], t0=round(t0, 2), t1=round(t1, 2), dur=round(t1 - t0, 2), type=ty, motion=round(float(np.median(mot)), 3),
                        ch=round(float(np.median([x["ch"] for x in seg[5:]] or [1.0])), 4), hashes=hs, kind=kind))
    for f in S:
        f.pop("g64", None)
    return dict(source=source, path=str(path), duration=round(dur, 2), samples=S, shots=out)


def repeats(v, max_frac=0.07, min_gap=4.0):
    """Perceptual-hash repeated shots: pairs (earlier, later) of different shots that look alike."""
    sh = v["shots"]
    thr = int(HASH_BITS * max_frac)
    pairs = []
    for j in range(len(sh)):
        for i in range(j):
            if sh[j]["t0"] - sh[i]["t1"] < min_gap:
                continue
            if sh[i]["sd"] < 10 or sh[j]["sd"] < 10:
                continue                     # near-empty dark frames always look alike
            m = min(ham(a, b) for a in sh[i]["hashes"] for b in sh[j]["hashes"])
            if m <= thr and float(np.abs(sh[i]["thumb"].astype(np.int16) - sh[j]["thumb"].astype(np.int16)).mean()) < 9:
                pairs.append((sh[i]["t0"], sh[i]["t1"], sh[j]["t0"], sh[j]["t1"], m))
    # merge consecutive shots that repeat together (a repeated scene = one finding)
    pairs.sort(key=lambda p: (p[2], p[0]))
    merged = []
    for p in pairs:
        if merged and p[2] - merged[-1][3] < 1.0 and abs(p[0] - merged[-1][1]) < 3.0:
            m = merged[-1]
            merged[-1] = (m[0], p[1], m[2], p[3], min(m[4], p[4]))
        else:
            merged.append(p)
    return merged


def static_runs(v, ch_thr=0.012, d_thr=1.6):
    """Runs of samples with (almost) nothing changing within 1 s. Returns [(t0, t1)] of >= 1.2 s."""
    S, runs, a = v["samples"], [], None
    for k, f in enumerate(S):
        stat = f["ch"] < ch_thr and f["d"] < d_thr and k >= 5
        if stat and a is None:
            a = max(0, k - 5)
        if (not stat or k == len(S) - 1) and a is not None:
            b = k if not stat else k + 1
            t0, t1 = S[a]["t"], S[min(b, len(S) - 1)]["t"]
            if t1 - t0 >= 1.2:
                runs.append((round(t0, 2), round(t1, 2)))
            a = None
    return runs


def visual_stats(v):
    sh, dur, S = v["shots"], v["duration"], v["samples"]
    lens = [s["dur"] for s in sh]
    mix = {}
    for s in sh:
        mix[s["type"]] = mix.get(s["type"], 0) + s["dur"]
    tot = sum(mix.values()) or 1
    mix = {k: round(x / tot, 3) for k, x in mix.items()}
    per_min = []
    for m in range(int(dur // 60) + (1 if dur % 60 > 20 else 0)):
        mm = {}
        for s in sh:
            ov = max(0, min(s["t1"], (m + 1) * 60) - max(s["t0"], m * 60))
            mm[s["type"]] = mm.get(s["type"], 0) + ov
        t = sum(mm.values()) or 1
        per_min.append({k: round(x / t, 2) for k, x in mm.items()})
    hook = [s for s in sh if s["t0"] < 30]
    hook_types = {}
    for s in hook:
        hook_types[s["type"]] = hook_types.get(s["type"], 0) + min(s["t1"], 30) - s["t0"]
    ht = sum(hook_types.values()) or 1
    runs = static_runs(v)
    hook_runs = [r for r in runs if r[0] < 30]
    gaps = [s["dur"] for s in sh]
    rep = repeats(v)
    nshots = max(1, len(sh))
    rep_shots = sum(1 for _ in rep)
    return dict(
        duration=dur, n_shots=len(sh), shot_len=_num_stats(lens), cuts_per_min=round(len(sh) / (dur / 60), 2),
        type_mix=mix, type_mix_per_minute=per_min[:12],
        hook=dict(cuts_0_30=len(hook), max_shot_len=round(max([min(s["t1"], 30) - s["t0"] for s in hook] or [0]), 2),
                  type_mix={k: round(x / ht, 2) for k, x in hook_types.items()},
                  max_static_run=round(max([min(r[1], 30) - r[0] for r in hook_runs] or [0]), 2)),
        motion=_num_stats([s["motion"] for s in sh]),
        static_runs=dict(n=len(runs), longest=round(max([r[1] - r[0] for r in runs] or [0]), 2),
                         p90=round(pct([r[1] - r[0] for r in runs], 90), 2), per_min=round(len(runs) / (dur / 60), 2)),
        longest_no_cut=round(max(gaps or [0]), 2),
        new_visual_every_s=round(float(np.median(lens)) if lens else 0, 2),
        repetition=dict(repeat_groups=rep_shots, per_10min=round(rep_shots / (dur / 600), 2), share_shots=round(rep_shots / nshots, 3)),
    )


# ---------------------------------------------------------------- audio
def audio_stats(path):
    tmp = Path(tempfile.mkdtemp()) / "a.raw"
    r = subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(path), "-vn", "-ac", "1", "-ar", "8000", "-f", "s16le", str(tmp)], capture_output=True)
    if r.returncode or not tmp.exists() or tmp.stat().st_size < 16000:
        return {"available": False}
    x = np.memmap(tmp, dtype=np.int16, mode="r")
    blk = 400   # 50 ms
    nb = len(x) // blk
    rms = np.empty(nb, np.float32)
    for k in range(0, nb, 2000):
        seg = np.asarray(x[k * blk:min(nb, k + 2000) * blk], np.float32).reshape(-1, blk) / 32768.0
        rms[k:k + len(seg)] = np.sqrt((seg ** 2).mean(axis=1) + 1e-12)
    db = 20 * np.log10(rms + 1e-9)
    del x
    try:
        tmp.unlink()
        tmp.parent.rmdir()
    except OSError:
        pass
    dur = nb * 0.05
    quiet = db < -50
    gaps, a = [], None
    for k, q in enumerate(quiet):
        if q and a is None:
            a = k
        if (not q or k == nb - 1) and a is not None:
            L = (k - a) * 0.05
            if L >= 0.5 and a * 0.05 > 1.0 and k * 0.05 < dur - 1.0:
                gaps.append((round(a * 0.05, 2), round(L, 2)))
            a = None
    sm = np.convolve(db, np.ones(6) / 6, mode="same")
    jumps = np.where((sm[6:] - sm[:-6]) > 12)[0]
    hits, last = 0, -99
    for j in jumps:
        if j - last > 8:
            hits += 1
        last = j
    return dict(available=True, duration=round(dur, 1), median_db=round(float(np.median(db)), 1), floor_db=round(float(np.percentile(db, 10)), 1),
                bed_vs_speech_db=round(float(np.percentile(db, 10) - np.median(db)), 1),
                silence_gaps=dict(n=len(gaps), per_min=round(len(gaps) / (dur / 60), 2), longest=max([g[1] for g in gaps] or [0]), list=gaps[:40]),
                hits_per_min=round(hits / (dur / 60), 2))


# ---------------------------------------------------------------- script from subtitles
TS = re.compile(r"<(\d\d):(\d\d):(\d\d\.\d+)>")


def _sec(h, m, s):
    return int(h) * 3600 + int(m) * 60 + float(s)


def parse_vtt(path):
    """Words with timestamps from YouTube auto-caption VTT (inline <time><c> tags); plain-cue VTT falls back to even spacing."""
    txt = Path(path).read_text(encoding="utf-8", errors="ignore")
    words, last = [], -1.0
    for blk in re.split(r"\n\s*\n", txt):
        lines = blk.strip().splitlines()
        hdr = next((l for l in lines if "-->" in l), None)
        if not hdr:
            continue
        m = re.match(r"(\d\d):(\d\d):(\d\d\.\d+)\s*-->\s*(\d\d):(\d\d):(\d\d\.\d+)", hdr)
        t0, t1 = _sec(*m.group(1, 2, 3)), _sec(*m.group(4, 5, 6))
        body = lines[lines.index(hdr) + 1:]
        tagged = [l for l in body if TS.search(l)]
        if tagged:
            for l in tagged:
                cur = t0
                for tok in re.split(r"(<\d\d:\d\d:\d\d\.\d+>|</?c[^>]*>)", l):
                    mt = TS.fullmatch(tok or "")
                    if mt:
                        cur = _sec(*mt.groups())
                    elif tok and not tok.startswith("<"):
                        for w in tok.split():
                            if cur >= last - 0.01:
                                words.append((cur, w))
                                last = cur
        elif t1 - t0 > 0.5:
            plain = [l.strip() for l in body if l.strip() and "<" not in l]
            ws = " ".join(plain).split()
            for i, w in enumerate(ws):
                t = t0 + (t1 - t0) * i / max(1, len(ws))
                if t >= last:
                    words.append((t, w)); last = t
    return words


MARKERS = dict(
    reveal=r"^(actually|truth|reality|turns|surprisingly|incredibly)$",
    turn=r"^(but|however|until|except|yet)$",
    teaser=r"(later|moment|wait|coming up|stay|keep watching|more on that|we'll get|we will get)",
)


def script_stats(words, dur=None):
    if len(words) < 50:
        return {"available": False}
    T = [w[0] for w in words]
    dur = dur or T[-1]
    toks = [w[1] for w in words]
    sents, cur, st_t = [], [], T[0]
    for t, w in words:
        cur.append((t, w))
        if re.search(r"[.?!]['\")]?$", w) and len(cur) >= 2:
            sents.append(cur); cur = []
    if cur:
        sents.append(cur)
    slen = [len(s) for s in sents]
    qs = [s for s in sents if s[-1][1].endswith("?")]
    gaps = [(T[i + 1] - T[i], T[i + 1]) for i in range(len(T) - 1)]
    major = [(round(t, 1)) for g, t in gaps if g >= 1.5]
    minor = [t for g, t in gaps if g >= 0.9]
    sect = np.diff([0] + major + [dur]).tolist()
    wpm_min = []
    for m in range(int(dur // 60)):
        wpm_min.append(sum(1 for t in T if m * 60 <= t < (m + 1) * 60))
    low = [w.lower().strip(".,!?\"'") for w in toks]
    first = lambda f: next((round(T[i], 1) for i in range(len(T)) if f(i)), None)
    turn_t = [round(T[i], 1) for i in range(len(T)) if re.match(MARKERS["turn"], low[i])]
    reveal_t = [round(T[i], 1) for i in range(len(T)) if re.match(MARKERS["reveal"], low[i])]
    text = " ".join(low)
    teasers = [m.start() for m in re.finditer(MARKERS["teaser"], text)]
    speaking = max(1.0, sum(min(g, 0.6) for g, _ in gaps) + 0.3)
    hook_end = next((round(s[-1][0], 1) for s in sents if re.search(r"(welcome|in this video|today we|let's|let us|this video)", " ".join(x[1].lower() for x in s))), None)
    return dict(
        available=True, words=len(words), wpm=round(len(words) / (dur / 60), 1), wpm_speaking=round(len(words) / (speaking / 60), 1),
        wpm_per_minute=wpm_min[:15], sentence_len=_num_stats(slen),
        first_question_s=first(lambda i: toks[i].endswith("?")), first_turn_s=first(lambda i: re.match(MARKERS["turn"], low[i]) is not None),
        first_number_s=first(lambda i: re.search(r"\d", toks[i]) is not None or low[i] in ("million", "billion", "thousand", "hundred")),
        questions=dict(n=len(qs), per_10min=round(len(qs) / (dur / 600), 1)),
        turn_words_per_min=round(len(turn_t) / (dur / 60), 2), reveal_words=reveal_t[:20],
        open_loop_teasers=dict(n=len(teasers), per_10min=round(len(teasers) / (dur / 600), 1)),
        hook_end_s=hook_end, pauses_ge_0_9s_per_min=round(len(minor) / (dur / 60), 2), section_breaks_ge_1_5s=len(major),
        section_len_s=_num_stats(sect), opening_text=" ".join(toks[:60]),
    )


# ---------------------------------------------------------------- thumbnails
def thumb_stats(files):
    rows = []
    try:
        face = cv2.CascadeClassifier(cv2.data.haarcascades + "haarcascade_frontalface_default.xml")
    except Exception:           # OpenCV 5 build without objdetect cascade: face rate unknown, not guessed
        face = None
    sheet = []
    for f in files:
        im = cv2.imread(str(f))
        if im is None:
            continue
        im = cv2.resize(im, (320, 180))
        g = cv2.cvtColor(im, cv2.COLOR_BGR2GRAY)
        hsv = cv2.cvtColor(im, cv2.COLOR_BGR2HSV)
        px = im.reshape(-1, 3).astype(np.float32)
        _, lab, cen = cv2.kmeans(px, 4, None, (cv2.TERM_CRITERIA_EPS + cv2.TERM_CRITERIA_MAX_ITER, 10, 1.0), 2, cv2.KMEANS_PP_CENTERS)
        share = np.bincount(lab.ravel(), minlength=4) / len(lab)
        pal = [("#%02x%02x%02x" % tuple(int(c) for c in cen[i][::-1]), round(float(share[i]), 2)) for i in np.argsort(-share)]
        faces = face.detectMultiScale(g, 1.2, 5, minSize=(30, 30)) if face is not None else []
        br = g > 200
        gh, gw = br.shape
        grid = [[round(float(br[r * gh // 3:(r + 1) * gh // 3, c * gw // 3:(c + 1) * gw // 3].mean()), 3) for c in range(3)] for r in range(3)]
        sat = hsv[..., 1] > 120
        accent = None
        if sat.mean() > 0.01:
            hh = hsv[..., 0][sat & (hsv[..., 2] > 100)]
            if len(hh):
                accent = int(np.bincount((hh // 10).astype(int), minlength=18).argmax()) * 20   # hue 0-360
        rows.append(dict(file=Path(f).name, brightness=round(float(g.mean()), 1), contrast=round(float(g.std()), 1),
                         dark_share=round(float((g < 50).mean()), 2), bright_share=round(float(br.mean()), 3),
                         palette=pal, faces=int(len(faces)), bright_grid_3x3=grid, accent_hue=accent,
                         edge_density=round(float((cv2.Canny(g, 80, 160) > 0).mean()), 3)))
        sheet.append(im)
    if not rows:
        return {"available": False}
    agg = dict(available=True, n=len(rows), brightness=_num_stats([r["brightness"] for r in rows]),
               contrast=_num_stats([r["contrast"] for r in rows]), dark_share=_num_stats([r["dark_share"] for r in rows]),
               face_rate=round(sum(1 for r in rows if r["faces"]) / len(rows), 2) if face is not None else None,
               bright_mass_grid=np.round(np.mean([r["bright_grid_3x3"] for r in rows], axis=0), 3).tolist(),
               edge_density=_num_stats([r["edge_density"] for r in rows]),
               accent_hues=sorted({r["accent_hue"] for r in rows if r["accent_hue"] is not None}), items=rows)
    return agg, sheet


def contact_sheet(imgs, out, cols=4):
    if not imgs:
        return
    while len(imgs) % cols:
        imgs.append(np.zeros_like(imgs[0]))
    rows = [np.hstack(imgs[i:i + cols]) for i in range(0, len(imgs), cols)]
    cv2.imwrite(str(out), np.vstack(rows), [cv2.IMWRITE_JPEG_QUALITY, 85])


# ---------------------------------------------------------------- topics
def title_stats(items):
    """items: [{title, views, minutes}]"""
    it = [x for x in items if x.get("views")]
    if not it:
        return {"available": False}
    views = [x["views"] for x in it]
    med = float(np.median(views))
    outl = sorted([x for x in it if x["views"] >= 2 * med], key=lambda x: -x["views"])
    heads = {}
    for x in it:
        h = " ".join(re.sub(r"[^\w' ]", "", x["title"]).lower().split()[:4])
        heads.setdefault(h, []).append(x["views"])
    forms = sorted(((h, len(v), int(np.median(v))) for h, v in heads.items() if len(v) >= 2), key=lambda z: -z[1])
    tl = [len(x["title"].split()) for x in it]
    mins = [x["minutes"] for x in it if x.get("minutes")]
    return dict(available=True, n=len(it), median_views=int(med), mean_views=int(np.mean(views)), best=[(x["title"], x["views"]) for x in outl[:8]],
                outlier_rule="views >= 2x median", title_formulas=forms[:8], title_words=_num_stats(tl),
                has_you=round(sum(1 for x in it if re.search(r"\byou", x["title"], re.I)) / len(it), 2),
                has_question=round(sum(1 for x in it if "?" in x["title"]) / len(it), 2),
                has_number=round(sum(1 for x in it if re.search(r"\d", x["title"])) / len(it), 2),
                caps_words=round(float(np.mean([sum(1 for w in x["title"].split() if w.isupper() and len(w) > 1) / max(1, len(x["title"].split())) for x in it])), 2),
                minutes=_num_stats(mins), views_by_length=[(x["minutes"], x["views"]) for x in it if x.get("minutes")][:30])


def fetch_titles(target, n=40):
    r = subprocess.run([YTDLP, "--flat-playlist", "-J", "--playlist-end", str(n), "--no-warnings", target.rstrip("/") + "/videos"], capture_output=True, text=True, timeout=180)
    if r.returncode:
        return []
    j = json.loads(r.stdout)
    return [dict(id=e["id"], title=e.get("title", ""), views=e.get("view_count"), minutes=round((e.get("duration") or 0) / 60, 1))
            for e in j.get("entries", []) if e.get("id")]


def parse_digest(path):
    items = []
    for l in Path(path).read_text(encoding="utf-8").splitlines():
        m = re.match(r"-\s+(\d+)\s*\|\s*([\d.]+)\s*\|\s*(.+)", l)
        if m:
            items.append(dict(title=m.group(3).strip(), views=int(m.group(1)), minutes=float(m.group(2))))
    return items


def try_download(vid, outdir, height=360):
    outdir.mkdir(parents=True, exist_ok=True)
    out = outdir / f"{vid}.mp4"
    if out.exists():
        return out
    r = subprocess.run([YTDLP, "-f", f"bv*[height<={height}][ext=mp4]+ba[ext=m4a]/b[height<={height}]/b", "--merge-output-format", "mp4", "--no-warnings",
                        "-o", str(out), f"https://www.youtube.com/watch?v={vid}"], capture_output=True, text=True, timeout=900)
    return out if out.exists() and out.stat().st_size > 50000 else None


# ---------------------------------------------------------------- spec
def merge_visual(stats):
    """Combine per-video visual stats into targets (the strictest sensible bound across reference videos)."""
    if not stats:
        return {}
    g = lambda f: [f(s) for s in stats]
    mix = {}
    for s in stats:
        for k, x in s["type_mix"].items():
            mix.setdefault(k, []).append(x)
    return dict(
        videos=len(stats),
        shot_len_median_s=round(float(np.median(g(lambda s: s["shot_len"]["median"]))), 2),
        shot_len_p90_s=round(float(np.median(g(lambda s: s["shot_len"]["p90"]))), 2),
        cuts_per_min=round(float(np.median(g(lambda s: s["cuts_per_min"]))), 2),
        type_mix={k: round(float(np.mean(v)), 3) for k, v in mix.items()}, type_mix_tolerance=0.20,
        hook_cuts_0_30_min=int(min(g(lambda s: s["hook"]["cuts_0_30"]))),
        hook_cuts_0_30_median=int(np.median(g(lambda s: s["hook"]["cuts_0_30"]))),
        hook_max_shot_s=round(max(g(lambda s: s["hook"]["max_shot_len"])), 2),
        hook_max_static_run_s=round(max(g(lambda s: s["hook"]["max_static_run"])), 2),
        hook_type_mix=statistics_mean_dict(g(lambda s: s["hook"]["type_mix"])),
        static_run_max_s=round(max(3.0, max(g(lambda s: s["static_runs"]["p90"])) * 1.3), 2),
        static_runs_per_min=round(float(np.mean(g(lambda s: s["static_runs"]["per_min"]))), 2),
        longest_no_cut_s=round(max(g(lambda s: s["longest_no_cut"])), 2),
        repeat_groups_per_10min=round(float(np.mean(g(lambda s: s["repetition"]["per_10min"]))), 2),
        motion_median=round(float(np.median(g(lambda s: s["motion"]["median"]))), 3),
    )


def statistics_mean_dict(ds):
    keys = {k for d in ds for k in d}
    return {k: round(float(np.mean([d.get(k, 0) for d in ds])), 2) for k in keys}


def cap_stats(v):
    S = v["samples"]
    if not S:
        return {}
    ys = [f["cap_y"] for f in S if f["cap"]]
    return dict(burned_share=round(sum(1 for f in S if f["cap"]) / len(S), 3), center_y=round(float(np.median(ys)), 3) if ys else None)


def analyze(args):
    name = args.name
    d = CH / name
    d.mkdir(parents=True, exist_ok=True)
    spec = dict(name=name, target=args.target, sources={})
    # (a) topics
    items = []
    if not args.offline and args.target and (args.target.startswith("http") or args.target.startswith("@")):
        tgt = args.target if args.target.startswith("http") else "https://www.youtube.com/" + args.target
        try:
            items = fetch_titles(tgt)
            spec["sources"]["titles"] = "yt-dlp flat playlist"
        except Exception as e:
            spec["sources"]["titles"] = f"failed {e}"
    if not items and (d / "digest.md").exists():
        items = parse_digest(d / "digest.md")
        spec["sources"]["titles"] = "digest.md"
    spec["topics"] = title_stats(items)
    # (b) thumbnails
    th = sorted(d.glob("thumb_*.jpg"))
    r = thumb_stats(th)
    if isinstance(r, tuple):
        spec["thumbnails"], sheet = r
        contact_sheet(sheet, d / "thumb_contact.jpg", cols=3)
    else:
        spec["thumbnails"] = r
    # (c) script
    scripts = []
    for f in sorted(d.glob("subs_*.vtt")):
        try:
            scripts.append(script_stats(parse_vtt(f)))
        except Exception as e:
            scripts.append({"available": False, "error": str(e)})
    ok = [s for s in scripts if s.get("available")]
    spec["script"] = dict(videos=len(ok), per_video=ok, targets={} if not ok else dict(
        wpm=round(float(np.median([s["wpm"] for s in ok])), 1),
        sentence_len_median=round(float(np.median([s["sentence_len"]["median"] for s in ok])), 1),
        sentence_len_p90=round(float(np.median([s["sentence_len"]["p90"] for s in ok])), 1),
        first_turn_s_max=max([s["first_turn_s"] for s in ok if s["first_turn_s"]] or [0]),
        first_question_s_max=max([s["first_question_s"] for s in ok if s["first_question_s"]] or [0]),
        questions_per_10min=round(float(np.mean([s["questions"]["per_10min"] for s in ok])), 1),
        teasers_per_10min=round(float(np.mean([s["open_loop_teasers"]["per_10min"] for s in ok])), 1),
        pauses_per_min=round(float(np.mean([s["pauses_ge_0_9s_per_min"] for s in ok])), 2),
        section_len_median_s=round(float(np.median([s["section_len_s"]["median"] for s in ok])), 1)))
    # (d)(e)(f) video
    vids = [Path(p) for p in (args.video or [])]
    vids += sorted((d / "videos").glob("*.mp4")) if (d / "videos").exists() else []
    vids += [ROOT / "work" / "study" / "dt1.mp4"] if (name == "depth_theory" and not vids and (ROOT / "work/study/dt1.mp4").exists()) else []
    if not vids and not args.offline and items:
        for it in sorted([x for x in items if x.get("id")], key=lambda x: -(x["views"] or 0))[:args.top]:
            p = try_download(it["id"], d / "videos")
            if p:
                vids.append(p)
        if not vids:
            spec["sources"]["video"] = "download blocked/unavailable: thumbnails + subtitles only"
    vs, aus, caps = [], [], []
    for p in vids:
        v = analyze_video(p, max_seconds=args.max_seconds)
        vs.append(visual_stats(v))
        caps.append(cap_stats(v))
        aus.append(audio_stats(p) if not args.max_seconds else audio_stats(p))
        spec["sources"].setdefault("video", []).append(str(p))
        del v
    spec["visual"] = dict(per_video=vs, targets=merge_visual(vs))
    okA = [a for a in aus if a.get("available")]
    spec["audio"] = dict(per_video=aus, targets={} if not okA else dict(
        silence_gap_longest_s=round(max(a["silence_gaps"]["longest"] for a in okA), 2),
        silence_gaps_per_min=round(float(np.mean([a["silence_gaps"]["per_min"] for a in okA])), 2),
        hits_per_min=round(float(np.mean([a["hits_per_min"] for a in okA])), 2),
        bed_vs_speech_db=round(float(np.mean([a["bed_vs_speech_db"] for a in okA])), 1)))
    spec["subtitles"] = dict(per_video=caps, targets={} if not caps else dict(
        burned_share=round(float(np.mean([c["burned_share"] for c in caps])), 3),
        center_y=next((c["center_y"] for c in caps if c.get("center_y")), None)))
    (d / "spec.json").write_text(json.dumps(spec, indent=1, default=str), encoding="utf-8")
    write_md(spec, d)
    print("wrote", d / "spec.json", d / "spec.md")
    return spec


def write_md(spec, d):
    t, v, s, a, tt, sb = spec["topics"], spec["visual"]["targets"], spec["script"]["targets"], spec["audio"]["targets"], spec["thumbnails"], spec["subtitles"]["targets"]
    L = [f"# {spec['name']} - measurable clone spec (auto, tools/channel_clone.py)", "",
         f"Sources: {json.dumps(spec['sources'])}", ""]
    if t.get("available"):
        L += ["## (a) Topics and titles", f"- {t['n']} videos, median {t['median_views']:,} views; outliers (>=2x median): " +
              "; ".join(f"{x} ({y:,})" for x, y in t["best"][:5]),
              f"- Title formulas (first 4 words, count, median views): {t['title_formulas'][:5]}",
              f"- title words {t['title_words'].get('median')}, 'you' {t['has_you']:.0%}, question {t['has_question']:.0%}, number {t['has_number']:.0%}, CAPS words {t['caps_words']:.0%}",
              f"- length min: median {t['minutes'].get('median')} (p10 {t['minutes'].get('p10')}, p90 {t['minutes'].get('p90')})", ""]
    if tt.get("available"):
        L += ["## (b) Thumbnails", f"- brightness median {tt['brightness']['median']} (0-255), dark share {tt['dark_share']['median']}, contrast {tt['contrast']['median']}, face rate {tt['face_rate']}",
              f"- bright-mass 3x3 grid (rows top->bottom): {tt['bright_mass_grid']}", f"- accent hues seen: {tt['accent_hues']}", "- contact sheet: thumb_contact.jpg", ""]
    if s:
        L += ["## (c) Script (median over subtitle videos)", json.dumps(s), ""]
    if v:
        L += ["## (d) Visual targets", json.dumps(v), ""]
    if a:
        L += ["## (e) Audio targets", json.dumps(a), ""]
    if sb:
        L += ["## (f) Burned-in subtitles", json.dumps(sb), ""]
    L += ["## Interpretation", "(hand-written summary goes here; keep numbers in spec.json as the source of truth)", ""]
    p = d / "spec.md"
    keep = ""
    if p.exists() and "## Interpretation" in p.read_text(encoding="utf-8"):
        keep = p.read_text(encoding="utf-8").split("## Interpretation", 1)[1]
    txt = "\n".join(L)
    if keep.strip() and "hand-written summary goes here" not in keep:
        txt = txt.split("## Interpretation")[0] + "## Interpretation" + keep
    p.write_text(txt, encoding="utf-8")


def main(argv=None):
    ap = argparse.ArgumentParser()
    sub = ap.add_subparsers(dest="cmd", required=True)
    a = sub.add_parser("analyze")
    a.add_argument("target", help="@handle, channel URL, or '-' for local data only")
    a.add_argument("--name", required=True)
    a.add_argument("--video", nargs="*")
    a.add_argument("--top", type=int, default=3)
    a.add_argument("--offline", action="store_true")
    a.add_argument("--max-seconds", type=float, default=None)
    args = ap.parse_args(argv)
    if args.cmd == "analyze":
        analyze(args)


if __name__ == "__main__":
    main()
