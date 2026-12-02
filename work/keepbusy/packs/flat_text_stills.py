"""QA sheet of only the TEXT cards of a flat pack (wrap/size check). usage: ch slug outdir"""
import json, sys
from pathlib import Path
from PIL import Image
from tools.factory import flat
ch, slug, out = sys.argv[1], sys.argv[2], Path(sys.argv[3]); out.mkdir(parents=True, exist_ok=True)
prof = json.loads(Path(f"factory/profiles/{ch}.json").read_text(encoding="utf-8"))
pack = json.loads(Path(f"factory/scripts/{ch}/{slug}.json").read_text(encoding="utf-8"))
ims = []
for bi, b in enumerate(pack["beats"]):
    for si, sc in enumerate(b["scene"]):
        if sc["kind"] != "text":
            continue
        ctx = flat.Ctx(prof, bi * 3 + si, 0, 5.0)
        depth, seed, frame = flat.SCENES["text"](sc, ctx)
        im = flat.backdrop(4.0, depth, seed); frame(4.0, im)
        ims.append(im.convert("RGB").resize((400, 225)))
cols = 7
sheet = Image.new("RGB", (400 * cols, 225 * ((len(ims) + cols - 1) // cols)), "white")
for i, im in enumerate(ims):
    sheet.paste(im, ((i % cols) * 400, (i // cols) * 225))
sheet.save(out / "text_sheet.jpg", quality=80); print(len(ims), "text cards")
