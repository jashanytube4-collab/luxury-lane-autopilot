import re
from pathlib import Path

from tools.factory import maps

ROOT = Path(__file__).resolve().parents[1] / "tools" / "factory"


def test_every_maps_sfx_event_exists_in_bank():
    bank = set(maps.sfx_bank(8000))
    used = set()
    for f in sorted(ROOT.glob("maps*.py")):
        used |= set(re.findall(r'ev\([^)]*"(m_[a-z_]+)"', f.read_text(encoding="utf-8")))
    assert used, "no maps sfx events found"
    assert used <= bank, f"unknown maps sfx: {sorted(used - bank)}"
