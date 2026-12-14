from tools.related_video import pick


def test_pick_alternates_by_publish_time():
    shorts = [{"video_id": v, "at": at} for v, at in
              [("c", "2026-12-15T09:00"), ("a", "2026-12-15T07:00"), ("d", "2026-12-15T10:00"), ("b", "2026-12-15T08:00")]]
    linked, control = pick(shorts, 2)
    assert [s["video_id"] for s in linked] == ["a", "c"]
    assert [s["video_id"] for s in control] == ["b", "d"]


def test_pick_every_one_links_all():
    shorts = [{"video_id": "x", "at": "1"}, {"video_id": "y", "at": "2"}]
    linked, control = pick(shorts, 1)
    assert len(linked) == 2 and control == []
