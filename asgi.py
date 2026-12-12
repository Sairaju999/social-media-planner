"""
Unified ASGI entrypoint for single-service deployments (e.g., Render Web Service).

Serves:
- /mcp   -> FastMCP Streamable HTTP endpoint (exact route, no 307 redirect)
- /*     -> Flask SaaS web application and REST API via a2wsgi
"""

from contextlib import asynccontextmanager

from a2wsgi import WSGIMiddleware
from starlette.applications import Starlette
from starlette.routing import Mount

from app import create_app
from config import Config
from mcp_server.server import BearerAuthGuardMiddleware, create_mcp_server


def create_unified_app(test_config: dict | None = None) -> Starlette:
    flask_app = create_app(test_config=test_config)
    seed = not flask_app.config.get("SKIP_SEED", False)
    mcp = create_mcp_server(streamable_http_path="/mcp", seed=seed)
    mcp_starlette = mcp.streamable_http_app()

    # Keep Flask's /health route at root and mount MCP protocol routes directly (no Mount 307 redirect)
    mcp_routes = [r for r in mcp_starlette.routes if getattr(r, "path", None) != "/health"]

    @asynccontextmanager
    async def lifespan(_app: Starlette):
        async with mcp.session_manager.run():
            yield

    combined = Starlette(
        routes=[
            *mcp_routes,
            Mount("/", app=WSGIMiddleware(flask_app)),
        ],
        lifespan=lifespan,
    )

    if Config.MCP_API_KEY:
        combined.add_middleware(
            BearerAuthGuardMiddleware,
            api_key=Config.MCP_API_KEY,
            protected_prefix="/mcp",
        )

    return combined


app = create_unified_app()
