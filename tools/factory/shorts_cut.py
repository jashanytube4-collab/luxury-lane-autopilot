"""Light Shorts cutter for Deep Space / Barrel Brief / Rate Desk longs (rule 69/74). ffmpeg only, CPU, ~300 MB, no GPU.

    python -m tools.factory.shorts_cut windows <long.mp4> <subs.srt|ass> [--n 12] [--min 22] [--max 44]
        list hook-scored 20-45 s windows snapped to sentence boundaries (read the text, then pick)
    python -m tools.factory.shorts_cut render <plan.yaml> [--only slug,slug]
        render every window of the plan to factory/shorts/<channel>/<slug>/short.mp4 + meta.json + sheet.jpg, then QA

Plan (factory/shorts_plan.yaml): channel entries, each with long {id,title,video,subs,fit(43|169)} and shorts
[{slug,start,end,head:"LINE1|LINE2",title,tags}]. Layout 1080x1920: blurred copy of the long as background, the long
in the middle (fit 43 = centre 4:3 crop for DS; fit 169 = whole frame so the BB/RD presenter corner stays), headline above
(Anton, white + gold, on the live picture, no card), big clean captions below, last 3.5 s a gold "full video" line over the
picture. Audio is the long's own voice (fades 0.15 s). QA gates: 1080x1920, 20-45 s, audio, first caption <= 0.8 s,
cut ends on a sentence end, no caption gap > 2.5 s, contact sheet written for a human look at every second."""
import json
import re
import subprocess
import sys
from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
FONT_DIR = "assets/fonts"   # ffmpeg runs with cwd=ROOT so no drive-letter colon reaches the filter
HOOK = re.compile(r"\b(never|nobody|no one|impossible|shouldn.t|should not|secret|mystery|strange|why|how|what if|"
                  r"biggest|largest|first|only|million|billion|trillion|below zero|crash|died|dead|lost|wrong|"
                  r"scientists|found|discovered|something)\b", re.I)
WEAK_OPEN = re.compile(r"^(and|but|so|because|then|that|this|these|those|it|they|he|she|which|also|now|here)\b", re.I)


def _t(s):
    h, m, r = s.replace(",", ".").split(":")
    return int(h) * 3600 + int(m) * 60 + float(r)


def parse_subs(path):
    txt = Path(path).read_text(encoding="utf-8", errors="ignore")
    cues = []
    if str(path).lower().endswith(".ass"):
        for ln in txt.splitlines():
            if ln.startswith("Dialogue:"):
                p = ln.split(",", 9)
                cues.append((_t(p[1]), _t(p[2]), re.sub(r"\{[^}]*\}", "", p[9]).replace("\\N", " ").strip()))
    else:
        for blk in re.split(r"\n\s*\n", txt.strip()):
            ls = blk.strip().splitlines()
            m = re.search(r"(\S+) --> (\S+)", blk)
            if m:
                body = " ".join(l for l in ls if "-->" not in l and not l.strip().isdigit()).strip()
                cues.append((_t(m.group(1)), _t(m.group(2)), body))
    return [c for c in cues if c[2]]


def sentences(cues):
    """Sentence list; a cue holding several sentences is split with times interpolated by characters (refined later by silence)."""
    parts = []
    for s, e, t in cues:
        bits = [b for b in re.split(r"(?<=[.?!])\s+", t) if b]
        tot = sum(len(b) for b in bits) or 1
        acc = 0
        for b in bits:
            parts.append((s + (e - s) * acc / tot, s + (e - s) * (acc + len(b)) / tot, b))
            acc += len(b)
    out, cur = [], None
    for s, e, t in parts:
        if cur is None:
            cur = [s, e, t]
        else:
            cur[1] = e
            cur[2] += " " + t
        if re.search(r"[.?!][\"')\]]*$", t):
            out.append(tuple(cur))
            cur = None
    if cur:
        out.append(tuple(cur))
    return out


def snap(src, t, kind):
    """Move a cut time to the nearest pause in the voice (+-1.3 s): start = just before speech resumes, end = just after it stops."""
    lo = max(0.0, t - 1.3)
    r = subprocess.run(["ffmpeg", "-hide_banner", "-nostats", "-ss", f"{lo:.2f}", "-t", "2.6", "-i", str(src), "-vn",
                        "-af", "silencedetect=noise=-32dB:d=0.12", "-f", "null", "-"], capture_output=True, text=True).stderr
    st = [float(x) + lo for x in re.findall(r"silence_start: (-?[\d.]+)", r)]
    en = [float(x) + lo for x in re.findall(r"silence_end: (-?[\d.]+)", r)]
    best = None
    for a, b in zip(st, en + [lo + 2.6] * (len(st) - len(en))):
        mid = (a + b) / 2
        if best is None or abs(mid - t) < abs(best[2] - t):
            best = (a, b, mid)
    if not best:
        return t, False
    a, b, _ = best
    return (max(0.0, b - 0.10) if kind == "start" else min(a + 0.30, (a + b) / 2 + 0.2)), True


def windows(sents, n=12, lo=22.0, hi=44.0, used=()):
    cand = []
    for i, (s0, _, t0) in enumerate(sents):
        for j in range(i, len(sents)):
            end = sents[j][1]
            d = end - s0
            if d > hi:
                break
            if d >= lo:
                sc = 3 * len(HOOK.findall(t0)) + (2 if re.search(r"\d", t0) else 0) + (2 if "?" in t0 else 0)
                sc -= 4 if WEAK_OPEN.match(t0) else 0
                sc += 1 if len(t0.split()) <= 16 else -2
                sc += min(2, len(HOOK.findall(" ".join(x[2] for x in sents[i:j + 1]))) * 0.3)
                if any(not (end <= u0 or s0 >= u1) for u0, u1 in used):
                    break
                cand.append((sc, s0, end, t0))
                break
    cand.sort(reverse=True)
    pick = []
    for c in cand:
        if all(c[2] <= p[1] or c[1] >= p[2] for p in pick):
            pick.append(c)
        if len(pick) == n:
            break
    return sorted(pick, key=lambda x: x[1])


def _ass_time(x):
    return f"{int(x // 3600)}:{int(x % 3600 // 60):02d}:{x % 60:05.2f}"


def build_ass(cues, start, end, head, cta, fit):
    dur = end - start
    hy = 330
    lines = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 1080", "PlayResY: 1920", "WrapStyle: 0", "[V4+ Styles]",
             "Format: Name,Fontname,Fontsize,PrimaryColour,SecondaryColour,OutlineColour,BackColour,Bold,Italic,Underline,StrikeOut,"
             "ScaleX,ScaleY,Spacing,Angle,BorderStyle,Outline,Shadow,Alignment,MarginL,MarginR,MarginV,Encoding",
             "Style: Cap,Anton,84,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,7,2,8,70,70,0,1",
             "Style: H1,Anton,112,&H00FFFFFF,&H00FFFFFF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,8,2,8,40,40,0,1",
             "Style: H2,Anton,112,&H002CC7FF,&H002CC7FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,8,2,8,40,40,0,1",
             "Style: Cta,Anton,84,&H002CC7FF,&H002CC7FF,&H00000000,&H80000000,0,0,0,0,100,100,0,0,1,7,2,2,40,40,0,1",
             "[Events]", "Format: Layer,Start,End,Style,Name,MarginL,MarginR,MarginV,Effect,Text"]
    parts = [p.strip().upper() for p in head.split("|")][:2]
    for k, p in enumerate(parts):
        lines.append(f"Dialogue: 1,{_ass_time(0)},{_ass_time(dur)},{'H1' if k == 0 else 'H2'},,0,0,0,,"
                     f"{{\\pos(540,{hy - 150 + k * 135})\\an8}}{p}")
    capy = 1300 if fit == "43" else 1190
    cs = []
    for s0, e0, t0 in cues:   # long cues are cut into short phrases (<= 7 words), times spread by characters
        if e0 <= start or s0 >= end:
            continue
        w = t0.split()
        ch = [" ".join(w[i:i + 7]) for i in range(0, len(w), 7)]
        if len(ch) > 1 and len(ch[-1].split()) < 3:
            last = ch.pop()
            ch[-1] += " " + last
        tot = sum(len(c) for c in ch) or 1
        acc = 0
        for c in ch:
            cs.append((s0 + (e0 - s0) * acc / tot, s0 + (e0 - s0) * (acc + len(c)) / tot, c))
            acc += len(c)
    cs = [c for c in cs if c[1] > start and c[0] < end]
    for i, (s, e, t) in enumerate(cs):
        a = max(0.0, s - start)
        b = min(dur, e - start)
        if i + 1 < len(cs):
            b = min(b, max(a + 0.2, cs[i + 1][0] - start - 0.02))
        lines.append(f"Dialogue: 0,{_ass_time(a)},{_ass_time(b)},Cap,,0,0,0,,{{\\pos(540,{capy})\\an8}}{t}")
    lines.append(f"Dialogue: 2,{_ass_time(dur - 3.5)},{_ass_time(dur)},Cta,,0,0,0,,{{\\pos(540,1840)\\an2}}{cta}")
    return "\n".join(lines) + "\n"


def rel(p):
    return Path(p).resolve().relative_to(ROOT).as_posix()


def render(src, start, end, head, cta, subs, out, fit="43"):
    out = Path(out)
    out.parent.mkdir(parents=True, exist_ok=True)
    ass = out.with_suffix(".ass")
    ass.write_text(build_ass(parse_subs(subs), start, end, head, cta, fit), encoding="utf-8")
    dur = end - start
    if fit == "43":
        fg, fy = "crop=1440:1080:240:0,scale=1080:810", 440
    else:
        fg, fy = "scale=1080:608", 520
    fc = (f"[0:v]split=2[a][b];[a]scale=1080:1920:force_original_aspect_ratio=increase,crop=1080:1920,boxblur=28:4,"
          f"eq=brightness=-0.18[bg];[b]{fg}[f];[bg][f]overlay=0:{fy}[m];"
          f"[m]subtitles={rel(ass)}:fontsdir={FONT_DIR}[v]")
    af = f"afade=t=in:d=0.15,afade=t=out:st={dur - 0.15:.3f}:d=0.15"
    cmd = ["ffmpeg", "-y", "-hide_banner", "-loglevel", "error", "-threads", "2", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}",
           "-i", str(Path(src).resolve()), "-filter_complex_threads", "2", "-filter_complex", fc, "-map", "[v]", "-map", "0:a",
           "-af", af, "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "160k", "-movflags", "+faststart", "-t", f"{dur:.3f}", rel(out)]
    subprocess.run(cmd, check=True, cwd=ROOT)
    return out


def sheet(video, out_jpg, step=1.0):
    from PIL import Image
    tmp = Path(video).parent / "_f"
    tmp.mkdir(exist_ok=True)
    for f in tmp.glob("*.png"):
        f.unlink()
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", str(video), "-vf", f"fps=1/{step},scale=216:384",
                    str(tmp / "f%03d.png")], check=True)
    fr = sorted(tmp.glob("f*.png"))
    cols = 10
    rows = (len(fr) + cols - 1) // cols
    im = Image.new("RGB", (cols * 216, rows * 384))
    for i, f in enumerate(fr):
        im.paste(Image.open(f), ((i % cols) * 216, (i // cols) * 384))
    im.save(out_jpg, quality=82)
    for f in fr:
        f.unlink()
    tmp.rmdir()


def qa(video, cues, start, end, snapped):
    probs = []
    pr = json.loads(subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,width,height:format=duration",
                                    "-of", "json", str(video)], capture_output=True, text=True).stdout)
    v = [s for s in pr["streams"] if s["codec_type"] == "video"][0]
    d = float(pr["format"]["duration"])
    if (v["width"], v["height"]) != (1080, 1920):
        probs.append("size")
    if not 19.5 <= d <= 45.5:
        probs.append(f"duration {d:.1f}")
    if not any(s["codec_type"] == "audio" for s in pr["streams"]):
        probs.append("no audio")
    cs = [c for c in cues if c[1] > start and c[0] < end]
    if not cs or cs[0][0] - start > 0.8:
        probs.append("first caption late")
    for a, b in zip(cs, cs[1:]):
        if b[0] - a[1] > 2.5:
            probs.append(f"caption gap at {a[1] - start:.1f}")
    if not snapped:
        probs.append("no voice pause found at a cut (check by ear)")
    return probs


def run_plan(plan_path, only=None):
    plan = yaml.safe_load(Path(plan_path).read_text(encoding="utf-8"))
    done = []
    for ch in plan["channels"]:
        L = ch["long"]
        cues = parse_subs(L["subs"])
        sents = sentences(cues)
        for sh in ch["shorts"]:
            if only and sh["slug"] not in only:
                continue
            d = ROOT / "factory" / "shorts" / ch["channel"] / sh["slug"]
            sh = dict(sh)
            if L.get("snap", "voice") == "srt":   # subtitle cues are exact (DS): cut on sentence starts / ends
                sh["start"] = min(sents, key=lambda x: abs(x[0] - sh["start"]))[0] - 0.05
                sh["end"] = min(sents, key=lambda x: abs(x[1] - sh["end"]))[1] + 0.25
                ok1 = ok2 = True
            else:
                sh["start"], ok1 = snap(L["video"], sh["start"], "start")
                sh["end"], ok2 = snap(L["video"], sh["end"], "end")
                if not ok1:
                    sh["start"] = min(sents, key=lambda x: abs(x[0] - sh["start"]))[0]
                    ok1 = True
                if not ok2:
                    sh["end"] = min(sents, key=lambda x: abs(x[1] - sh["end"]))[1] + 0.2
                    ok2 = True
            cta = L.get("cta", "FULL VIDEO ON THE CHANNEL")
            mp4 = render(L["video"], sh["start"], sh["end"], sh["head"], cta, L["subs"], d / "short.mp4", sh.get("fit") or L.get("fit", "43"))
            sheet(mp4, d / "sheet.jpg")
            probs = qa(mp4, cues, sh["start"], sh["end"], ok1 and ok2)
            link = f"https://youtu.be/{L['id']}" if L.get("id") else None
            desc = (sh.get("desc", "") + ("\n\n" if sh.get("desc") else "")
                    + (f"Full video: {link}\n" if link else "Full video: (long not public yet, do not upload)\n")
                    + f"{L['title']}\n\n" + ch.get("footer", "") + "\n#Shorts")
            meta = {"channel": ch["channel"], "slug": sh["slug"], "title": sh["title"], "description": desc,
                    "tags": sh.get("tags", []) + ["shorts"], "video": str(d / "short.mp4"), "long_id": L.get("id"),
                    "window": [round(sh["start"], 2), round(sh["end"], 2)], "problems": probs, "looked": False, "ready": False,
                    "visibility": "private",
                    "note": "shorts_cut render; set looked=true + ready=true only after viewing sheet.jpg"}
            (d / "meta.json").write_text(json.dumps(meta, indent=1), encoding="utf-8")
            done.append((ch["channel"], sh["slug"], probs))
            print(ch["channel"], sh["slug"], "QA:", probs or "ok", flush=True)
    return done


if __name__ == "__main__":
    a = sys.argv[1:]
    if len(a) >= 3 and a[0] == "windows":
        opt = {a[i]: a[i + 1] for i in range(3, len(a) - 1, 2)}
        ss = sentences(parse_subs(a[2]))
        for sc, s, e, t in windows(ss, int(opt.get("--n", 12)), float(opt.get("--min", 22)), float(opt.get("--max", 44))):
            print(f"{s:7.1f} {e:7.1f} {e - s:4.1f}s score {sc:4.1f} | {t[:110]}")
    elif len(a) >= 2 and a[0] == "render":
        only = a[a.index("--only") + 1].split(",") if "--only" in a else None
        run_plan(a[1], only)
    else:
        raise SystemExit(__doc__)
