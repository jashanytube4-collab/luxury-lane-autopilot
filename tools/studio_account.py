"""Which signed-in Studio browser profile a factory channel needs.

The Studio tools open work/studio_profile. Some factory channels live only under the second sign-in
(work/studio_profile2): their factory/registry.json row carries "studio_profile". use_for(channel) points
tools.studio_tool at that profile for the rest of the process.
"""
from __future__ import annotations

import json
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
DEFAULT = "studio_profile"
REGISTRY = ROOT / "factory" / "registry.json"


def profile_for(channel: str, registry: Path = REGISTRY) -> str:
    for row in json.loads(registry.read_text(encoding="utf-8")):
        if row.get("key") == channel:
            return row.get("studio_profile") or DEFAULT
    return DEFAULT


def use_for(channel: str) -> bool:
    """Select the channel's profile. True = the default profile (only there may ensure_luxury run afterwards)."""
    name = profile_for(channel)
    if name == DEFAULT:
        return True
    import tools.studio_tool as st
    path = ROOT / "work" / name
    if not path.is_dir():
        raise SystemExit(f"{channel}: Studio profile work/{name} is missing (the owner must sign in once)")
    st.PROFILE = path
    return False
