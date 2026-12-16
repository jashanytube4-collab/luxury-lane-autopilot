"""Factory core: script pack -> voice (edge-tts, word timing) -> shots -> graded segments -> subtitles + music -> mp4. Local only.

Script pack (written by Claude, JSON): {channel, slug, title, description, tags, thumb:{text, query}, beats:[{text, v:[visual,...]}]}
visual = {"t":"photo","q":"search words"} | {"t":"big","big":"65 km","small":"width of the gap"} | {"t":"quote","text":"..","by":".."}
       | {"t":"list","title":"..","lines":[..]} | {"t":"card","text":"BIG WORDS"} | {"t":"clip","path":"local.mp4"}
A beat with several visuals shows them one after another; a beat with one photo query pulls extra distinct photos
so no shot is held longer than the channel pace (profile.pace_max seconds)."""
import asyncio
import hashlib
import json
import random
import re
import subprocess
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont, ImageFilter

from . import assets, graphics

ROOT = Path(__file__).resolve().parents[2]
FF, FPS, W, H = "ffmpeg", 30, 1920, 1080
FONTS = ROOT / "assets" / "fonts"
GAP = 0.28


def run(cmd):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True)
    if r.returncode:
        raise RuntimeError(" ".join(map(str, cmd))[:300] + "\n" + r.stderr[-1200:])
    return r.stdout


def dur(p):
    return float(run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", p]).strip())


def profile(key):
    p = json.loads((ROOT / "factory" / "profiles" / f"{key}.json").read_text(encoding="utf-8"))
    p.setdefault("pace_max", 4.5)
    p.setdefault("accent", "#e8b04a")
    p.setdefault("grade", "eq=contrast=1.06:saturation=1.05,vignette=PI/5")
    p.setdefault("music", [])
    return p


# ----------------------------------------------------------------------------- voice
_LETTERS = ("FBI", "CIA", "IRS", "FDA", "USA", "UK", "UAE", "DNA", "AI", "CEO", "GPS", "TV", "UN", "EU", "MIT", "BBC", "CNN", "NBA", "ISS", "LED", "USB", "NYPD", "LAPD", "WHO", "EPA", "SEC", "ATM", "PhD", "HIV", "MRI", "CPU", "GDP", "IMF", "NFL")
_LETTER_RE = re.compile(r"(?<![A-Za-z])(" + "|".join(_LETTERS) + r")(s?)(?![A-Za-z])")
_NAME_FIX = {"Opec": "OPEC", "Nato": "NATO", "Unesco": "UNESCO", "Fifa": "FIFA", "Seti": "SETI", "Cern": "CERN"}   # read as words, not letters


def _speakable(text):
    """Voice text only (subtitles keep the original): letter acronyms are spelled out (F B I, F D A), word acronyms (NASA, NATO, OPEC) read as names."""
    from lane.speech_fix import speakable
    t = speakable(text)
    t = _LETTER_RE.sub(lambda m: " ".join(m.group(1).upper()) + ("'s" if m.group(2) else ""), t)
    for a, b in _NAME_FIX.items():
        t = re.sub(r"(?<![A-Za-z])" + a + r"(?![A-Za-z])", b, t)
    return t


def tts_beat(text, prof, out: Path):
    """Return (wav path, [(word, start, end)]) for one beat; cached."""
    import edge_tts
    h = hashlib.md5((prof["voice"] + prof["rate"] + prof["pitch"] + text).encode()).hexdigest()[:12]
    mp3, js = out / f"{h}.mp3", out / f"{h}.json"
    if not (mp3.exists() and js.exists()):
        async def go():
            words = []
            comm = edge_tts.Communicate(_speakable(text), prof["voice"], rate=prof["rate"], pitch=prof["pitch"], boundary="WordBoundary")
            with open(mp3, "wb") as f:
                async for ch in comm.stream():
                    if ch["type"] == "audio":
                        f.write(ch["data"])
                    elif ch["type"] == "WordBoundary":
                        words.append((ch["text"], ch["offset"] / 1e7, (ch["offset"] + ch["duration"]) / 1e7))
            js.write_text(json.dumps(words), encoding="utf-8")
        for i in range(8):
            try:
                asyncio.run(go()); break
            except Exception as e:  # noqa: BLE001
                print("tts retry", e); mp3.unlink(missing_ok=True)
                asyncio.run(asyncio.sleep(3 + 4 * i))
        if not js.exists():
            raise RuntimeError("edge-tts failed after retries: " + text[:60])
    return mp3, json.loads(js.read_text(encoding="utf-8"))


# ----------------------------------------------------------------------------- cards
def _font(name, size):
    return ImageFont.truetype(str(FONTS / name), size)


def grad_bg(prof, seed=0):
    random.seed(seed)
    a = prof["accent"].lstrip("#")
    c = tuple(int(a[i:i + 2], 16) for i in (0, 2, 4))
    im = Image.new("RGB", (W, H), (10, 12, 16))
    px = ImageDraw.Draw(im)
    for y in range(H):
        k = y / H
        px.line((0, y, W, y), fill=(int(14 + c[0] * 0.07 * (1 - k)), int(16 + c[1] * 0.07 * (1 - k)), int(20 + c[2] * 0.09 * (1 - k))))
    return im


def card_image(v, prof, path: Path, seed=0):
    im = grad_bg(prof, seed)
    d = ImageDraw.Draw(im)
    acc = prof["accent"]
    t = v["t"]
    if t == "big":
        d.text((W // 2, 450), str(v["big"]), font=_font("Anton-Regular.ttf", 360), fill=acc, anchor="mm")
        d.text((W // 2, 700), str(v.get("small", "")).upper(), font=_font("Montserrat-ExtraBold.ttf", 54), fill="#e9edf3", anchor="mm")
    elif t == "quote":
        txt = _wrap(d, '"' + v["text"] + '"', _font("Cinzel-Bold.ttf", 76), 1500)
        d.multiline_text((W // 2, 470), txt, font=_font("Cinzel-Bold.ttf", 76), fill="#f2f2f2", anchor="mm", align="center", spacing=18)
        d.text((W // 2, 800), "— " + v.get("by", ""), font=_font("Montserrat-ExtraBold.ttf", 44), fill=acc, anchor="mm")
    elif t == "list":
        d.text((200, 190), v.get("title", "").upper(), font=_font("Anton-Regular.ttf", 100), fill=acc)
        for i, ln in enumerate(v["lines"][:6]):
            d.text((200, 360 + i * 120), f"{i + 1}", font=_font("Anton-Regular.ttf", 80), fill=acc)
            d.text((300, 370 + i * 120), ln, font=_font("Montserrat-ExtraBold.ttf", 62), fill="#e9edf3")
    else:  # card
        txt = _wrap(d, v.get("text", "").upper(), _font("Anton-Regular.ttf", 230), 1650)
        d.multiline_text((W // 2, H // 2), txt, font=_font("Anton-Regular.ttf", 230), fill=acc, anchor="mm", align="center", spacing=10)
    im.save(path)


def _wrap(d, text, font, maxw):
    lines, cur = [], ""
    for w in text.split():
        t = (cur + " " + w).strip()
        if d.textlength(t, font=font) > maxw and cur:
            lines.append(cur); cur = w
        else:
            cur = t
    lines.append(cur)
    return "\n".join(lines)


# ----------------------------------------------------------------------------- shots
# Moving clips first (cut 2.5-5.8 s windows straight from the source url), photos rare (Ken Burns), never two photos in a row,
# no clip/window reused inside one video, transitions by mood (cut / dip / sparing light flash), SFX events returned for the mixer.
TENSE = re.compile(r"\b(war|death|dead|killed|kill|massacre|betray\w*|murder\w*|fire|burn\w*|blood\w*|siege|attack\w*|collaps\w*|fell|crash\w*|execut\w*|doomed|never|disaster|explo\w*)\b", re.I)
REVEAL = re.compile(r"\b(then|until|suddenly|but|truth|secret|discovered|finally|revealed|instead|except)\b", re.I)
CARD_MAX, CLIP_MAX, CHUNK = 2.6, 5.8, 4.2
FLEX_MIN = 2.2      # shortest natural-length local library shot (Picker.clip dmin)
ARCHIVE_CHUNK = 5.2  # target shot length for local period-library (sb:) slots
IA_UA = "VideoFactory/1.0 (documentary tool; honest client)"


_AH = []


def _ahash(path):
    try:
        im = Image.open(path).convert("L").resize((8, 8), Image.BILINEAR)
        px = list(im.getdata()); m = sum(px) / 64
        return sum(1 << i for i, v in enumerate(px) if v > m)
    except Exception:  # noqa: BLE001
        return None


def _dupe(path):
    """True if this picture (any file name) looks like one already used in the video: 8x8 average-hash within 6 bits."""
    h = _ahash(path)
    if h is None:
        return False
    if any(bin(h ^ o).count("1") <= 6 for o in _AH):
        return True
    _AH.append(h)
    return False


def _flat_img(path):
    """True when a photo is mostly empty (blank sky/fog): low contrast or almost no edges after downscale."""
    try:
        import cv2
        g = cv2.GaussianBlur(cv2.cvtColor(cv2.resize(cv2.imread(str(path)), (640, 360)), cv2.COLOR_BGR2GRAY), (5, 5), 0)
        return float(g.std()) < 30 or float((cv2.Canny(g, 40, 120) > 0).mean()) < 0.02
    except Exception:  # noqa: BLE001
        return False


def photo_pool(q, n, used: set):
    """n distinct photos for query q, trying shorter queries if the search is thin."""
    words = q.split()
    tries = [q] + [" ".join(words[:k]) for k in (3, 2, 1) if len(words) > k]
    got = []
    for t in tries:
        for it in assets.search_images(t, 8):
            tt = assets._title(it.get("credit", ""))
            if it["id"] not in used and tt not in used and it["id"] not in [g["id"] for g in got]:
                if not assets.photo_relevant(q, it) or _flat_img(it["path"]) or _dupe(it["path"]):
                    continue
                got.append(it)
        if len(got) >= n:
            break
    return got[:n]


def kenburns(img_path, d, out: Path, prof, idx, trans=None):
    """Photo -> graded moving shot of d seconds (slow zoom/pan, direction varies by idx)."""
    n = max(2, int(round(d * FPS)))
    im = Image.open(img_path).convert("RGB")
    if im.width / im.height < 0.95:                     # true portrait only: sharp photo centred over its own blurred copy
        bg = im.resize((3840, int(3840 * im.height / im.width)), Image.LANCZOS)
        top = (bg.height - 2160) // 2
        bg = bg.crop((0, max(top, 0), 3840, max(top, 0) + 2160)).filter(ImageFilter.GaussianBlur(40))
        bg = Image.eval(bg, lambda v: int(v * 0.45))
        fg = im.resize((int(2000 * im.width / im.height), 2000), Image.LANCZOS)
        bg.paste(fg, ((3840 - fg.width) // 2, 80))
        im = bg
    else:
        s = max(3200 / im.width, 1800 / im.height, 1)
        k = min(s, 4200 / im.width)
        if k != 1:
            im = im.resize((int(im.width * k), int(im.height * k)), Image.LANCZOS)
    tmp = out.with_suffix(".jpg")
    im.save(tmp, quality=93)
    z0, z1 = (1.0, 1.16) if idx % 2 == 0 else (1.16, 1.0)
    px = ["(iw-iw/zoom)/2", "0", "(iw-iw/zoom)"][idx % 3]
    py = ["(ih-ih/zoom)/2", "(ih-ih/zoom)/2", "0"][idx % 3]
    zexpr = f"{z0}+({z1}-{z0})*on/{n}"
    vf = (f"zoompan=z='{zexpr}':x='{px}':y='{py}':d={n}:s={W}x{H}:fps={FPS},{prof['grade']},"
          f"noise=alls=3:allf=t{_fade(trans)},format=yuv420p")
    run([FF, "-y", "-loglevel", "error", "-i", tmp, "-vf", vf, "-t", f"{d:.3f}", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "3", out])
    tmp.unlink(missing_ok=True)


def _fade(trans):
    if trans == "flash":
        return ",fade=t=in:st=0:d=0.16:color=white"
    if trans == "dip":
        # owner rule (2026-12-13/14): ZERO black frames. A chapter "dip" is now a 0.10 s blink from white (3 frames), the same
        # language as the reveal flash, never a fade from black (the hormuz v3 full render had 5 x 0.17 s of pure black).
        return ",fade=t=in:st=0:d=0.10:color=white"
    return ""


def still(png, d, out: Path, prof, trans=None):
    n = int(d * FPS)
    vf = (f"zoompan=z='1+0.05*on/{n}':x='(iw-iw/zoom)/2':y='(ih-ih/zoom)/2':d={n}:s={W}x{H}:fps={FPS},"
          f"noise=alls=4:allf=t{_fade(trans)},format=yuv420p")
    run([FF, "-y", "-loglevel", "error", "-i", png, "-vf", vf, "-t", f"{d:.3f}", "-c:v", "libx264", "-preset", "veryfast",
         "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "3", out])


ONE_PICTURE_BITS = 40   # dHash bits (of 256) that differ between the clip's 15% and 85% frames; below = one fixed picture


def one_picture(loc, length) -> bool:
    """True when a LOCAL clip is one fixed picture (static camera, the same background from start to end): any 2nd window of it
    reads as a repeat even when the windows do not overlap. Lustig QA #2 (2026-12-06): Crillon truck door / truck street / pen nib
    were each shown twice from different windows and still looked like the same shot (dHash 24 / 37 / 28 bits; moving street,
    crowd and pan clips are 45-150). Calibrated on factory/stock/lustig (work/keepbusy/tq/static_probe2.py). Cached by size+mtime."""
    lp = Path(loc)
    if not lp.is_file() or not length:
        return False
    st = lp.stat()
    f = assets.CACHE / ("op_" + hashlib.md5(f"{loc}|{st.st_size}|{int(st.st_mtime)}".encode()).hexdigest()[:12] + ".json")
    if f.exists():
        return json.loads(f.read_text()) < ONE_PICTURE_BITS
    hs = []
    for t in (length * 0.15, length * 0.85):
        r = subprocess.run(["ffmpeg", "-v", "error", "-ss", f"{t:.2f}", "-i", str(loc), "-frames:v", "1", "-vf",
                            "scale=17:16,format=gray", "-f", "rawvideo", "-"], capture_output=True)
        if len(r.stdout) != 17 * 16:
            return False
        px = list(r.stdout)
        hs.append([px[y * 17 + x + 1] > px[y * 17 + x] for y in range(16) for x in range(16)])
    bits = sum(a != b for a, b in zip(*hs))
    f.write_text(json.dumps(bits))
    return bits < ONE_PICTURE_BITS


def probe(src):
    """(w, h, duration) of a clip source, cached by url. A local file's key also holds its size + mtime: capone QA #9 - 11 library
    clips re-cut IN PLACE from 320x240 to 640x480 kept their stale cached 320x240 probe, so the Picker still skipped them as low-res."""
    key = src
    lp = Path(src)
    if "://" not in src and lp.is_file():
        st = lp.stat()
        key = f"{src}|{st.st_size}|{int(st.st_mtime)}"
    f = assets.CACHE / ("pr_" + hashlib.md5(key.encode()).hexdigest()[:12] + ".json")
    if f.exists():
        return tuple(json.loads(f.read_text()))
    try:
        o = run(["ffprobe", "-v", "error", "-user_agent", IA_UA, "-select_streams", "v:0", "-show_entries", "stream=width,height:format=duration",
                 "-of", "csv=p=0:s=,", src]).split()
        w, h = o[0].split(",")[:2]
        v = (int(w), int(h), float(o[1].split(",")[0]) if len(o) > 1 else 0.0)
    except Exception as e:  # noqa: BLE001
        print("probe failed", " ".join(str(e)[-200:].split()))
        return (0, 0, 0.0)
    f.write_text(json.dumps(v))
    return v


def detect_crop(src, start, http):
    """Baked-in black bars (pillarbox/letterbox inside the file) -> 'crop=w:h:x:y' or None."""
    r = subprocess.run([FF, "-hide_banner", *http, "-ss", f"{start:.2f}", "-i", str(src), "-t", "2", "-vf", "cropdetect=30:2:0", "-f", "null", "-"],
                       capture_output=True, text=True, encoding="utf-8", errors="replace").stderr or ""
    m = re.findall(r"crop=(\d+):(\d+):(\d+):(\d+)", r)
    return tuple(map(int, m[-1])) if m else None


def cut_clip(src, start, d, out: Path, prof, trans, aspect):
    """Cut [start, start+d) from src (url or file), crop baked-in bars, scale/crop to 1080p, grade, optional fade. Very narrow sources get a blurred fill."""
    grade = prof["grade"]
    http = ["-user_agent", IA_UA, "-rw_timeout", "40000000"] if str(src).startswith("http") else []
    pre = ""
    cr = detect_crop(src, start, http)
    if cr and cr[0] >= 200 and cr[1] >= 200:
        aspect = cr[0] / cr[1]
        pre = f"crop={cr[0] // 2 * 2}:{cr[1] // 2 * 2}:{cr[2]}:{cr[3]},"
        if cr[1] < 300:
            raise RuntimeError("source too small after crop")
    if aspect < 1.2:
        fc = (f"[0:v]{pre.rstrip(',') or 'null'},split[a][b];[a]scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},boxblur=40:6,eq=brightness=-0.18[bg];"
              f"[b]scale=-2:{H}[fg];[bg][fg]overlay=(W-w)/2:0,{grade},noise=alls=3:allf=t{_fade(trans)},format=yuv420p[o]")
        vf = ["-filter_complex", fc, "-map", "[o]"]
    else:
        vf = ["-vf", f"{pre}scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},{grade},noise=alls=3:allf=t{_fade(trans)},format=yuv420p"]
    run([FF, "-y", "-loglevel", "error", *http, "-ss", f"{start:.2f}", "-i", src, "-t", f"{d:.3f}", *vf, "-r", FPS, "-an",
         "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "3", out])


def shot_ok(path):
    """Reject black, blown-out or static (title card / freeze) cuts."""
    try:
        r = subprocess.run([FF, "-v", "error", "-i", str(path), "-vf", "fps=4,scale=96:54,signalstats,metadata=print:file=-", "-f", "null", "-"],
                           capture_output=True, text=True).stdout
    except Exception:  # noqa: BLE001
        return True
    ya = [float(x) for x in re.findall(r"YAVG=([\d.]+)", r)]
    yd = [float(x) for x in re.findall(r"YDIF=([\d.]+)", r)]
    if not ya:
        return False
    avg = sum(ya) / len(ya)
    if avg < 22 or avg > 232:
        return False
    return not (yd and sum(yd) / len(yd) < 0.35)


_FACE = [None]
YUNET = "https://github.com/opencv/opencv_zoo/raw/main/models/face_detection_yunet/face_detection_yunet_2023mar.onnx"      # Apache-2.0


def _face_det():
    if _FACE[0] is None:
        import cv2
        m = ROOT / "factory" / "models" / "yunet.onnx"
        if not m.exists() or m.stat().st_size < 100000:
            m.parent.mkdir(parents=True, exist_ok=True)
            r = assets._get(YUNET)
            if not r:
                _FACE[0] = False
                return False
            m.write_bytes(r.content)
        _FACE[0] = cv2.FaceDetectorYN.create(str(m), "", (640, 360), 0.75)
    return _FACE[0]


def needs_face_check(src) -> bool:
    """frame_ok (talking-head filter) is for searched web footage. Local factory/stock libraries are hand-vetted, every clip looked at:
    capone QA #15 (2026-12-04) - the face rule threw out 6/20 period courtroom clips (judge at the bench, witness stand) and all
    4 prison clips, so judge/jury/prison lines fell back to Chicago street film."""
    return (src or {}).get("source") != "local"


def frame_ok(path):
    """Frame-level reject: talking-head / interview look = a large face (>=15% of frame height) in >=2 of 4 sampled frames (YuNet via OpenCV)."""
    try:
        import cv2
        det = _face_det()
    except Exception:  # noqa: BLE001
        return True
    cap = cv2.VideoCapture(str(path))
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT) or 0)
    big = flat = 0
    for k in range(4):
        cap.set(cv2.CAP_PROP_POS_FRAMES, int(n * (k + 0.5) / 4))
        ok, fr = cap.read()
        if not ok:
            continue
        sm = cv2.resize(fr, (640, 360))
        g = cv2.GaussianBlur(cv2.cvtColor(sm, cv2.COLOR_BGR2GRAY), (5, 5), 0)
        if float(g.std()) < 26 or float((cv2.Canny(g, 40, 120) > 0).mean()) < 0.012:      # blank sky / leader / fog: nothing to look at
            flat += 1
        if det:
            _, fs = det.detect(sm)
            if fs is not None and any(f[3] > 360 * 0.15 for f in fs):
                big += 1
    cap.release()
    return big < 2 and flat < 2


class Picker:
    """Chooses unique moving-clip windows for a video; remembers every window used."""

    def __init__(self, prof, work: Path, broll):
        self.prof, self.work, self.broll = prof, work, list(broll)
        self.win = {}          # source id -> [(start, end)]
        self.credits = []
        self.avoid = re.compile("|".join(prof.get("avoid", [])) or r"(?!x)x", re.I)
        self.n = 0
        self.reuse = False
        self.log = work / "shots" / "sources.txt"   # shot file -> library/web clip id + window, for per-second QA (capone QA #31)
        self.log.parent.mkdir(parents=True, exist_ok=True)
        self.log.write_text("", encoding="utf-8")

    def _windows(self, src, length, d):
        used = [] if self.reuse else self.win.get(src["id"], [])
        rng = random.Random(src["id"])
        lo, hi = (0.0, max(length - d, 0)) if length < 60 else (length * 0.06, max(length * 0.94 - d, length * 0.06))
        cand = [lo + (hi - lo) * i / 11 for i in range(12)]
        rng.shuffle(cand)
        free = [c for c in cand if all(c + d + 2 < u0 or c > u1 + 2 for u0, u1 in used)]
        if free or self.reuse or src.get("source") != "local" or len(used) != 1:
            return free
        # a short hand-vetted library clip has room for ONE window: allow its 2nd use (the per-video cap) only far from the 1st, so a
        # dry court/prison theme repeats a real courtroom ~45 s later instead of printing presses on the judge lines (capone QA #18)
        if getattr(self, "k", 0) - getattr(self, "last", {}).get(src["id"], -99) < self.REPEAT_GAP:
            return []
        # Lustig QA #1 (2026-12-06): the shuffled grid is seeded by the clip id, so the 2nd use started at the SAME in-point as the
        # 1st (40 of 118 shots = exact repeats). The 2nd window must not overlap the 1st (other half of the clip, farthest first);
        # a clip shorter than 2 shots has no such window -> [] -> the picker moves on to a different clip.
        u0, u1 = used[0]
        return sorted((c for c in cand if c + d <= u0 + 0.2 or c >= u1 - 0.2), key=lambda c: -abs(c - u0))

    REPEAT_GAP = 15   # successful shots between the two uses of one local clip

    def clip(self, queries, d, out: Path, trans, loose=False, dmin=None):
        """Cut one shot of d s; returns the seconds used (truthy) or 0. dmin (flex): a hand-vetted LOCAL library clip shorter than d
        but >= dmin plays at its own length and the caller gives the rest of the slot to the next shot (capone QA #21, 2026-12-04:
        slots cut to the shortest period clips = 214 shots for 126 clips -> ~40 clips shown twice)."""
        # two passes (capone QA #23, 2026-12-04): first every query's UNUSED local clips, only then a 2nd use (oldest first use first);
        # before, a 'cash|ledger' slot re-used a cash clip while ledger clips were still unused -> ~35 clips shown twice
        found = {}                                     # one search per query for both passes (web searches are not repeated)
        for second in ((None,) if self.reuse else (False, True)):
            got = self._clip(queries, d, out, trans, loose, dmin, second, found)
            if got:
                return got
        return 0

    def _clip(self, queries, d, out, trans, loose, dmin, second, found):
        """second None = reuse mode (up to 8 windows); False = unused local clips + web clips; True = 2nd use of local clips only."""
        seen = set()
        for q in queries:
            if not q or q in seen:
                continue
            seen.add(q)
            if q not in found:
                found[q] = assets.search_clips(q, 4, ctx="*" if loose else " ".join(queries))
            n = lambda s: len(self.win.get(s["id"], []))
            if second is None:
                keep = lambda s: n(s) < 8
            elif second:
                keep = lambda s: s["source"] == "local" and n(s) == 1
            else:
                keep = lambda s: n(s) < (1 if s["source"] == "local" else 3)
            srcs = [s for s in found[q] if keep(s) and not self.avoid.search(s["credit"])]
            last = getattr(self, "last", {})
            srcs.sort(key=lambda s: (len(self.win.get(s["id"], [])), last.get(s["id"], -99)))   # unused first, then the longest-ago use
            # local hand-vetted libraries: try EVERY clip (cheap, cached probe); the first 6 least-used were often all shorter than the
            # slot -> theme looked dry -> street fallback on judge/jury beats (capone QA #16, 2026-12-04)
            for s in (srcs if srcs and all(x["source"] == "local" for x in srcs) else srcs[:6]):
                loc = assets.localize(s)
                if not loc:
                    continue
                w, h, ln = probe(loc)
                if not w:
                    continue
                length = ln or s.get("length") or 0
                dd = min(d, length - 0.15) if (dmin and s["source"] == "local") else d
                if h < 360 or dd < (dmin or 0) or length < dd + (0.15 if s["source"] == "local" else 0.5):   # skip postage-stamp sources: upscaled mush
                    continue
                if second and one_picture(loc, length):   # Lustig QA #2: a static shot's 2nd window still reads as the same shot
                    continue
                for st in self._windows(s, length, dd)[:2]:
                    self.win.setdefault(s["id"], []).append((st, st + dd))
                    try:
                        cut_clip(loc, st, dd, out, self.prof, trans, w / max(h, 1))
                    except RuntimeError as e:
                        print("cut failed", s["id"], str(e)[-120:]); break
                    if shot_ok(out) and (not needs_face_check(s) or frame_ok(out)):
                        self.credits.append(s["credit"])
                        self.k = getattr(self, "k", 0) + 1
                        self.last = getattr(self, "last", {}); self.last[s["id"]] = self.k
                        if getattr(self, "log", None):
                          with open(self.log, "a", encoding="utf-8") as f:
                            f.write(f"{Path(out).name}\t{s['id']}\t{st:.1f}-{st + dd:.1f}\t{'2nd' if second else 'reuse' if second is None else '1st'}\t{q}\n")
                        return dd
        return 0


_SB_LEN: dict = {}


def _sb_len(q) -> float:
    """Slot length (s) for local library clips behind sb:<lib>/<theme> queries: the 35th-percentile clip length, so ~2/3 of the clips
    fit a slot (the median left half the 2.6-3.6 s period court clips unusable, capone QA #16); 0 when the slot has none."""
    qs = q if isinstance(q, list) else str(q or "").split("|")
    ds = []
    for x in (x.strip() for x in qs):
        if not x.startswith("sb:"):
            continue
        d = Path("factory/stock") / x[3:]
        if x not in _SB_LEN:
            _SB_LEN[x] = [probe(str(f.resolve()))[2] or 0.0 for f in sorted(d.glob("*.mp4"))] if d.is_dir() else []
        ds += [v for v in _SB_LEN[x] if v > 0]
    return sorted(ds)[int(len(ds) * 0.35)] if ds else 0.0


def _sb_siblings(sbq) -> list:
    """sb:capone/ledger -> the other themes of the same library (sb:capone/court, ...), skipping folders starting with '_' (_rejected).
    factory/stock/<lib>/_fallback.txt (one theme per line, in order) limits + orders them: narrow themes (an island prison, a
    shoot-out) must never stand in for an unrelated sentence (capone QA #7: alphabetical order put 'alcatraz' first -> 12 s of
    Alcatraz on 'nobody could prove a single cent')."""
    out = []
    for x in sbq:
        lib = x[3:].split("/")[0]
        d = Path("factory/stock") / lib
        if not d.is_dir():
            continue
        fb = d / "_fallback.txt"
        names = ([ln.strip() for ln in fb.read_text(encoding="utf-8").splitlines() if ln.strip() and not ln.startswith("#")]
                 if fb.is_file() else [p.name for p in sorted(d.iterdir()) if p.is_dir()])
        out += [f"sb:{lib}/{n}" for n in names if not n.startswith("_") and (d / n).is_dir() and f"sb:{lib}/{n}" not in sbq]
    return list(dict.fromkeys(out))


def mood(text):
    if TENSE.search(text):
        return "tense"
    if REVEAL.search(text):
        return "reveal"
    return "calm"


def plan_shots(beats, timing, prof, work: Path, broll=()):
    """Return (shots, credits, events). shots = [(path, dur)], events = [(time_s, 'whoosh'|'impact')]. Every beat covered exactly."""
    used_photos, shots, events = set(), [], []
    _AH.clear()
    (work / "shots").mkdir(exist_ok=True)
    pk = Picker(prof, work, list(broll) + list(prof.get("broll", [])))
    prev, since_photo, since_flash, photo_t, t = "none", 99, 99, 0.0, 0.0
    last_q, last_vq = "", []
    credits = []
    total = sum(tm["dur"] for tm in timing)
    for bi, (b, tm) in enumerate(zip(beats, timing)):
        D = tm["dur"]
        vis = b.get("v") or [{"t": "photo", "q": b.get("q", "")}]
        doc_src = next((v for v in vis if v["t"] in ("card", "big", "quote", "list")), None)   # real on-screen words, kept for the document fallback
        if not prof.get("cards"):                              # owner 2026-12-02: no black text-card screens; footage only (set "cards": true in a profile to bring them back)
            vis = [v for v in vis if v["t"] not in ("big", "quote", "list", "card")] or [{"t": "photo", "q": b.get("q", "")}]
        if b.get("graphic"):                                   # locally drawn map / timeline / document shot leads the beat
            vis = [{"t": "graphic", "g": b["graphic"]}] + [v for v in vis if v["t"] not in ("big", "quote", "list", "card", "graphic")][:1]
        isc = lambda v: v["t"] in ("big", "quote", "list", "card", "graphic")
        ncard = sum(1 for v in vis if isc(v))
        nmed = len(vis) - ncard
        cd = min(CARD_MAX, D / len(vis)) if nmed else D / max(ncard, 1)
        gd = min(6.0, max(cd, D / len(vis) if nmed else D / max(ncard, 1)))
        dd = lambda v: gd if v["t"] == "graphic" else cd
        rest = max(D - sum(dd(v) for v in vis if isc(v)), 0.0)
        mood_b = mood(b["text"])
        # slots: (visual, duration)
        slots = []
        for v in vis:
            if isc(v):
                slots.append((v, dd(v)))
            else:
                span = rest / nmed
                # local period libraries: ~5 s archive shots (capone QA #22: 4.2 s slots = 143 shots for 126 clips -> the busy court/ledger
                # themes ran out and ~35 clips were shown twice); flex still plays a shorter clip whole
                ch = ARCHIVE_CHUNK if (v["t"] == "video" and _sb_len(v.get("q"))) else CHUNK
                k = max(1, int(-(-span // CLIP_MAX)), int(round(span / ch)))
                slots += [(v, span / k)] * k
        si = -1
        while si + 1 < len(slots):
            si += 1
            v, sd = slots[si]
            # flex (local period libraries): any slot but the beat's last may come out shorter (a 2.6 s courtroom clip plays whole);
            # the rest of its time goes to the next slot, so every clip plays at its natural length and fewer shots need fewer clips
            flex = FLEX_MIN if (v["t"] == "video" and si + 1 < len(slots) and slots[si + 1][0]["t"] == "video" and sd > FLEX_MIN + 0.3) else None
            first = si == 0
            trans = "cut"
            if first and bi > 0:
                if mood_b == "reveal" and since_flash >= 6 and sd >= 2:
                    trans = "flash"
                elif mood_b == "calm" and bi % 2 == 0:
                    trans = "dip"
            sp = work / "shots" / f"b{bi:03d}_{si}.mp4"
            if v["t"] == "graphic":
                try:
                    graphics.render(v["g"], prof, sd, sp); kind = "graphic"
                except Exception as e:  # noqa: BLE001
                    print("graphic failed, document instead:", str(e)[-150:])
                    graphics.render(dict(type="document", masthead=prof.get("name", "THE CHRONICLE"), headline=str(v["g"].get("label") or v["g"].get("headline") or v["g"].get("title") or "THE RECORD").upper()), prof, sd, sp); kind = "graphic"
            elif isc(v) and not (v["t"] != "graphic" and prev == "card"):
                png = sp.with_suffix(".png")
                card_image(v, prof, png, bi + si); still(png, sd, sp, prof, trans)
                kind = "card"
                if v["t"] == "big":
                    events.append((t, "impact"))
            else:
                # no query (beat had only cards) -> stay on the previous beat's subject; never search with two random words (gave Poke Balls / bodycam)
                alts = v["q"] if isinstance(v.get("q"), list) else [x.strip() for x in (v.get("q") or last_q or _keyword(b["text"])).split("|")]
                if v.get("alt"):
                    alts = alts + [x.strip() for x in str(v["alt"]).split("|")]
                q = alts[0]
                words = q.split()
                qs = alts + [" ".join(words[:k]) for k in (3, 2) if len(words) > k]
                # a person's NAME searched as VIDEO finds namesakes (a US Navy missile ship for 'Frank J. Wilson'): photo slots move on the
                # beat's own footage queries (or the last beat's), never on a name video search
                bvq = [x.strip() for w in vis if w["t"] == "video" for x in (w["q"] if isinstance(w.get("q"), list) else str(w.get("q") or "").split("|")) if x.strip()]
                if bvq:
                    last_vq = bvq
                vqs = (bvq or last_vq) if v["t"] == "photo" else qs
                sbq = [x for x in vqs if x.startswith("sb:")]
                sib = _sb_siblings(sbq)
                kind = None
                want_photo = (v["t"] == "photo" and prev != "photo" and since_photo >= 4 and photo_t < 0.18 * max(t, 20) and bi > 0
                              and any(x[0].isupper() for x in words))
                if want_photo:
                    pool = photo_pool(q, 1, used_photos)
                    if pool:
                        used_photos.update((pool[0]["id"], assets._title(pool[0].get("credit", "")))); credits.append(pool[0]["credit"])
                        kenburns(pool[0]["path"], min(sd, 4.6), sp.with_name(sp.stem + "_p.mp4"), prof, bi + si, trans)
                        sp = sp.with_name(sp.stem + "_p.mp4"); kind = "photo"
                got = pk.clip(vqs, sd, sp, trans, dmin=flex) if (kind is None and v["t"] != "clip" and vqs) else 0
                if got:
                    kind = "clip"
                if kind is None and v["t"] == "clip":
                    cut_clip(v["path"], 0, sd, sp, prof, trans, 1.78); kind = "clip"
                if kind is None and sib:                                    # theme ran dry: another theme of the same licensed/period library, not a hold
                    got = pk.clip(sib, sd, sp, trans, dmin=flex)
                    kind = "clip" if got else None
                if got and got < sd - 0.01:                                 # flex shot shorter than its slot: the rest goes to the next slot
                    v2, sd2 = slots[si + 1]
                    rest_t = sd2 + sd - got
                    slots[si + 1:si + 2] = [(v2, rest_t)] if rest_t <= CLIP_MAX else [(v2, rest_t / 2)] * 2
                    sd = got
                if kind is None:
                    if pk.clip(pk.broll, sd, sp, trans):                    # themed b-roll keeps it moving
                        kind = "clip"
                if kind is None:
                    pool = photo_pool(q, 1, used_photos)
                    if pool:
                        used_photos.update((pool[0]["id"], assets._title(pool[0].get("credit", "")))); credits.append(pool[0]["credit"])
                        sp = sp.with_name(sp.stem + "_p.mp4")
                        kenburns(pool[0]["path"], sd, sp, prof, bi + si, trans); kind = "photo"
                if kind is None:                                            # era-safe broll clip again (different window), never a text card
                    pk.reuse = True
                    try:
                        if pk.clip(sbq + sib + list(pk.broll), sd, sp, trans, loose=True):   # least-used library clip again, far from its first use
                            kind = "clip"
                    finally:
                        pk.reuse = False
                if kind is None and not prof.get("cards"):                  # rule 52: never a text/document page; photo again (reuse allowed) or the previous shot's footage
                    pool = photo_pool(q, 1, set())
                    if pool:
                        sp = sp.with_name(sp.stem + "_p.mp4")
                        kenburns(pool[0]["path"], sd, sp, prof, bi + si + 7, trans); kind = "photo"; credits.append(pool[0]["credit"])
                    elif shots:
                        import shutil
                        shutil.copy(shots[-1][0], sp); kind = "clip"
                        print("WARN no footage for beat", bi, "- repeated previous shot (fix: more clips)")
                if kind is None:                                            # channel-style graphic shot (document page, no invented facts)
                    graphics.render(doc_fallback(b["text"], doc_src if doc_src not in vis else None, prof), prof, sd, sp); kind = "graphic"
            if kind in ("clip", "photo") and v.get("q") and not isinstance(v.get("q"), list):
                last_q = v["q"]
            if kind == "photo":
                since_photo, photo_t = 0, photo_t + sd
            else:
                since_photo += 1
            if trans == "flash":
                since_flash = 0; events.append((max(t - 0.12, 0), "whoosh"))
            else:
                since_flash += 1
                if trans == "dip" and bi % 4 == 0:
                    events.append((max(t - 0.1, 0), "whoosh"))
            if first and bi > 0 and mood_b == "tense" and kind != "card" and sum(1 for e in events if e[1] == "impact" and t - e[0] < 12) == 0:
                events.append((t, "impact"))
            prev = kind
            shots.append((sp, sd)); t += sd
    credits += pk.credits
    return shots, sorted(set(credits)), events


_FILL = set("a an the and but or so if also even only of to in on at by for with from as is are was were be been it its this that these those then than "
             "you your yours we our they their he his she her i my me us them what which who when where why how there here very just "
             "not no do does did can could would should will may might one".split())


_NUMW = {"0": "zero", "1": "one", "2": "two", "3": "three", "4": "four", "5": "five", "6": "six", "7": "seven", "8": "eight", "9": "nine",
         "10": "ten", "12": "twelve", "20": "twenty", "100": "hundred", "1000": "thousand"}
_ECHO_STOP = {"the", "and", "for", "that", "this", "with", "was", "were", "had", "has", "have", "its", "his", "her", "our", "out",
              "are", "but", "not", "can", "could", "into", "from", "how", "why", "what", "who", "all", "any", "one", "a", "an", "of",
              "in", "on", "to", "it", "is", "as", "at", "by", "or", "we", "so"}


def _echo_words(text):
    out = []
    for w in re.findall(r"[a-z0-9]+", str(text).lower().replace(",", "")):
        w = _NUMW.get(w, w)
        if w in _ECHO_STOP or (len(w) < 3 and not w.isdigit()):
            continue
        out.append(w[:-1] if len(w) > 3 and w.endswith("s") else w)
    return out


def is_echo(label, narration):
    """OWNER 2026-12-14 (all channels): no on-screen text that repeats what the voice says (top-left pills, big headlines, word
    captions). True when most content words of `label` are spoken in `narration` -> the renderer must SHOW it instead.
    Labels for unspoken info (place names, units, sizes, sources) stay: 'GIANT SQUID / UP TO ~13 M' over 'something real'."""
    lw = _echo_words(label)
    if not lw:
        return False
    said = set(_echo_words(narration))
    hit = sum(w in said for w in lw)
    return hit >= max(1, round(len(lw) * 0.6))


def _phrase(text, k=4):
    """A real headline from the narration: the first clause with >= 2 content words, filler trimmed at both ends, <= k words
    ('Tonight, write down one disagreement you lost.' -> 'WRITE DOWN ONE DISAGREEMENT'), never two unrelated words."""
    for cl in re.split(r"[.,;:!?()—]+| - ", text):
        ws = [w.strip("\"'").upper() for w in cl.split() if w.strip("\"'")]
        while ws and ws[0].lower() in _FILL:
            ws = ws[1:]
        ws = ws[:k]
        while ws and ws[-1].lower() in _FILL:
            ws = ws[:-1]
        if sum(1 for w in ws if w.lower() not in _FILL) >= 2:
            return " ".join(ws)
    return _keyword(text)


def doc_fallback(text, card, prof):
    """Document page used when no footage exists: carries the beat's own dropped card (title + list lines) if there was one,
    otherwise a real phrase of the narration. Highlight = the longest word of the headline."""
    lines = []
    if card:
        head = str(card.get("title") or card.get("text") or "").upper()
        lines = [str(x) for x in (card.get("lines") or [])][:3]
    else:
        head = ""
    head = head or _phrase(text)
    hl = max(head.split(), key=len) if head.split() else ""
    return dict(type="document", masthead=prof.get("name", "THE CHRONICLE"), headline=head, lines=lines, highlight=hl)


def _keyword(text):
    ws = [w.strip(".,;:!?\"'").upper() for w in text.split() if len(w) > 4]
    return " ".join(ws[:2]) or "WATCH"


# ----------------------------------------------------------------------------- synthesized SFX (no samples, no licences)
def synth_sfx(events, total, path: Path, sr=48000):
    import numpy as np
    import wave
    rng = np.random.default_rng(7)
    out = np.zeros(int((total + 2) * sr), dtype=np.float32)

    def whoosh(d=0.75):
        n = int(d * sr)
        x = rng.standard_normal(n).astype(np.float32)
        env = np.sin(np.linspace(0, np.pi, n)) ** 2 * np.linspace(0.6, 1.0, n)
        a = np.linspace(0.02, 0.45, n)                      # rising low-pass sweep
        y, s = np.empty(n, np.float32), 0.0
        for i in range(n):
            s += a[i] * (x[i] - s); y[i] = s
        y = y * env
        return 0.55 * y / (np.abs(y).max() + 1e-6)

    def impact(d=1.5):
        n = int(d * sr)
        tt = np.arange(n) / sr
        f = 34 + 40 * np.exp(-tt * 9)
        y = np.sin(2 * np.pi * np.cumsum(f) / sr) * np.exp(-tt * 3.2)
        nz = rng.standard_normal(n).astype(np.float32) * np.exp(-tt * 28) * 0.4
        y = y + np.convolve(nz, np.ones(24) / 24, "same")
        return 0.8 * y.astype(np.float32) / (np.abs(y).max() + 1e-6)

    bank = {"whoosh": whoosh(), "impact": impact()}
    try:
        from . import tech
        bank.update(tech.sfx_bank(sr))
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import flat
        bank.update(flat.sfx_bank(sr))
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import charts
        bank.update(charts.sfx_bank(sr))
    except Exception:  # noqa: BLE001
        pass
    try:
        from . import maps
        bank.update(maps.sfx_bank(sr))
    except Exception:  # noqa: BLE001
        pass
    missing = sorted({k for _, k in events if k not in bank})
    if missing:  # a typo in one scene must not kill a finished render; the sound is skipped and named
        print(f"WARN synth_sfx: unknown sfx {','.join(missing)} skipped", flush=True)
    for tm, kind in events:
        if kind not in bank:
            continue
        s = bank[kind]; i = int(max(tm, 0) * sr)
        out[i:i + len(s)] += s[:len(out) - i]
    out = np.clip(out, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr)
        w.writeframes((out * 32000).astype("<i2").tobytes())


# ----------------------------------------------------------------------------- subtitles / audio
def ass_from_words(all_words, path: Path, prof):
    def t(x):
        return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"
    acc = prof["accent"].lstrip("#")
    bgr = acc[4:6] + acc[2:4] + acc[0:2]
    head = ("[Script Info]\nScriptType: v4.00+\nPlayResX: 1920\nPlayResY: 1080\n[V4+ Styles]\n"
            "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding\n"
            f"Style: Default,Montserrat ExtraBold,72,{'&H00B0E035,&H00FFFFFF' if prof.get('engine') == 'tech' else '&H00FFFFFF,&H00FFFFFF' if prof.get('engine') == 'charts' else '&H00' + bgr + ',&H00FFFFFF' if prof.get('engine') == 'maps' else '&H00FFFFFF,&H00' + bgr},&H00101010,&H80000000,1,0,0,0,100,100,0,0,1,5,1,2,120,120,70,1\n"
            "[Events]\nFormat: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text\n")
    lines = []
    for beat in all_words:                      # all_words = list of per-beat word lists: never group across beats
        grp = []
        for w in beat:
            grp.append(w)
            if len(grp) >= 4:
                lines.append(grp); grp = []
        if grp:
            lines.append(grp)
    ev = []
    for gi, g in enumerate(lines):
        s, e = g[0][1], g[-1][2] + 0.05
        if gi + 1 < len(lines):
            e = min(e, lines[gi + 1][0][1] - 0.01)
        txt = " ".join(x[0] for x in g).upper()
        if prof.get("engine") in ("tech", "flat", "mind"):                       # kinetic: pop-in, words light up as spoken
            txt = "{\\fad(70,50)\\fscx88\\fscy88\\t(0,140,\\fscx100\\fscy100)}" + " ".join(
                "{\\k%d}%s" % (max(int(round((x[2] - x[1]) * 100)), 8), x[0].upper()) for x in g)
        ev.append(f"Dialogue: 0,{t(s)},{t(e)},Default,,0,0,0,,{txt}")
    path.write_text(head + "\n".join(ev), encoding="utf-8")


def fit_shots(shots):
    """Every shot FILE must last exactly its slot, or the picture drifts away from the voice (capone r3 2026-12-03: copied
    fallback shots + 4.6 s Ken Burns in longer slots -> video 522 s under 551 s of audio, last 28 s without picture).
    Short files are looped to the slot (a visible repeat, logged as WARN = that theme needs more clips), long ones trimmed."""
    out, short = [], 0
    for p, sd in shots:
        p = Path(p)
        try:
            real = dur(p)
        except Exception:  # noqa: BLE001
            real = sd
        if abs(real - sd) > 0.06:
            fx = p.with_name(p.stem + "_fit.mp4")
            loop = ["-stream_loop", "-1"] if real < sd else []
            run([FF, "-y", "-loglevel", "error", *loop, "-i", p, "-t", f"{sd:.3f}", "-r", FPS, "-an", "-c:v", "libx264",
                 "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-threads", "3", fx])
            if real < sd:
                short += 1
                print(f"WARN shot {p.name} was {real:.2f}s for a {sd:.2f}s slot -> looped to fit (fix: more clips for that theme)")
            p = fx
        out.append((p, sd))
    if short:
        print(f"WARN {short} shots were too short and had to loop")
    return out


def pick_music(prof):
    lib = sorted((ROOT / "assets" / "music").glob("*.mp3"))
    pref = [m for m in lib if any(k.lower() in m.stem.lower() for k in prof["music"])] or lib
    return pref[0] if pref else None


# ----------------------------------------------------------------------------- build
def build(pack_path, preview=0):
    pack = json.loads(Path(pack_path).read_text(encoding="utf-8"))
    prof = profile(pack["channel"])
    if pack.get("engine"):                     # a rebuilt pack may use another engine than the channel's older videos
        prof["engine"] = pack["engine"]        # (Boardroom Wars v3 = maps kinds; its v1 packs stay docu)
    work = ROOT / "factory" / "out" / pack["channel"] / pack["slug"]
    (work / "tts").mkdir(parents=True, exist_ok=True)
    beats = pack["beats"][:preview] if preview else pack["beats"]
    blob = json.dumps(pack, ensure_ascii=False)
    ys = [int(y) for y in re.findall(r"(?<!\d)(1[0-9]\d\d|20[0-2]\d)(?!\d)", blob)]
    assets.ERA[:] = [min(ys), max(ys)] if ys else [None, None]
    assets.PACK_TEXT[0] = blob.lower()
    # 1 voice
    wavs, timing, allw, t0 = [], [], [], 0.0
    gap = work / "tts" / "gap.wav"
    run([FF, "-y", "-loglevel", "error", "-f", "lavfi", "-i", "anullsrc=r=24000:cl=mono", "-t", GAP, gap])
    for i, b in enumerate(beats):
        mp3, words = tts_beat(b["text"], prof, work / "tts")
        w = work / "tts" / f"{i:03d}.wav"
        run([FF, "-y", "-loglevel", "error", "-i", mp3, "-ar", "24000", "-ac", "1", w])
        d = dur(w)
        timing.append(dict(start=t0, dur=d + GAP))
        allw.append([(x[0], t0 + x[1], t0 + x[2]) for x in words])
        wavs += [w, gap]; t0 += d + GAP
    lst = work / "tts" / "list.txt"
    lst.write_text("\n".join(f"file '{Path(p).as_posix()}'" for p in wavs))
    run([FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", lst, "-af", "loudnorm=I=-16:TP=-1.5:LRA=11", "-ar", "48000", work / "voice.wav"])
    total = t0
    # 2 shots
    if prof.get("engine") == "charts":
        from . import charts
        shots, credits, events = charts.plan_shots(beats, timing, prof, work, pack.get("broll", []))
    elif prof.get("engine") == "flat":
        from . import flat
        shots, credits, events = flat.plan_shots(beats, timing, prof, work, pack.get("broll", []))
    elif prof.get("engine") == "mind":
        from . import mind
        shots, credits, events = mind.plan_shots(beats, timing, prof, work, pack.get("broll", []))
    elif prof.get("engine") == "maps":
        from . import maps
        shots, credits, events = maps.plan_shots(beats, timing, prof, work, pack.get("broll", []))
    elif prof.get("engine") == "tech":
        from . import tech
        shots, credits, events = tech.plan_shots(beats, timing, prof, work, pack.get("broll", []))
    else:
        shots, credits, events = plan_shots(beats, timing, prof, work, pack.get("broll", []))
    shots = fit_shots(shots)
    synth_sfx(events, total, work / "sfx.wav")
    sl = work / "shots" / "list.txt"
    sl.write_text("\n".join(f"file '{Path(p).as_posix()}'" for p, _ in shots))
    # 3 subtitles
    ass = work / "subs.ass"
    ass_from_words(allw, ass, prof)
    # 4 mix + render
    music = pick_music(prof)
    out = work / ("preview.mp4" if preview else "final.mp4")
    fonts = FONTS.as_posix().replace(":", r"\:")
    # OWNER 2026-12-14: no burned-in word captions that repeat the narration (all channels). subs.ass stays for the upload's
    # closed captions; a profile may opt back in with "burn_subs": true.
    vf = f"subtitles='{ass.as_posix().replace(':', chr(92) + ':')}':fontsdir='{fonts}'" if prof.get("burn_subs") else "null"
    # AUDIO IS MIXED FIRST, ALONE, to a PCM file (owner 2026-12-05: voice cut mid-sentence. Cause found: mixing inside the same
    # ffmpeg run as the slow video filters starved the audio graph -> 16 silent holes (10.4 s, up to 1.3 s each) in the AAC of
    # capone-ledger. A separate audio-only mix has no holes; the video run then just reads the finished mix.)
    mix = work / "mix.wav"
    if music:
        af = ("[0:a]asplit=3[v][sc1][sc2];[2:a]volume=0.55[m];[m][sc1]sidechaincompress=threshold=0.03:ratio=9:attack=15:release=450[d];"
              "[1:a]volume=0.9[x];[x][sc2]sidechaincompress=threshold=0.06:ratio=3:attack=10:release=250[dx];"
              "[v][d][dx]amix=inputs=3:duration=first:normalize=0,alimiter=limit=0.95[a]")
        acmd = [FF, "-y", "-loglevel", "error", "-i", work / "voice.wav", "-i", work / "sfx.wav", "-stream_loop", "-1", "-i", music]
    else:
        af = ("[0:a]asplit=2[v][sc];[1:a]volume=0.9[x];[x][sc]sidechaincompress=threshold=0.06:ratio=3:attack=10:release=250[dx];"
              "[v][dx]amix=inputs=2:duration=first:normalize=0,alimiter=limit=0.95[a]")
        acmd = [FF, "-y", "-loglevel", "error", "-i", work / "voice.wav", "-i", work / "sfx.wav"]
    run(acmd + ["-filter_complex", af, "-map", "[a]", "-t", f"{total:.3f}", "-ar", "48000", "-c:a", "pcm_s16le", mix])
    cmd = [FF, "-y", "-loglevel", "error", "-f", "concat", "-safe", "0", "-i", sl, "-i", mix,
           "-filter_complex", f"[0:v]{vf}[vv]", "-map", "[vv]", "-map", "1:a"]
    cmd += ["-t", f"{total:.3f}", "-r", FPS, "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p",
            "-threads", "6", "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", out]
    run(cmd)
    (work / "credits.txt").write_text("\n".join(credits), encoding="utf-8")
    print(f"ok {out} {total / 60:.2f} min, {len(shots)} shots, {len(credits)} credits")
    return out

