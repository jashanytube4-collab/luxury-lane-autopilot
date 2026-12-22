from tools.tag_seconds import MIN_FREE_MB, busy_reason

QUIET = "python.exe python -m tools.rocky_telegram\npython.exe python -m tools.factory.idle_worker"


def test_quiet_laptop_may_tag():
    assert busy_reason(QUIET, MIN_FREE_MB) is None


def test_heavy_jobs_block_tagging_even_with_free_ram():
    for job in ("python.exe python -u -m tools.plan_check two_seconds",
                "python.exe python -u work\\factory_fable\\deepspace\\run_177_full.py",
                "ffmpeg.exe ffmpeg -i a.mp4 b.mp4"):
        assert "heavy job" in busy_reason(QUIET + "\n" + job, 8000)


def test_low_ram_blocks_tagging():
    assert "RAM free" in busy_reason(QUIET, MIN_FREE_MB - 1)
