import os
import tempfile

import pytest

from app import create_app
from app.database import init_db


@pytest.fixture()
def client():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db_url = f"sqlite:///{db_path}"

    app = create_app(
        {
            "TESTING": True,
            "DATABASE_URL": db_url,
            "SKIP_SEED": True,
        }
    )
    with app.test_client() as test_client:
        yield test_client

    import app.database as db_module

    db_module.ScopedSession.remove()
    db_module.engine.dispose()
    for ext in ("", "-wal", "-shm"):
        p = db_path + ext
        if os.path.exists(p):
            os.remove(p)


def test_pages_render_and_health_check(client):
    for route in ("/", "/posts", "/calendar", "/create", "/analytics", "/settings", "/health"):
        resp = client.get(route)
        assert resp.status_code == 200, f"Route {route} returned {resp.status_code}"

    health = client.get("/health").get_json()
    assert health["status"] == "ok"
    assert health["database"] == "connected"


def test_create_edit_schedule_filter_delete_post_lifecycle(client):
    # 1. Create a Draft post
    create_resp = client.post(
        "/api/posts",
        json={
            "title": "Spring Campaign Teaser",
            "platform": "Instagram",
            "caption": "Fresh drops arriving soon.",
            "hashtags": "spring fashion newarrivals",
            "content_type": "Carousel",
            "status": "Draft",
        },
    )
    assert create_resp.status_code == 201
    post = create_resp.get_json()["post"]
    post_id = post["id"]
    assert post["platform"] == "Instagram"
    assert post["hashtags"] == "#spring #fashion #newarrivals"
    assert post["status"] == "Draft"

    # 2. Create a LinkedIn post
    li_resp = client.post(
        "/api/posts",
        json={
            "title": "Engineering Architecture Notes",
            "platform": "LinkedIn",
            "caption": "How we run MCP without embedding AI keys in our app.",
            "hashtags": "#MCP #Architecture",
            "content_type": "Text",
            "scheduled_date": "2026-12-22",
            "scheduled_time": "09:30",
            "status": "Scheduled",
        },
    )
    assert li_resp.status_code == 201

    # 3. Edit the first post
    edit_resp = client.put(
        f"/api/posts/{post_id}",
        json={
            "title": "Spring Campaign Launch",
            "caption": "Updated launch copy for Instagram carousel.",
        },
    )
    assert edit_resp.status_code == 200
    updated = edit_resp.get_json()["post"]
    assert updated["title"] == "Spring Campaign Launch"
    assert updated["caption"] == "Updated launch copy for Instagram carousel."
    assert updated["platform"] == "Instagram"

    # 4. Schedule the first post
    sched_resp = client.post(
        f"/api/posts/{post_id}/schedule",
        json={"scheduled_date": "2026-12-20", "scheduled_time": "10:00 AM"},
    )
    assert sched_resp.status_code == 200
    scheduled = sched_resp.get_json()["post"]
    assert scheduled["status"] == "Scheduled"
    assert scheduled["scheduled_date"] == "2026-12-20"
    assert scheduled["scheduled_time"] == "10:00"

    # 5. Filter by platform & status
    ig_list = client.get("/api/posts?platform=Instagram&status=Scheduled").get_json()
    assert ig_list["count"] == 1
    assert ig_list["posts"][0]["id"] == post_id

    search_list = client.get("/api/posts?search=Architecture").get_json()
    assert search_list["count"] == 1
    assert search_list["posts"][0]["platform"] == "LinkedIn"

    # 6. Calendar range query
    cal_resp = client.get("/api/calendar?start_date=2026-12-01&end_date=2026-12-31").get_json()
    assert cal_resp["count"] == 2

    # 7. Dynamic analytics verification
    analytics = client.get("/api/analytics").get_json()["analytics"]
    assert analytics["total_posts"] == 2
    assert analytics["scheduled_posts"] == 2
    assert analytics["draft_posts"] == 0
    assert analytics["by_platform"]["Instagram"] == 1
    assert analytics["by_platform"]["LinkedIn"] == 1

    # 8. Check /posts/<id>/edit renders cleanly and /api/activity + /api/settings work
    edit_page = client.get(f"/posts/{post_id}/edit")
    assert edit_page.status_code == 200
    assert b"Spring Campaign Launch" in edit_page.data

    activity_resp = client.get("/api/activity").get_json()
    assert activity_resp["success"] is True
    assert len(activity_resp["activities"]) >= 2

    settings_put = client.put(
        "/api/settings",
        json={
            "workspace_name": "Acme Social",
            "user_name": "Jane Doe",
            "user_email": "jane@acme.com",
            "default_platform": "LinkedIn",
            "weekly_post_goal": 15,
            "timezone": "America/New_York",
        },
    )
    assert settings_put.status_code == 200
    assert settings_put.get_json()["settings"]["workspace_name"] == "Acme Social"

    # 9. Delete the first post
    del_resp = client.delete(f"/api/posts/{post_id}")
    assert del_resp.status_code == 200
    assert client.get(f"/api/posts/{post_id}").status_code == 404


def test_validation_and_idempotent_seeding(client):
    # Invalid platform
    bad_plat = client.post(
        "/api/posts",
        json={"title": "Test", "platform": "TikTok", "caption": "Hi"},
    )
    assert bad_plat.status_code == 400

    # Scheduled without date
    bad_sched = client.post(
        "/api/posts",
        json={"title": "Test", "platform": "Instagram", "caption": "Hi", "status": "Scheduled"},
    )
    assert bad_sched.status_code == 400

    # Idempotent seeding must not duplicate records
    init_db(seed=True)
    first_count = client.get("/api/posts").get_json()["count"]
    init_db(seed=True)
    second_count = client.get("/api/posts").get_json()["count"]
    assert first_count == second_count
    assert first_count > 0
