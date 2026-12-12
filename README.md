# Social Media Planner — Claude-Powered Content Platform via MCP

A production-quality SaaS content planning and scheduling web application built with **Flask**, **SQLite / SQLAlchemy**, **Chart.js**, and the official **Python MCP SDK (`FastMCP`)** using **Streamable HTTP** transport.

> **Core Architecture Rule: Zero AI Inside the Application**
> This application contains **no OpenAI, Anthropic, Gemini, or local LLM API keys**. The customer uses their own **Claude** account, and Claude performs all intelligent work (ideation, caption writing, hashtag generation, content calendars) by calling our MCP server tools. Our app persists, organizes, previews, edits, schedules, and analyzes the content in SQLite.

## Live Deployment

- **Live Web App**: https://social-media-planner-b7ke.onrender.com
- **MCP Streamable HTTP Endpoint**: `https://social-media-planner-b7ke.onrender.com/mcp`
- **Health Check**: https://social-media-planner-b7ke.onrender.com/health

> *(Note: Hosted on Render's free tier—if the service has been idle, the first request may take ~30–50 seconds to wake up.)*

---

## Problem Statement

Most AI SaaS tools embed LLM APIs directly into their backend and pay per-token usage fees for every user action, forcing subscriptions to absorb unpredictable AI margins. Meanwhile, users already pay for Claude or ChatGPT—yet chat threads alone are ephemeral and cannot act as a persistent calendar, post manager, or team workspace.

## Proposed Solution

**Social Media Planner** separates intelligence from persistence:

- **Claude (via MCP)** handles thinking, copywriting, hashtag ideation, and calendar planning using the customer's own Claude plan.
- **Social Media Planner (Web App + MCP Server)** provides a persistent SQLite-backed SaaS dashboard, live platform post preview, interactive drag-and-drop content calendar, REST API, and database-driven analytics.

---

## Key Features

- **Dynamic SaaS Dashboard**: Real-time counts (Total, Drafts, Scheduled, Published), Recent Posts, Upcoming Scheduled Posts, Social Media Performance & Cadence chart, Content Distribution chart, and Quick Actions—100% derived from SQLite.
- **Complete Post Management**: Create, view, live-preview, edit, schedule, filter (by platform/status), search, sort, and delete posts with confirmation dialogs and server-side validation.
- **Interactive Content Calendar**: Monthly calendar view with platform color indicators (Instagram, Facebook, LinkedIn, X/Twitter), month navigation, detail/edit modal, and drag-and-drop date rescheduling.
- **Manual Post Composer & Live Preview**: Compose drafts or scheduled posts manually with platform character-limit guidance and real-time social card preview.
- **Database-Driven Analytics**: Real Chart.js visualizations for platform distribution, status breakdown, monthly creation trends, and scheduled vs. published counts (zero fabricated engagement metrics).
- **8 Real MCP Tools (Streamable HTTP)**: Full CRUD, scheduling, calendar range queries, and analytics shared over the exact same SQLite database.
- **Recent Activity Feed**: Tracks actions made both via Web UI and via Claude MCP.

---

## Technology Stack

- **Frontend**: HTML5, CSS3 (Notion/Buffer/Linear-inspired light UI), Vanilla JavaScript, Chart.js 4
- **Backend**: Python 3.10+, Flask 3, SQLAlchemy 2 ORM, SQLite (with WAL mode for concurrent access)
- **MCP Integration**: Official Python MCP SDK (`mcp<2.0.0` / `FastMCP`) with Streamable HTTP transport + Starlette / Uvicorn
- **Deployment**: Render (`asgi.py` unified Starlette server or separate Flask + MCP services)

---

## System Architecture

```mermaid
flowchart LR
    User["Customer in Claude"] -->|"Natural Language Prompt"| Claude["Claude (Customer's Plan)"]
    Claude -->|"Streamable HTTP MCP (/mcp)"| MCP["FastMCP Server (mcp_server/server.py)"]
    MCP -->|"Shared Services (app/services/post_service.py)"| DB[("SQLite DB (instance/social_media.db)")]
    Browser["User Browser"] -->|"HTTPS / REST API"| Flask["Flask Web App (app/routes.py)"]
    Flask -->|"Shared Services (app/services/post_service.py)"| DB
```

---

## Project Folder Structure

```text
social_media_planner/
├── app/
│   ├── __init__.py              # Flask factory, security headers, error handlers
│   ├── database.py              # SQLAlchemy engine (WAL mode), session manager, idempotent seeding
│   ├── models.py                # Post, ActivityLog, PlannerSetting ORM models
│   ├── routes.py                # HTML page routes & /api/* REST endpoints
│   ├── services/
│   │   └── post_service.py      # Shared validation, sanitization, CRUD, calendar & analytics
│   ├── templates/
│   │   ├── base.html
│   │   ├── dashboard.html
│   │   ├── posts.html
│   │   ├── calendar.html
│   │   ├── create_post.html
│   │   ├── analytics.html
│   │   └── settings.html
│   └── static/
│       ├── css/style.css
│       └── js/
│           ├── app.js
│           ├── dashboard.js
│           ├── posts.js
│           ├── calendar.js
│           ├── create_post.js
│           ├── analytics.js
│           └── settings.js
├── mcp_server/
│   ├── __init__.py
│   └── server.py                # FastMCP server exposing 8 tools via Streamable HTTP
├── instance/
│   └── social_media.db          # Auto-created SQLite database
├── tests/
│   ├── test_posts.py            # Flask pages, REST API, validation, DB seeding tests
│   └── test_mcp_tools.py        # Streamable HTTP MCP client/server + unified ASGI tests
├── asgi.py                      # Unified ASGI app (Flask at / + FastMCP at /mcp)
├── config.py                    # Environment configuration
├── run.py                       # Standalone Flask runner
├── render.yaml                  # Render blueprint configuration
├── requirements.txt
├── .env.example
├── .gitignore
└── README.md
```

---

## Local Installation & Setup

### 1. Create and Activate a Virtual Environment

```bash
python -m venv .venv
```

On Windows (PowerShell):
```powershell
.\.venv\Scripts\Activate.ps1
```

On macOS / Linux:
```bash
source .venv/bin/activate
```

### 2. Install Dependencies

```bash
pip install -r requirements.txt
```

### 3. Configure Environment Variables

Copy `.env.example` to `.env` and customize values if desired:

```bash
cp .env.example .env
```

---

## Running the Application

### Option 1: Unified Server (Recommended — Single Command for Web App + MCP)

Runs both the Flask dashboard/API (at `/`) and the FastMCP Streamable HTTP server (at `/mcp`) on one port, sharing the exact same SQLite database:

```bash
uvicorn asgi:app --host 0.0.0.0 --port 5000
```

- **Web App**: `http://localhost:5000`
- **MCP Streamable HTTP Endpoint**: `http://localhost:5000/mcp`
- **Health Check**: `http://localhost:5000/health`

### Option 2: Separate Flask + Standalone MCP Processes

Terminal 1 (Flask Web App):
```bash
python run.py
```
Runs at `http://localhost:5000`.

Terminal 2 (Standalone MCP Server):
```bash
python -m mcp_server.server
```
Runs at `http://localhost:8000/mcp` (and `http://localhost:8000/health`), reading/writing the exact same `instance/social_media.db` with SQLite WAL mode enabled.

---

## Connecting Claude to the MCP Server

### Method A: Remote MCP Connector in Claude (Claude.ai / Web / Mobile)

1. Use the deployed Render MCP endpoint over HTTPS:
   `https://social-media-planner-b7ke.onrender.com/mcp`
2. Open **Claude → Settings → Connectors → Add custom connector**.
3. Enter:
   - **Name**: `Social Media Planner`
   - **Remote MCP server URL**: `https://social-media-planner-b7ke.onrender.com/mcp`
4. (Optional) If you set `MCP_API_KEY` in environment variables, configure the Bearer authorization header (`Authorization: Bearer <MCP_API_KEY>`).
5. Start a new chat and enable the **Social Media Planner** connector tools.

### Method B: Claude Desktop (`claude_desktop_config.json`) via `mcp-remote`

Add the following to your `claude_desktop_config.json`:

```json
{
  "mcpServers": {
    "social-media-planner": {
      "command": "npx",
      "args": [
        "mcp-remote",
        "http://localhost:5000/mcp"
      ]
    }
  }
}
```
*(Replace `http://localhost:5000/mcp` with `https://social-media-planner-b7ke.onrender.com/mcp` for the live deployment, or `http://localhost:8000/mcp` if running the standalone MCP server.)*

---

## Available MCP Tools

| Tool | Description | Parameters |
| :--- | :--- | :--- |
| `create_post` | Validate and insert a new post into SQLite | `title`, `platform`, `caption`, `hashtags`, `content_type`, `scheduled_date`, `scheduled_time`, `status` |
| `get_all_posts` | Retrieve posts with optional filters | `platform` (optional), `status` (optional) |
| `get_post` | Retrieve a specific post by ID | `post_id` |
| `update_post` | Partially update only supplied fields | `post_id`, `title`, `caption`, `hashtags`, `platform`, `scheduled_date`, `scheduled_time`, `status`, `content_type` |
| `delete_post` | Permanently delete a post by ID | `post_id` |
| `schedule_post` | Schedule/reschedule an existing post | `post_id`, `scheduled_date`, `scheduled_time`, `status` |
| `get_content_calendar` | Query scheduled posts in a date range | `start_date`, `end_date`, `platform` (optional) |
| `get_analytics` | Compute real-time post statistics | *(none)* |

---

## Example Claude Prompts

1. **Campaign Creation**:
   > *"Create five Instagram posts for a clothing brand promoting its winter collection. Include attractive captions and relevant hashtags."*
2. **Filtered Retrieval**:
   > *"Show me all my scheduled LinkedIn posts."*
3. **Rescheduling**:
   > *"Reschedule post number 3 to December 20, 2026 at 10 AM."*
4. **Calendar & Analytics**:
   > *"Show me my content calendar for December 2026 and summarize my post distribution across platforms."*

---

## Deployment on Render

### Option A: Single Render Web Service (Recommended for Free Tier & Shared SQLite)

Because Render's free tier does not support sharing a local SQLite disk across two independent services, `asgi.py` serves both Flask (`/`) and FastMCP (`/mcp`) inside one Render Web Service (`render.yaml` is pre-configured for this):

1. Push this repository to GitHub.
2. In Render Dashboard, click **New + → Blueprint** (or **New + → Web Service**).
3. Configure:
   - **Runtime**: Python 3
   - **Build Command**: `pip install -r requirements.txt`
   - **Start Command**: `uvicorn asgi:app --host 0.0.0.0 --port $PORT`
   - **Health Check Path**: `/health`
4. Environment Variables:
   - `SECRET_KEY`: Generate random value
   - `FLASK_ENV`: `production`
   - `PUBLIC_BASE_URL`: `https://<your-app>.onrender.com`
   - `PUBLIC_MCP_URL`: `https://<your-app>.onrender.com/mcp`
   - `MCP_API_KEY`: *(optional)* Bearer token if you want to restrict `/mcp` access
5. **Persistent Database Storage on Render**:
   - On paid plans, attach a Render Persistent Disk mounted at `/opt/render/project/src/instance` (or set `DATABASE_URL=sqlite:////var/data/social_media.db` with mount path `/var/data`) so `social_media.db` survives redeploys.
   - Note: On Render's ephemeral free tier disk, the SQLite database resets on service spin-down/redeploy and automatically re-seeds clean demo data on startup.

### Option B: Separate Flask & MCP Render Services (Paid Plan + Shared Disk or Managed Postgres)

If deploying Flask and MCP as two separate Render services:
- **Flask Web Service Start Command**: `gunicorn run:app --bind 0.0.0.0:$PORT --workers 2`
- **MCP Server Service Start Command**: `uvicorn mcp_server.server:app --host 0.0.0.0 --port $PORT`
- Point both services to the exact same `DATABASE_URL` (e.g., shared persistent disk SQLite path or PostgreSQL).

---

## Running Automated Tests

```bash
pytest -v
```

Tests verify Flask pages, REST API validation, CRUD/scheduling, idempotent seeding, independent Streamable HTTP MCP client-server execution across all 8 tools, Bearer token protection, and the unified ASGI server.
