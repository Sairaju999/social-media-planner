from __future__ import annotations

import secrets
from typing import Any

import uvicorn
from mcp.server.fastmcp import FastMCP
from mcp.server.transport_security import TransportSecuritySettings
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from starlette.middleware.base import BaseHTTPMiddleware
from starlette.requests import Request
from starlette.responses import JSONResponse

from app.database import get_db_session, init_db
from app.services import post_service
from app.services.post_service import NotFoundError, ValidationError
from config import Config


def create_mcp_server(
    *,
    host: str | None = None,
    port: int | None = None,
    streamable_http_path: str = "/mcp",
    seed: bool = True,
) -> FastMCP:
    """Create and configure the FastMCP server with all 8 Social Media Planner tools."""
    init_db(seed=seed)

    mcp = FastMCP(
        name="Social Media Planner",
        instructions=(
            "Manage social media posts, drafts, content calendars, and analytics stored in "
            "the Social Media Planner SQLite database. Generate captions, hashtags, and content "
            "strategies yourself, then persist and schedule them with these tools."
        ),
        host=host or Config.MCP_HOST,
        port=port or Config.MCP_PORT,
        streamable_http_path=streamable_http_path,
        # Allow reverse-proxied public hostnames (e.g., *.onrender.com) for remote Claude MCP
        transport_security=TransportSecuritySettings(enable_dns_rebinding_protection=False),
    )

    @mcp.custom_route("/health", methods=["GET"])
    async def mcp_health(_request: Request):
        try:
            with get_db_session() as session:
                session.execute(text("SELECT 1"))
                total = session.execute(text("SELECT COUNT(*) FROM posts")).scalar_one()
            return JSONResponse(
                {
                    "status": "ok",
                    "service": "social-media-planner-mcp",
                    "transport": "streamable-http",
                    "database": "connected",
                    "total_posts": total,
                }
            )
        except SQLAlchemyError as exc:
            return JSONResponse({"status": "error", "error": str(exc)}, status_code=500)

    @mcp.tool()
    def create_post(
        title: str,
        platform: str,
        caption: str,
        hashtags: str = "",
        content_type: str = "Image",
        scheduled_date: str | None = None,
        scheduled_time: str | None = None,
        status: str = "Draft",
    ) -> dict[str, Any]:
        """Create a new social media post in the Social Media Planner database.

        Args:
            title: Short descriptive title of the post.
            platform: Target platform ('Instagram', 'Facebook', 'LinkedIn', or 'X (Twitter)').
            caption: Full body text / caption for the social post.
            hashtags: Space or comma separated hashtags (e.g. '#winter #fashion').
            content_type: One of 'Image', 'Video', 'Carousel', or 'Text'.
            scheduled_date: Optional ISO date 'YYYY-MM-DD' (required if status is 'Scheduled').
            scheduled_time: Optional time 'HH:MM' (24h) or 'HH:MM AM/PM'.
            status: One of 'Draft', 'Scheduled', or 'Published'. Defaults to 'Draft'.
        """
        try:
            with get_db_session() as session:
                post = post_service.create_post(
                    session,
                    title=title,
                    platform=platform,
                    caption=caption,
                    hashtags=hashtags,
                    content_type=content_type,
                    scheduled_date=scheduled_date,
                    scheduled_time=scheduled_time,
                    status=status,
                    source="Claude MCP",
                )
                return {
                    "success": True,
                    "message": f"Created post #{post.id} '{post.title}' for {post.platform} ({post.status}).",
                    "post": post.to_dict(),
                }
        except ValidationError as exc:
            return {"success": False, "error": str(exc)}
        except SQLAlchemyError as exc:
            return {"success": False, "error": f"Database error while creating post: {exc}"}

    @mcp.tool()
    def get_all_posts(
        platform: str | None = None,
        status: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve all social media posts, optionally filtered by platform and/or status.

        Args:
            platform: Optional filter ('Instagram', 'Facebook', 'LinkedIn', 'X (Twitter)').
            status: Optional filter ('Draft', 'Scheduled', 'Published').
        """
        try:
            with get_db_session() as session:
                posts = post_service.list_posts(
                    session,
                    platform=platform,
                    status=status,
                    sort_by="created_at",
                    sort_order="desc",
                )
                items = [p.to_dict() for p in posts]
                return {
                    "success": True,
                    "count": len(items),
                    "filters": {"platform": platform, "status": status},
                    "posts": items,
                }
        except ValidationError as exc:
            return {"success": False, "error": str(exc)}
        except SQLAlchemyError as exc:
            return {"success": False, "error": f"Database error while listing posts: {exc}"}

    @mcp.tool()
    def get_post(post_id: int) -> dict[str, Any]:
        """Retrieve a single social media post by its numeric ID."""
        try:
            with get_db_session() as session:
                post = post_service.get_post(session, post_id)
                return {"success": True, "post": post.to_dict()}
        except (ValidationError, NotFoundError) as exc:
            return {"success": False, "error": str(exc)}
        except SQLAlchemyError as exc:
            return {"success": False, "error": f"Database error while retrieving post: {exc}"}

    @mcp.tool()
    def update_post(
        post_id: int,
        title: str | None = None,
        caption: str | None = None,
        hashtags: str | None = None,
        platform: str | None = None,
        scheduled_date: str | None = None,
        scheduled_time: str | None = None,
        status: str | None = None,
        content_type: str | None = None,
    ) -> dict[str, Any]:
        """Update an existing social media post. Only supplied (non-null) fields are updated."""
        try:
            with get_db_session() as session:
                post = post_service.update_post(
                    session,
                    post_id,
                    title=title,
                    platform=platform,
                    caption=caption,
                    hashtags=hashtags,
                    content_type=content_type,
                    scheduled_date=scheduled_date,
                    scheduled_time=scheduled_time,
                    status=status,
                    source="Claude MCP",
                )
                return {
                    "success": True,
                    "message": f"Updated post #{post.id} '{post.title}'.",
                    "post": post.to_dict(),
                }
        except (ValidationError, NotFoundError) as exc:
            return {"success": False, "error": str(exc)}
        except SQLAlchemyError as exc:
            return {"success": False, "error": f"Database error while updating post: {exc}"}

    @mcp.tool()
    def delete_post(post_id: int) -> dict[str, Any]:
        """Permanently delete a social media post by its numeric ID."""
        try:
            with get_db_session() as session:
                deleted = post_service.delete_post(session, post_id, source="Claude MCP")
                return {
                    "success": True,
                    "message": f"Deleted post #{deleted['id']} '{deleted['title']}'.",
                    "deleted_post": deleted,
                }
        except (ValidationError, NotFoundError) as exc:
            return {"success": False, "error": str(exc)}
        except SQLAlchemyError as exc:
            return {"success": False, "error": f"Database error while deleting post: {exc}"}

    @mcp.tool()
    def schedule_post(
        post_id: int,
        scheduled_date: str,
        scheduled_time: str | None = None,
        status: str = "Scheduled",
    ) -> dict[str, Any]:
        """Schedule or reschedule an existing post to a specific date and optional time.

        Args:
            post_id: ID of the existing post.
            scheduled_date: Target date in YYYY-MM-DD format (e.g. '2026-12-20').
            scheduled_time: Optional time in HH:MM or HH:MM AM/PM format (e.g. '10:00 AM').
            status: Target status (defaults to 'Scheduled').
        """
        try:
            with get_db_session() as session:
                post = post_service.schedule_post(
                    session,
                    post_id,
                    scheduled_date=scheduled_date,
                    scheduled_time=scheduled_time,
                    status=status,
                    source="Claude MCP",
                )
                return {
                    "success": True,
                    "message": (
                        f"Scheduled post #{post.id} '{post.title}' for "
                        f"{post.scheduled_date} {post.scheduled_time or ''} ({post.status})."
                    ).strip(),
                    "post": post.to_dict(),
                }
        except (ValidationError, NotFoundError) as exc:
            return {"success": False, "error": str(exc)}
        except SQLAlchemyError as exc:
            return {"success": False, "error": f"Database error while scheduling post: {exc}"}

    @mcp.tool()
    def get_content_calendar(
        start_date: str,
        end_date: str,
        platform: str | None = None,
    ) -> dict[str, Any]:
        """Retrieve all scheduled posts within a date range (YYYY-MM-DD inclusive).

        Args:
            start_date: Range start date in YYYY-MM-DD format.
            end_date: Range end date in YYYY-MM-DD format.
            platform: Optional platform filter.
        """
        try:
            with get_db_session() as session:
                posts = post_service.get_content_calendar(
                    session,
                    start_date=start_date,
                    end_date=end_date,
                    platform=platform,
                )
                items = [p.to_dict() for p in posts]
                return {
                    "success": True,
                    "start_date": start_date,
                    "end_date": end_date,
                    "count": len(items),
                    "posts": items,
                }
        except ValidationError as exc:
            return {"success": False, "error": str(exc)}
        except SQLAlchemyError as exc:
            return {"success": False, "error": f"Database error while reading calendar: {exc}"}

    @mcp.tool()
    def get_analytics() -> dict[str, Any]:
        """Retrieve real-time post statistics from SQLite (counts by status, platform, and trends)."""
        try:
            with get_db_session() as session:
                stats = post_service.get_analytics(session)
                return {"success": True, "analytics": stats}
        except SQLAlchemyError as exc:
            return {"success": False, "error": f"Database error while computing analytics: {exc}"}

    return mcp


class BearerAuthGuardMiddleware(BaseHTTPMiddleware):
    """Optional Bearer token protection for the /mcp endpoint when MCP_API_KEY is configured."""

    def __init__(self, app, api_key: str, protected_prefix: str = "/mcp"):
        super().__init__(app)
        self.api_key = api_key
        self.protected_prefix = protected_prefix

    async def dispatch(self, request: Request, call_next):
        if self.api_key and request.url.path.startswith(self.protected_prefix):
            auth_header = request.headers.get("authorization", "")
            expected = f"Bearer {self.api_key}"
            if not secrets.compare_digest(auth_header, expected):
                return JSONResponse(
                    {
                        "error": "Unauthorized",
                        "detail": "Valid Bearer token required in Authorization header.",
                    },
                    status_code=401,
                    headers={"WWW-Authenticate": "Bearer"},
                )
        return await call_next(request)


def create_mcp_http_app():
    """Return a Starlette ASGI app serving Streamable HTTP MCP at /mcp."""
    mcp = create_mcp_server(streamable_http_path="/mcp")
    app = mcp.streamable_http_app()
    if Config.MCP_API_KEY:
        app.add_middleware(BearerAuthGuardMiddleware, api_key=Config.MCP_API_KEY, protected_prefix="/mcp")
    return app


mcp_server = create_mcp_server(streamable_http_path="/mcp")
app = create_mcp_http_app()

if __name__ == "__main__":
    uvicorn.run(app, host=Config.MCP_HOST, port=Config.MCP_PORT)
