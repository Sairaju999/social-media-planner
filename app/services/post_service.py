from __future__ import annotations

import re
from collections import defaultdict
from datetime import date, datetime, time, timezone
from typing import Any

from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from app.models import ActivityLog, PlannerSetting, Post

VALID_PLATFORMS = ("Instagram", "Facebook", "LinkedIn", "X (Twitter)")
VALID_CONTENT_TYPES = ("Image", "Video", "Carousel", "Text")
VALID_STATUSES = ("Draft", "Scheduled", "Published")

_PLATFORM_ALIASES = {
    "instagram": "Instagram",
    "ig": "Instagram",
    "insta": "Instagram",
    "facebook": "Facebook",
    "fb": "Facebook",
    "linkedin": "LinkedIn",
    "li": "LinkedIn",
    "x": "X (Twitter)",
    "twitter": "X (Twitter)",
    "x (twitter)": "X (Twitter)",
    "x/twitter": "X (Twitter)",
}

_CONTENT_TYPE_ALIASES = {
    "image": "Image",
    "photo": "Image",
    "graphic": "Image",
    "video": "Video",
    "reel": "Video",
    "carousel": "Carousel",
    "text": "Text",
    "thread": "Text",
    "article": "Text",
}

_STATUS_ALIASES = {
    "draft": "Draft",
    "scheduled": "Scheduled",
    "published": "Published",
}


class ValidationError(ValueError):
    """Raised when user or MCP tool input fails validation."""


class NotFoundError(LookupError):
    """Raised when a requested resource does not exist."""


def _clean_text(value: Any, max_len: int, field_name: str, required: bool = False) -> str:
    if value is None:
        cleaned = ""
    else:
        cleaned = str(value).strip()
        # Strip ASCII control characters except newlines and tabs
        cleaned = re.sub(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]", "", cleaned)

    if required and not cleaned:
        raise ValidationError(f"{field_name} is required and cannot be empty.")
    if len(cleaned) > max_len:
        raise ValidationError(f"{field_name} must be at most {max_len} characters.")
    return cleaned


def normalize_hashtags(raw: Any) -> str:
    cleaned = _clean_text(raw, max_len=1000, field_name="hashtags", required=False)
    if not cleaned:
        return ""
    tokens = re.split(r"[\s,]+", cleaned)
    normalized: list[str] = []
    seen: set[str] = set()
    for token in tokens:
        tag = token.strip()
        if not tag:
            continue
        if not tag.startswith("#"):
            tag = f"#{tag}"
        # Keep only valid hashtag characters after '#'
        body = re.sub(r"[^\w]", "", tag[1:])
        if not body:
            continue
        formatted = f"#{body}"
        lower = formatted.lower()
        if lower not in seen:
            seen.add(lower)
            normalized.append(formatted)
    return " ".join(normalized)


def normalize_platform(value: Any) -> str:
    if value is None or not str(value).strip():
        raise ValidationError(
            f"platform is required. Supported platforms: {', '.join(VALID_PLATFORMS)}."
        )
    key = str(value).strip().lower()
    if key in _PLATFORM_ALIASES:
        return _PLATFORM_ALIASES[key]
    raise ValidationError(
        f"Invalid platform '{value}'. Supported platforms: {', '.join(VALID_PLATFORMS)}."
    )


def normalize_content_type(value: Any) -> str:
    if value is None or not str(value).strip():
        return "Image"
    key = str(value).strip().lower()
    if key in _CONTENT_TYPE_ALIASES:
        return _CONTENT_TYPE_ALIASES[key]
    raise ValidationError(
        f"Invalid content_type '{value}'. Supported content types: {', '.join(VALID_CONTENT_TYPES)}."
    )


def normalize_status(value: Any) -> str:
    if value is None or not str(value).strip():
        return "Draft"
    key = str(value).strip().lower()
    if key in _STATUS_ALIASES:
        return _STATUS_ALIASES[key]
    raise ValidationError(
        f"Invalid status '{value}'. Supported statuses: {', '.join(VALID_STATUSES)}."
    )


def parse_date(value: Any, field_name: str = "scheduled_date") -> date | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, date) and not isinstance(value, datetime):
        return value
    if isinstance(value, datetime):
        return value.date()

    raw = str(value).strip()
    for fmt in ("%Y-%m-%d", "%Y/%m/%d", "%m/%d/%Y", "%d-%m-%Y"):
        try:
            return datetime.strptime(raw, fmt).date()
        except ValueError:
            continue
    try:
        return datetime.fromisoformat(raw).date()
    except ValueError as exc:
        raise ValidationError(
            f"Invalid {field_name} '{value}'. Expected YYYY-MM-DD format (e.g., 2026-12-20)."
        ) from exc


def parse_time(value: Any, field_name: str = "scheduled_time") -> time | None:
    if value is None or (isinstance(value, str) and not value.strip()):
        return None
    if isinstance(value, time):
        return value.replace(second=0, microsecond=0)
    if isinstance(value, datetime):
        return value.time().replace(second=0, microsecond=0)

    raw = str(value).strip().upper()
    for fmt in ("%H:%M", "%H:%M:%S", "%I:%M %p", "%I:%M%p", "%I %p", "%I%p"):
        try:
            return datetime.strptime(raw, fmt).time().replace(second=0, microsecond=0)
        except ValueError:
            continue
    raise ValidationError(
        f"Invalid {field_name} '{value}'. Expected HH:MM (24-hour, e.g., 14:30) or HH:MM AM/PM."
    )


def _record_activity(
    session: Session,
    *,
    source: str,
    action: str,
    summary: str,
    post_id: int | None = None,
) -> None:
    session.add(
        ActivityLog(
            post_id=post_id,
            source=source,
            action=action,
            summary=summary[:255],
        )
    )


def create_post(
    session: Session,
    *,
    title: Any,
    platform: Any,
    caption: Any,
    hashtags: Any = "",
    content_type: Any = "Image",
    scheduled_date: Any = None,
    scheduled_time: Any = None,
    status: Any = "Draft",
    source: str = "Web UI",
) -> Post:
    clean_title = _clean_text(title, max_len=200, field_name="title", required=True)
    clean_platform = normalize_platform(platform)
    clean_caption = _clean_text(caption, max_len=5000, field_name="caption", required=True)
    clean_hashtags = normalize_hashtags(hashtags)
    clean_content_type = normalize_content_type(content_type)
    parsed_date = parse_date(scheduled_date)
    parsed_time = parse_time(scheduled_time)
    clean_status = normalize_status(status)

    if clean_status == "Scheduled" and parsed_date is None:
        raise ValidationError("scheduled_date is required when status is 'Scheduled'.")

    if parsed_time is not None and parsed_date is None:
        raise ValidationError("scheduled_date is required when scheduled_time is provided.")

    post = Post(
        title=clean_title,
        platform=clean_platform,
        caption=clean_caption,
        hashtags=clean_hashtags,
        content_type=clean_content_type,
        scheduled_date=parsed_date,
        scheduled_time=parsed_time,
        status=clean_status,
    )
    session.add(post)
    session.flush()

    _record_activity(
        session,
        post_id=post.id,
        source=source,
        action="Created",
        summary=f"Created {clean_status.lower()} {clean_platform} post '{clean_title}'",
    )
    return post


def get_post(session: Session, post_id: int) -> Post:
    try:
        pid = int(post_id)
    except (TypeError, ValueError) as exc:
        raise ValidationError("post_id must be a valid integer.") from exc

    post = session.get(Post, pid)
    if post is None:
        raise NotFoundError(f"Post with ID {pid} was not found.")
    return post


def list_posts(
    session: Session,
    *,
    platform: str | None = None,
    status: str | None = None,
    content_type: str | None = None,
    search: str | None = None,
    sort_by: str = "created_at",
    sort_order: str = "desc",
) -> list[Post]:
    query = session.query(Post)

    if platform and str(platform).strip() and str(platform).strip().lower() != "all":
        query = query.filter(Post.platform == normalize_platform(platform))

    if status and str(status).strip() and str(status).strip().lower() != "all":
        query = query.filter(Post.status == normalize_status(status))

    if content_type and str(content_type).strip() and str(content_type).strip().lower() != "all":
        query = query.filter(Post.content_type == normalize_content_type(content_type))

    if search and str(search).strip():
        term = f"%{str(search).strip()}%"
        query = query.filter(
            or_(
                Post.title.ilike(term),
                Post.caption.ilike(term),
                Post.hashtags.ilike(term),
                Post.platform.ilike(term),
            )
        )

    sort_column_map = {
        "created_at": Post.created_at,
        "updated_at": Post.updated_at,
        "scheduled_date": Post.scheduled_date,
        "title": Post.title,
        "id": Post.id,
    }
    col = sort_column_map.get(sort_by, Post.created_at)
    if str(sort_order).lower() == "asc":
        query = query.order_by(col.asc(), Post.id.asc())
    else:
        query = query.order_by(col.desc(), Post.id.desc())

    return query.all()


def update_post(
    session: Session,
    post_id: int,
    *,
    title: Any = None,
    platform: Any = None,
    caption: Any = None,
    hashtags: Any = None,
    content_type: Any = None,
    scheduled_date: Any = None,
    scheduled_time: Any = None,
    status: Any = None,
    clear_schedule: bool = False,
    source: str = "Web UI",
) -> Post:
    post = get_post(session, post_id)
    updated_fields: list[str] = []

    if title is not None:
        post.title = _clean_text(title, max_len=200, field_name="title", required=True)
        updated_fields.append("title")

    if platform is not None:
        post.platform = normalize_platform(platform)
        updated_fields.append("platform")

    if caption is not None:
        post.caption = _clean_text(caption, max_len=5000, field_name="caption", required=True)
        updated_fields.append("caption")

    if hashtags is not None:
        post.hashtags = normalize_hashtags(hashtags)
        updated_fields.append("hashtags")

    if content_type is not None:
        post.content_type = normalize_content_type(content_type)
        updated_fields.append("content_type")

    if clear_schedule:
        post.scheduled_date = None
        post.scheduled_time = None
        updated_fields.extend(["scheduled_date", "scheduled_time"])
    else:
        if scheduled_date is not None:
            post.scheduled_date = parse_date(scheduled_date)
            updated_fields.append("scheduled_date")
        if scheduled_time is not None:
            post.scheduled_time = parse_time(scheduled_time)
            updated_fields.append("scheduled_time")

    if status is not None:
        post.status = normalize_status(status)
        updated_fields.append("status")

    if post.status == "Scheduled" and post.scheduled_date is None:
        raise ValidationError("scheduled_date is required when status is 'Scheduled'.")

    if post.scheduled_time is not None and post.scheduled_date is None:
        raise ValidationError("scheduled_date is required when scheduled_time is provided.")

    if not updated_fields:
        raise ValidationError("At least one field must be provided to update the post.")

    post.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    session.flush()

    _record_activity(
        session,
        post_id=post.id,
        source=source,
        action="Updated",
        summary=f"Updated post #{post.id} '{post.title}' ({', '.join(dict.fromkeys(updated_fields))})",
    )
    return post


def schedule_post(
    session: Session,
    post_id: int,
    *,
    scheduled_date: Any,
    scheduled_time: Any = None,
    status: Any = "Scheduled",
    source: str = "Web UI",
) -> Post:
    post = get_post(session, post_id)
    parsed_date = parse_date(scheduled_date)
    if parsed_date is None:
        raise ValidationError("scheduled_date is required to schedule a post.")

    parsed_time = parse_time(scheduled_time) if scheduled_time is not None else post.scheduled_time
    clean_status = normalize_status(status) if status is not None else "Scheduled"

    post.scheduled_date = parsed_date
    post.scheduled_time = parsed_time
    post.status = clean_status
    post.updated_at = datetime.now(timezone.utc).replace(tzinfo=None)
    session.flush()

    time_str = parsed_time.strftime("%H:%M") if parsed_time else "unscheduled time"
    _record_activity(
        session,
        post_id=post.id,
        source=source,
        action="Scheduled",
        summary=f"Scheduled post #{post.id} '{post.title}' for {parsed_date.isoformat()} at {time_str}",
    )
    return post


def delete_post(session: Session, post_id: int, *, source: str = "Web UI") -> dict:
    post = get_post(session, post_id)
    snapshot = post.to_dict()
    session.delete(post)
    session.flush()

    _record_activity(
        session,
        post_id=None,
        source=source,
        action="Deleted",
        summary=f"Deleted {snapshot['platform']} post #{snapshot['id']} '{snapshot['title']}'",
    )
    return snapshot


def get_content_calendar(
    session: Session,
    *,
    start_date: Any,
    end_date: Any,
    platform: str | None = None,
    status: str | None = None,
) -> list[Post]:
    start = parse_date(start_date, field_name="start_date")
    end = parse_date(end_date, field_name="end_date")
    if start is None or end is None:
        raise ValidationError("Both start_date and end_date are required (YYYY-MM-DD).")
    if end < start:
        raise ValidationError("end_date must be on or after start_date.")

    query = session.query(Post).filter(
        Post.scheduled_date.is_not(None),
        Post.scheduled_date >= start,
        Post.scheduled_date <= end,
    )

    if platform and str(platform).strip() and str(platform).strip().lower() != "all":
        query = query.filter(Post.platform == normalize_platform(platform))
    if status and str(status).strip() and str(status).strip().lower() != "all":
        query = query.filter(Post.status == normalize_status(status))

    return query.order_by(Post.scheduled_date.asc(), Post.scheduled_time.asc(), Post.id.asc()).all()


def get_analytics(session: Session) -> dict:
    posts = session.query(Post).order_by(Post.created_at.asc()).all()

    total_posts = len(posts)
    status_counts = {s: 0 for s in VALID_STATUSES}
    platform_counts = {p: 0 for p in VALID_PLATFORMS}
    content_type_counts = {c: 0 for c in VALID_CONTENT_TYPES}

    monthly_created: dict[str, int] = defaultdict(int)
    monthly_scheduled: dict[str, int] = defaultdict(int)
    monthly_published: dict[str, int] = defaultdict(int)
    platform_status_matrix: dict[str, dict[str, int]] = {
        p: {s: 0 for s in VALID_STATUSES} for p in VALID_PLATFORMS
    }

    for post in posts:
        if post.status in status_counts:
            status_counts[post.status] += 1
        if post.platform in platform_counts:
            platform_counts[post.platform] += 1
        if post.content_type in content_type_counts:
            content_type_counts[post.content_type] += 1
        if post.platform in platform_status_matrix and post.status in platform_status_matrix[post.platform]:
            platform_status_matrix[post.platform][post.status] += 1

        if post.created_at:
            created_month = post.created_at.strftime("%Y-%m")
            monthly_created[created_month] += 1

        target_date = post.scheduled_date or (post.created_at.date() if post.created_at else None)
        if target_date:
            target_month = target_date.strftime("%Y-%m")
            if post.status == "Scheduled":
                monthly_scheduled[target_month] += 1
            elif post.status == "Published":
                monthly_published[target_month] += 1

    # Build chronological month buckets from actual records (always include current month)
    current_month = date.today().strftime("%Y-%m")
    all_months = sorted(
        set(monthly_created.keys())
        | set(monthly_scheduled.keys())
        | set(monthly_published.keys())
        | {current_month}
    )

    monthly_trends = [
        {
            "month": month,
            "created": monthly_created[month],
            "scheduled": monthly_scheduled[month],
            "published": monthly_published[month],
        }
        for month in all_months
    ]

    return {
        "total_posts": total_posts,
        "draft_posts": status_counts["Draft"],
        "scheduled_posts": status_counts["Scheduled"],
        "published_posts": status_counts["Published"],
        "by_status": status_counts,
        "by_platform": platform_counts,
        "by_content_type": content_type_counts,
        "platform_status_matrix": platform_status_matrix,
        "monthly_trends": monthly_trends,
    }


def get_recent_activity(session: Session, limit: int = 12) -> list[dict]:
    logs = (
        session.query(ActivityLog)
        .order_by(ActivityLog.created_at.desc(), ActivityLog.id.desc())
        .limit(limit)
        .all()
    )
    return [log.to_dict() for log in logs]


def get_settings(session: Session) -> dict[str, str]:
    rows = session.query(PlannerSetting).all()
    return {row.key: row.value for row in rows}


def update_settings(session: Session, payload: dict[str, Any]) -> dict[str, str]:
    allowed_keys = {
        "workspace_name": 120,
        "user_name": 120,
        "user_email": 160,
        "default_platform": 50,
        "timezone": 60,
        "weekly_post_goal": 10,
    }
    for key, max_len in allowed_keys.items():
        if key not in payload:
            continue
        val = payload[key]
        if key == "default_platform":
            cleaned = normalize_platform(val)
        elif key == "weekly_post_goal":
            try:
                num = int(val)
                if num < 1 or num > 500:
                    raise ValidationError("weekly_post_goal must be between 1 and 500.")
                cleaned = str(num)
            except (TypeError, ValueError) as exc:
                raise ValidationError("weekly_post_goal must be a valid integer.") from exc
        else:
            cleaned = _clean_text(val, max_len=max_len, field_name=key, required=True)

        existing = session.get(PlannerSetting, key)
        if existing:
            existing.value = cleaned
        else:
            session.add(PlannerSetting(key=key, value=cleaned))

    session.flush()
    return get_settings(session)
