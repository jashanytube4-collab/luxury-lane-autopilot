from datetime import date

from tools import ds_posts


def test_build_two_per_day_with_cta():
    posts = ds_posts.build(days=3, per_day=2, start=date(2026, 12, 22), topics=["A title", "B title"])
    assert len(posts) == 6
    assert posts[0]["date"] == "2026-12-22" and posts[2]["date"] == "2026-12-23"
    assert all(p["caption"].endswith(ds_posts.CTA) for p in posts)
    assert "@" not in posts[0]["caption"]


def test_build_empty_topics():
    assert ds_posts.build(topics=[]) == []


def test_titles_reads_ready_only(tmp_path):
    f = tmp_path / "t.yaml"
    f.write_text('- slug: a\n  title_a: "Alpha"\n  status: ready 2026-12-19\n'
                 '- slug: b\n  title_a: "Beta"\n  status: used\n', encoding="utf-8")
    assert ds_posts.titles(f) == ["Alpha"]


def test_slug_titles_reads_ready_ids(tmp_path):
    f = tmp_path / "t.yaml"
    f.write_text("topics:\n  - id: lock-in-effect\n    status: ready 2026-12-19\n"
                 "  - id: old-one\n    status: used\n"
                 "  - id: points-vs-rate\n    status: 'chosen 2026-12-20'\n", encoding="utf-8")
    assert ds_posts.slug_titles(f) == ["lock in effect", "points vs rate"]
