from __future__ import annotations

import calendar
from datetime import date, timedelta

from flask import Blueprint, current_app, jsonify, render_template, request
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.database import get_db_session
from app.services import post_service
from app.services.post_service import NotFoundError, ValidationError

pages_bp = Blueprint("pages", __name__)
api_bp = Blueprint("api", __name__)


# ---------------------------------------------------------------------------
# HTML Page Routes
# ---------------------------------------------------------------------------


@pages_bp.get("/")
def dashboard_page():
    with get_db_session() as session:
        analytics = post_service.get_analytics(session)
        recent_posts = post_service.list_posts(session, sort_by="created_at", sort_order="desc")[:5]
        today = date.today()
        upcoming_posts = post_service.get_content_calendar(
            session,
            start_date=today,
            end_date=today + timedelta(days=30),
        )
        upcoming_scheduled = [p for p in upcoming_posts if p.status == "Scheduled"][:6]
        activities = post_service.get_recent_activity(session, limit=6)

    return render_template(
        "dashboard.html",
        active_page="dashboard",
        analytics=analytics,
        recent_posts=[p.to_dict() for p in recent_posts],
        upcoming_posts=[p.to_dict() for p in upcoming_scheduled],
        activities=activities,
    )


@pages_bp.get("/posts")
def posts_page():
    return render_template(
        "posts.html",
        active_page="posts",
        platforms=post_service.VALID_PLATFORMS,
        content_types=post_service.VALID_CONTENT_TYPES,
        statuses=post_service.VALID_STATUSES,
    )


@pages_bp.get("/calendar")
def calendar_page():
    return render_template(
        "calendar.html",
        active_page="calendar",
        platforms=post_service.VALID_PLATFORMS,
        content_types=post_service.VALID_CONTENT_TYPES,
        statuses=post_service.VALID_STATUSES,
    )


@pages_bp.get("/create")
@pages_bp.get("/posts/<int:post_id>/edit")
def create_post_page(post_id: int | None = None):
    edit_id = post_id or request.args.get("edit", type=int)
    editing_post = None
    with get_db_session() as session:
        settings = post_service.get_settings(session)
        if edit_id:
            try:
                editing_post = post_service.get_post(session, edit_id).to_dict()
            except NotFoundError:
                editing_post = None

    return render_template(
        "create_post.html",
        active_page="create",
        platforms=post_service.VALID_PLATFORMS,
        content_types=post_service.VALID_CONTENT_TYPES,
        statuses=post_service.VALID_STATUSES,
        editing_post=editing_post,
        default_platform=settings.get("default_platform", "Instagram"),
    )


@pages_bp.get("/analytics")
def analytics_page():
    with get_db_session() as session:
        analytics = post_service.get_analytics(session)
        settings = post_service.get_settings(session)

    return render_template(
        "analytics.html",
        active_page="analytics",
        analytics=analytics,
        weekly_post_goal=int(settings.get("weekly_post_goal", "10")),
    )


@pages_bp.get("/settings")
def settings_page():
    with get_db_session() as session:
        settings = post_service.get_settings(session)

    base_url = request.host_url.rstrip("/")
    # Suggest either the configured PUBLIC_MCP_URL or <host>/mcp if unified
    configured_mcp = current_app.config.get("PUBLIC_MCP_URL", "")
    suggested_mcp_url = configured_mcp or f"{base_url}/mcp"

    return render_template(
        "settings.html",
        active_page="settings",
        settings=settings,
        platforms=post_service.VALID_PLATFORMS,
        suggested_mcp_url=suggested_mcp_url,
        unified_mcp_url=f"{base_url}/mcp",
    )


@pages_bp.get("/health")
def health_check():
    try:
        with get_db_session() as session:
            session.execute(text("SELECT 1"))
            total_posts = session.execute(text("SELECT COUNT(*) FROM posts")).scalar_one()
        return jsonify(
            {
                "status": "ok",
                "service": "social-media-planner-web",
                "database": "connected",
                "total_posts": total_posts,
            }
        )
    except SQLAlchemyError as exc:
        return jsonify({"status": "error", "error": str(exc)}), 500


# ---------------------------------------------------------------------------
# REST API Routes
# ---------------------------------------------------------------------------


@api_bp.get("/posts")
def api_list_posts():
    platform = request.args.get("platform")
    status = request.args.get("status")
    content_type = request.args.get("content_type")
    search = request.args.get("search")
    sort_by = request.args.get("sort_by", "created_at")
    sort_order = request.args.get("sort_order", "desc")

    with get_db_session() as session:
        posts = post_service.list_posts(
            session,
            platform=platform,
            status=status,
            content_type=content_type,
            search=search,
            sort_by=sort_by,
            sort_order=sort_order,
        )
        data = [p.to_dict() for p in posts]

    return jsonify({"success": True, "count": len(data), "posts": data})


@api_bp.post("/posts")
def api_create_post():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")

    with get_db_session() as session:
        post = post_service.create_post(
            session,
            title=payload.get("title"),
            platform=payload.get("platform"),
            caption=payload.get("caption"),
            hashtags=payload.get("hashtags", ""),
            content_type=payload.get("content_type", "Image"),
            scheduled_date=payload.get("scheduled_date"),
            scheduled_time=payload.get("scheduled_time"),
            status=payload.get("status", "Draft"),
            source="Web UI",
        )
        data = post.to_dict()

    return jsonify({"success": True, "message": "Post created successfully.", "post": data}), 201


@api_bp.get("/posts/<int:post_id>")
def api_get_post(post_id: int):
    with get_db_session() as session:
        post = post_service.get_post(session, post_id)
        data = post.to_dict()
    return jsonify({"success": True, "post": data})


@api_bp.put("/posts/<int:post_id>")
@api_bp.patch("/posts/<int:post_id>")
def api_update_post(post_id: int):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")

    with get_db_session() as session:
        post = post_service.update_post(
            session,
            post_id,
            title=payload.get("title") if "title" in payload else None,
            platform=payload.get("platform") if "platform" in payload else None,
            caption=payload.get("caption") if "caption" in payload else None,
            hashtags=payload.get("hashtags") if "hashtags" in payload else None,
            content_type=payload.get("content_type") if "content_type" in payload else None,
            scheduled_date=payload.get("scheduled_date") if "scheduled_date" in payload else None,
            scheduled_time=payload.get("scheduled_time") if "scheduled_time" in payload else None,
            status=payload.get("status") if "status" in payload else None,
            clear_schedule=bool(payload.get("clear_schedule", False)),
            source="Web UI",
        )
        data = post.to_dict()

    return jsonify({"success": True, "message": "Post updated successfully.", "post": data})


@api_bp.delete("/posts/<int:post_id>")
def api_delete_post(post_id: int):
    with get_db_session() as session:
        deleted = post_service.delete_post(session, post_id, source="Web UI")
    return jsonify({"success": True, "message": "Post deleted successfully.", "deleted_post": deleted})


@api_bp.post("/posts/<int:post_id>/schedule")
def api_schedule_post(post_id: int):
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")

    with get_db_session() as session:
        post = post_service.schedule_post(
            session,
            post_id,
            scheduled_date=payload.get("scheduled_date"),
            scheduled_time=payload.get("scheduled_time"),
            status=payload.get("status", "Scheduled"),
            source="Web UI",
        )
        data = post.to_dict()

    return jsonify({"success": True, "message": "Post scheduled successfully.", "post": data})


@api_bp.get("/calendar")
def api_get_calendar():
    start_date = request.args.get("start_date")
    end_date = request.args.get("end_date")
    platform = request.args.get("platform")
    status = request.args.get("status")

    if not start_date or not end_date:
        today = date.today()
        year = request.args.get("year", type=int) or today.year
        month = request.args.get("month", type=int) or today.month
        if month < 1 or month > 12:
            raise ValidationError("month must be between 1 and 12.")
        last_day = calendar.monthrange(year, month)[1]
        start_date = date(year, month, 1).isoformat()
        end_date = date(year, month, last_day).isoformat()

    with get_db_session() as session:
        posts = post_service.get_content_calendar(
            session,
            start_date=start_date,
            end_date=end_date,
            platform=platform,
            status=status,
        )
        data = [p.to_dict() for p in posts]

    return jsonify(
        {
            "success": True,
            "start_date": start_date,
            "end_date": end_date,
            "count": len(data),
            "posts": data,
        }
    )


@api_bp.get("/analytics")
def api_get_analytics():
    with get_db_session() as session:
        analytics = post_service.get_analytics(session)
        recent = [p.to_dict() for p in post_service.list_posts(session)[:5]]
        today = date.today()
        upcoming = [
            p.to_dict()
            for p in post_service.get_content_calendar(
                session,
                start_date=today,
                end_date=today + timedelta(days=30),
                status="Scheduled",
            )[:6]
        ]

    return jsonify(
        {
            "success": True,
            "analytics": analytics,
            "recent_posts": recent,
            "upcoming_posts": upcoming,
        }
    )


@api_bp.get("/activity")
def api_get_activity():
    limit = request.args.get("limit", default=12, type=int)
    limit = max(1, min(limit, 50))
    with get_db_session() as session:
        logs = post_service.get_recent_activity(session, limit=limit)
    return jsonify({"success": True, "activities": logs})


@api_bp.get("/settings")
def api_get_settings():
    with get_db_session() as session:
        settings = post_service.get_settings(session)
    return jsonify({"success": True, "settings": settings})


@api_bp.put("/settings")
def api_update_settings():
    payload = request.get_json(silent=True)
    if not isinstance(payload, dict):
        raise ValidationError("Request body must be a valid JSON object.")

    with get_db_session() as session:
        settings = post_service.update_settings(session, payload)
    return jsonify({"success": True, "message": "Settings updated successfully.", "settings": settings})
