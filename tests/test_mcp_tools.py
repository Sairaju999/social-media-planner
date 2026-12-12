import json
import os
import socket
import tempfile
import threading
import time

import anyio
import httpx
import pytest
import uvicorn
from mcp.client.session import ClientSession
from mcp.client.streamable_http import streamable_http_client

import app.database as db_module
from app import create_app
from mcp_server.server import BearerAuthGuardMiddleware, create_mcp_server


def _free_port() -> int:
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def _parse_tool_json(call_result) -> dict:
    assert call_result.content, "Expected non-empty MCP tool response content"
    text = call_result.content[0].text
    return json.loads(text)


def _cleanup_db(db_path: str) -> None:
    db_module.ScopedSession.remove()
    db_module.engine.dispose()
    for ext in ("", "-wal", "-shm"):
        p = db_path + ext
        if os.path.exists(p):
            os.remove(p)


@pytest.fixture()
def shared_env():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db_url = f"sqlite:///{db_path}"

    db_module.configure_database(db_url)
    db_module.init_db(seed=False)
    flask_app = create_app({"TESTING": True, "DATABASE_URL": db_url, "SKIP_SEED": True})

    port = _free_port()
    mcp = create_mcp_server(host="127.0.0.1", port=port, streamable_http_path="/mcp", seed=False)
    mcp_asgi = mcp.streamable_http_app()

    config = uvicorn.Config(mcp_asgi, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.time() + 10
    with httpx.Client(trust_env=False) as probe:
        while time.time() < deadline:
            try:
                r = probe.get(f"http://127.0.0.1:{port}/health", timeout=0.5)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            server.should_exit = True
            raise RuntimeError("MCP test server did not start in time")

    try:
        yield {
            "mcp_url": f"http://127.0.0.1:{port}/mcp",
            "health_url": f"http://127.0.0.1:{port}/health",
            "flask_client": flask_app.test_client(),
        }
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        _cleanup_db(db_path)


def test_mcp_streamable_http_end_to_end_claude_workflows(shared_env):
    mcp_url = shared_env["mcp_url"]
    flask_client = shared_env["flask_client"]

    async def run_mcp_scenario():
        async with httpx.AsyncClient(
            trust_env=False, timeout=httpx.Timeout(30.0, read=300.0)
        ) as http_client:
            async with streamable_http_client(mcp_url, http_client=http_client) as (
                read_stream,
                write_stream,
                _,
            ):
                async with ClientSession(read_stream, write_stream) as session:
                    await session.initialize()

                    # Verify all 8 tools are exposed
                    tools_result = await session.list_tools()
                    tool_names = {t.name for t in tools_result.tools}
                    expected_tools = {
                        "create_post",
                        "get_all_posts",
                        "get_post",
                        "update_post",
                        "delete_post",
                        "schedule_post",
                        "get_content_calendar",
                        "get_analytics",
                    }
                    assert expected_tools.issubset(tool_names)

                    # Workflow 1: Claude creates 5 Instagram posts for winter clothing collection
                    created_ids = []
                    for idx in range(1, 6):
                        res = await session.call_tool(
                            "create_post",
                            {
                                "title": f"Winter Collection Look #{idx}",
                                "platform": "Instagram",
                                "caption": f"Stay warm in style with drop #{idx} from our Winter Edit.",
                                "hashtags": "#WinterCollection #CozyStyle #Outerwear",
                                "content_type": "Carousel",
                                "status": "Draft",
                            },
                        )
                        data = _parse_tool_json(res)
                        assert data["success"] is True
                        created_ids.append(data["post"]["id"])

                    # Also create a scheduled LinkedIn post
                    li_res = await session.call_tool(
                        "create_post",
                        {
                            "title": "B2B Thought Leadership",
                            "platform": "LinkedIn",
                            "caption": "How teams scale social content operations.",
                            "hashtags": "#ContentOps #B2B",
                            "content_type": "Text",
                            "scheduled_date": "2026-12-18",
                            "scheduled_time": "09:00",
                            "status": "Scheduled",
                        },
                    )
                    li_data = _parse_tool_json(li_res)
                    assert li_data["success"] is True
                    li_id = li_data["post"]["id"]

                    # Workflow 2: Query scheduled LinkedIn posts
                    filtered = _parse_tool_json(
                        await session.call_tool(
                            "get_all_posts",
                            {"platform": "LinkedIn", "status": "Scheduled"},
                        )
                    )
                    assert filtered["success"] is True
                    assert filtered["count"] == 1
                    assert filtered["posts"][0]["id"] == li_id

                    # Workflow 3: Reschedule post #3 to Dec 20, 2026 at 10 AM
                    target_id = created_ids[2]
                    sched = _parse_tool_json(
                        await session.call_tool(
                            "schedule_post",
                            {
                                "post_id": target_id,
                                "scheduled_date": "2026-12-20",
                                "scheduled_time": "10:00 AM",
                            },
                        )
                    )
                    assert sched["success"] is True
                    assert sched["post"]["scheduled_date"] == "2026-12-20"
                    assert sched["post"]["scheduled_time"] == "10:00"
                    assert sched["post"]["status"] == "Scheduled"

                    # Partial update (only caption changed; title and platform preserved)
                    upd = _parse_tool_json(
                        await session.call_tool(
                            "update_post",
                            {
                                "post_id": created_ids[0],
                                "caption": "Updated winter fleece caption via Claude MCP.",
                            },
                        )
                    )
                    assert upd["success"] is True
                    assert upd["post"]["title"] == "Winter Collection Look #1"
                    assert upd["post"]["caption"] == "Updated winter fleece caption via Claude MCP."

                    # get_post
                    single = _parse_tool_json(
                        await session.call_tool("get_post", {"post_id": target_id})
                    )
                    assert single["success"] is True
                    assert single["post"]["id"] == target_id

                    # get_content_calendar
                    cal = _parse_tool_json(
                        await session.call_tool(
                            "get_content_calendar",
                            {"start_date": "2026-12-01", "end_date": "2026-12-31"},
                        )
                    )
                    assert cal["success"] is True
                    assert cal["count"] == 2

                    # get_analytics
                    stats = _parse_tool_json(await session.call_tool("get_analytics", {}))
                    assert stats["success"] is True
                    assert stats["analytics"]["total_posts"] == 6
                    assert stats["analytics"]["by_platform"]["Instagram"] == 5
                    assert stats["analytics"]["by_platform"]["LinkedIn"] == 1
                    assert stats["analytics"]["scheduled_posts"] == 2
                    assert stats["analytics"]["draft_posts"] == 4

                    # delete_post
                    deleted = _parse_tool_json(
                        await session.call_tool("delete_post", {"post_id": created_ids[4]})
                    )
                    assert deleted["success"] is True

                    # Error handling: non-existent post & invalid platform
                    missing = _parse_tool_json(
                        await session.call_tool("get_post", {"post_id": 99999})
                    )
                    assert missing["success"] is False
                    assert "not found" in missing["error"].lower()

                    invalid = _parse_tool_json(
                        await session.call_tool(
                            "create_post",
                            {"title": "Bad", "platform": "MySpace", "caption": "Oops"},
                        )
                    )
                    assert invalid["success"] is False

    anyio.run(run_mcp_scenario)

    # Verify the exact same posts & analytics appear in the Flask web application
    flask_posts = flask_client.get("/api/posts").get_json()
    assert flask_posts["count"] == 5

    flask_analytics = flask_client.get("/api/analytics").get_json()["analytics"]
    assert flask_analytics["total_posts"] == 5
    assert flask_analytics["scheduled_posts"] == 2
    assert flask_analytics["draft_posts"] == 3

    # Verify activity log tracked Claude MCP operations
    activity = flask_client.get("/api/activity").get_json()["activities"]
    assert any(item["source"] == "Claude MCP" for item in activity)


def test_mcp_bearer_auth_guard():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db_url = f"sqlite:///{db_path}"
    db_module.configure_database(db_url)

    try:
        mcp = create_mcp_server(streamable_http_path="/mcp", seed=False)
        app = mcp.streamable_http_app()
        app.add_middleware(BearerAuthGuardMiddleware, api_key="secret-demo-token", protected_prefix="/mcp")

        from starlette.testclient import TestClient

        with TestClient(app) as client:
            unauth = client.post("/mcp", json={})
            assert unauth.status_code == 401

            wrong = client.post("/mcp", headers={"Authorization": "Bearer wrong-token"}, json={})
            assert wrong.status_code == 401
    finally:
        _cleanup_db(db_path)


def test_unified_asgi_serves_flask_and_mcp():
    fd, db_path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    db_url = f"sqlite:///{db_path}"

    from asgi import create_unified_app

    unified = create_unified_app(
        {"TESTING": True, "DATABASE_URL": db_url, "SKIP_SEED": True}
    )
    port = _free_port()
    config = uvicorn.Config(unified, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    deadline = time.time() + 10
    with httpx.Client(trust_env=False) as probe:
        while time.time() < deadline:
            try:
                r = probe.get(f"http://127.0.0.1:{port}/health", timeout=0.5)
                if r.status_code == 200:
                    break
            except Exception:
                time.sleep(0.1)
        else:
            server.should_exit = True
            raise RuntimeError("Unified ASGI server did not start in time")

    try:
        with httpx.Client(trust_env=False) as client:
            # 1. Verify Flask web UI & REST API work on root
            page = client.get(f"http://127.0.0.1:{port}/", timeout=5)
            assert page.status_code == 200
            assert "Social Media Planner" in page.text

            # 2. Verify MCP Streamable HTTP works on /mcp without redirects
            async def check_unified_mcp():
                async with httpx.AsyncClient(
                    trust_env=False, timeout=httpx.Timeout(30.0, read=300.0)
                ) as http_client:
                    async with streamable_http_client(
                        f"http://127.0.0.1:{port}/mcp",
                        http_client=http_client,
                    ) as (r, w, _):
                        async with ClientSession(r, w) as session:
                            await session.initialize()
                            res = _parse_tool_json(
                                await session.call_tool(
                                    "create_post",
                                    {
                                        "title": "Unified Endpoint Post",
                                        "platform": "X (Twitter)",
                                        "caption": "Created through /mcp on the unified ASGI app!",
                                        "hashtags": "#MCP #Render",
                                        "content_type": "Text",
                                        "status": "Draft",
                                    },
                                )
                            )
                            assert res["success"] is True
                            return res["post"]["id"]

            created_id = anyio.run(check_unified_mcp)

            # 3. Verify Flask REST API immediately sees the MCP-created post
            api_res = client.get(f"http://127.0.0.1:{port}/api/posts/{created_id}", timeout=5)
            assert api_res.status_code == 200
            assert api_res.json()["post"]["title"] == "Unified Endpoint Post"
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        _cleanup_db(db_path)
