from pathlib import Path

from tools import idle_worker


def test_backup_packs_are_not_packs():
    assert idle_worker._is_pack(Path("factory/scripts/abyssarchive/giant-squid-v3.json"))
    assert not idle_worker._is_pack(Path("factory/scripts/abyssarchive/giant-squid-v3.pre_r5.json"))
    assert not idle_worker._is_pack(Path("factory/scripts/abyssarchive/giant-squid.bak.json"))
    assert not idle_worker._is_pack(Path("factory/scripts/abyssarchive/_draft.json"))
