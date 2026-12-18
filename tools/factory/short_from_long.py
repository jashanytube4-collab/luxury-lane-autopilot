"""Cut a vertical YouTube Short (1080x1920) from a finished long video (laptop only, no Claude). Owner rule 69.

    python -m tools.factory.short_from_long <long.mp4> <start_s> <end_s> "HEADLINE|SECOND LINE" <out.mp4> [captions.srt|.ass]

Layout: navy background; the centre 4:3 of the long (full 1080 px width, 810 px high) sits in the middle; the headline (Anton,
white + gold line) above it; large captions from the given srt/ass below it (times are relative to the long, so the window
must start at 0 or the caption file be pre-shifted); audio cut at the same window with 0.15 s fades. Cut at a sentence boundary (check the .srt/.ass) and look at
frames before uploading (every second, rule 52)."""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
CROP_X = int(__import__("os").environ.get("SHORT_CROP_X", "270"))   # 330 hides the rule-67 presenter window
FONT = "assets/fonts/Anton-Regular.ttf"


def build(src: str, start: float, end: float, headline: str, out: str, subs: str | None = None) -> Path:
    dur = end - start
    parts = [p.strip().upper() for p in headline.split("|")][:2]
    draw = []
    ys = [230, 350]
    cols = ["white", "0xFFC72C"]
    for i, t in enumerate(parts):
        t = t.replace("'", "").replace(":", " ").replace("%", " percent")
        draw.append(f"drawtext=fontfile={FONT}:text='{t}':fontsize=104:fontcolor={cols[i]}:borderw=6:bordercolor=black:"
                    f"x=(w-text_w)/2:y={ys[i]}")
    chain = ",".join(draw)
    if subs:
        sp = str(Path(subs)).replace("\\", "/").replace(":", "\\\\:")
        style = "FontName=Anton,FontSize=15,PrimaryColour=&H00FFFFFF,OutlineColour=&H00000000,BorderStyle=1,Outline=3,Alignment=2,MarginV=64"
        chain += f",subtitles='{sp}':fontsdir=assets/fonts:force_style='{style}'"
    fc = (f"color=c=0x0b1626:s=1080x1920:r=30[bg];[0:v]crop=1440:1080:{CROP_X}:0,scale=1080:810[fg];"
          f"[bg][fg]overlay=0:520:shortest=1[m];[m]{chain}[v]")
    cmd = ["ffmpeg", "-y", "-ss", f"{start:.3f}", "-t", f"{dur:.3f}", "-i", src,
           "-filter_complex", fc, "-map", "[v]", "-map", "0:a",
           "-af", f"afade=t=in:d=0.15,afade=t=out:st={dur - 0.15:.3f}:d=0.15",
           "-c:v", "libx264", "-preset", "medium", "-crf", "19", "-pix_fmt", "yuv420p", "-r", "30",
           "-c:a", "aac", "-b:a", "192k", "-movflags", "+faststart", "-t", f"{dur:.3f}", out]
    subprocess.run(cmd, check=True, cwd=ROOT)
    return Path(out)


if __name__ == "__main__":
    if len(sys.argv) not in (6, 7):
        raise SystemExit(__doc__)
    print(build(sys.argv[1], float(sys.argv[2]), float(sys.argv[3]), sys.argv[4], sys.argv[5],
                sys.argv[6] if len(sys.argv) == 7 else None))
