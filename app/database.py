import os
from contextlib import contextmanager
from typing import Iterator

from sqlalchemy import create_engine, event
from sqlalchemy.orm import DeclarativeBase, Session, scoped_session, sessionmaker

from config import Config


class Base(DeclarativeBase):
    pass


def _build_engine(database_url: str | None = None):
    url = database_url or Config.DATABASE_URL
    connect_args = {}
    if url.startswith("sqlite"):
        connect_args = {"check_same_thread": False, "timeout": 30}
        # Ensure parent directory exists for file-backed SQLite DBs
        if url.startswith("sqlite:///") and not url.endswith(":memory:"):
            db_file = url.replace("sqlite:///", "", 1)
            parent = os.path.dirname(os.path.abspath(db_file))
            os.makedirs(parent, exist_ok=True)

    eng = create_engine(
        url,
        connect_args=connect_args,
        pool_pre_ping=True,
        future=True,
    )

    if url.startswith("sqlite"):
        @event.listens_for(eng, "connect")
        def _set_sqlite_pragma(dbapi_connection, _connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL;")
            cursor.execute("PRAGMA foreign_keys=ON;")
            cursor.execute("PRAGMA busy_timeout=5000;")
            cursor.close()

    return eng


engine = _build_engine()
SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
ScopedSession = scoped_session(SessionLocal)


@contextmanager
def get_db_session() -> Iterator[Session]:
    """Provide a transactional SQLAlchemy session for services and MCP tools."""
    session = SessionLocal()
    try:
        yield session
        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def configure_database(database_url: str):
    """Reconfigure engine and session factory (used primarily in automated tests)."""
    global engine, SessionLocal, ScopedSession
    ScopedSession.remove()
    engine.dispose()
    engine = _build_engine(database_url)
    SessionLocal = sessionmaker(bind=engine, autoflush=False, autocommit=False, expire_on_commit=False)
    ScopedSession = scoped_session(SessionLocal)
    return engine


def init_db(seed: bool = True) -> None:
    """Create database tables if missing and optionally insert idempotent demo seed data."""
    from app import models  # noqa: F401

    Base.metadata.create_all(bind=engine)
    if seed:
        seed_demo_data()


def seed_demo_data() -> None:
    """Populate initial demo posts and default settings once without creating duplicates."""
    from datetime import date, time, timedelta
    from app.models import ActivityLog, PlannerSetting, Post

    with get_db_session() as session:
        default_settings = {
            "workspace_name": Config.WORKSPACE_NAME,
            "user_name": Config.USER_NAME,
            "user_email": Config.USER_EMAIL,
            "default_platform": "Instagram",
            "timezone": "UTC",
            "weekly_post_goal": "10",
        }
        for key, value in default_settings.items():
            if not session.query(PlannerSetting).filter_by(key=key).first():
                session.add(PlannerSetting(key=key, value=value))

        # Only seed posts if table is completely empty
        if session.query(Post).count() > 0:
            return

        today = date.today()
        demo_posts = [
            {
                "title": "Q4 Product Launch Teaser",
                "platform": "Instagram",
                "caption": "Something big is dropping next week. Built for teams who ship fast and stay organized. Save this post to catch the reveal.",
                "hashtags": "#ProductLaunch #SaaS #Workflow #Productivity #TechStartup",
                "content_type": "Carousel",
                "scheduled_date": today + timedelta(days=2),
                "scheduled_time": time(10, 0),
                "status": "Scheduled",
            },
            {
                "title": "Why Claude + MCP Changes Content Ops",
                "platform": "LinkedIn",
                "caption": "Instead of paying for yet another embedded AI wrapper, connect your own Claude workspace directly to your content calendar via MCP. Draft in Claude, review and schedule in one clean workspace.",
                "hashtags": "#MCP #ModelContextProtocol #ContentOps #B2BSaaS #Marketing",
                "content_type": "Text",
                "scheduled_date": today - timedelta(days=3),
                "scheduled_time": time(9, 30),
                "status": "Published",
            },
            {
                "title": "5-Step Social Calendar Checklist",
                "platform": "X (Twitter)",
                "caption": "Your weekly content sprint shouldn't live in 6 different spreadsheets.\n\n1. Batch ideas in Claude\n2. Push drafts via MCP\n3. Edit & polish\n4. Lock dates on the calendar\n5. Track output trends",
                "hashtags": "#ContentMarketing #SocialMediaTips #CreatorWorkflow",
                "content_type": "Text",
                "scheduled_date": today + timedelta(days=4),
                "scheduled_time": time(14, 15),
                "status": "Scheduled",
            },
            {
                "title": "Behind the Scenes: Design System Refresh",
                "platform": "Facebook",
                "caption": "A closer look at how our team redesigned the content calendar to make multi-platform scheduling effortless across desktop and mobile.",
                "hashtags": "#UIDesign #DesignSystems #SaaSDesign #BehindTheScenes",
                "content_type": "Image",
                "scheduled_date": today - timedelta(days=7),
                "scheduled_time": time(11, 0),
                "status": "Published",
            },
            {
                "title": "Customer Story: 3x Faster Campaign Planning",
                "platform": "LinkedIn",
                "caption": "How a lean 4-person marketing team cut weekly campaign prep from 6 hours to 90 minutes using structured drafts and a shared calendar.",
                "hashtags": "#CaseStudy #MarketingTeam #Growth #ContentStrategy",
                "content_type": "Video",
                "scheduled_date": today + timedelta(days=6),
                "scheduled_time": time(16, 0),
                "status": "Scheduled",
            },
            {
                "title": "Weekend Studio Moodboard",
                "platform": "Instagram",
                "caption": "Clean grids, bold typography, and intentional storytelling. Dropping our winter visual direction template soon.",
                "hashtags": "#CreativeStudio #BrandIdentity #VisualDesign #Minimalism",
                "content_type": "Image",
                "scheduled_date": None,
                "scheduled_time": None,
                "status": "Draft",
            },
            {
                "title": "2026 Social Benchmarks Thread",
                "platform": "X (Twitter)",
                "caption": "We analyzed consistency across 4 channels this quarter. Posting cadence beats perfection every single time. Draft notes inside.",
                "hashtags": "#SocialMediaStrategy #Analytics #ContentCreation",
                "content_type": "Carousel",
                "scheduled_date": None,
                "scheduled_time": None,
                "status": "Draft",
            },
            {
                "title": "Community Q&A Livestream Announcement",
                "platform": "Facebook",
                "caption": "Join us this Thursday for a live walkthrough of our content planning workflow and Q&A with the product team!",
                "hashtags": "#LiveEvent #Community #ProductDemo",
                "content_type": "Video",
                "scheduled_date": today + timedelta(days=1),
                "scheduled_time": time(17, 30),
                "status": "Scheduled",
            },
        ]

        for item in demo_posts:
            post = Post(**item)
            session.add(post)

        session.flush()
        session.add(
            ActivityLog(
                source="System",
                action="Seeded",
                summary=f"Initialized workspace with {len(demo_posts)} sample posts",
            )
        )
