from flask import Flask, jsonify, request
from sqlalchemy.exc import SQLAlchemyError
from werkzeug.middleware.proxy_fix import ProxyFix

from app.database import ScopedSession, get_db_session, init_db
from app.services.post_service import NotFoundError, ValidationError, get_settings
from config import Config


def create_app(test_config: dict | None = None) -> Flask:
    app = Flask(
        __name__,
        template_folder="templates",
        static_folder="static",
    )
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1, x_host=1)
    app.config.from_object(Config)
    if test_config:
        app.config.update(test_config)

    if test_config and test_config.get("DATABASE_URL"):
        from app.database import configure_database

        configure_database(test_config["DATABASE_URL"])

    init_db(seed=not app.config.get("SKIP_SEED", False))

    from app.routes import api_bp, pages_bp

    app.register_blueprint(pages_bp)
    app.register_blueprint(api_bp, url_prefix="/api")

    @app.context_processor
    def inject_globals():
        try:
            with get_db_session() as session:
                settings = get_settings(session)
        except SQLAlchemyError:
            settings = {}

        return {
            "app_name": app.config.get("APP_NAME", "Social Media Planner"),
            "workspace_name": settings.get("workspace_name", app.config.get("WORKSPACE_NAME", "Volopay Studio")),
            "user_name": settings.get("user_name", app.config.get("USER_NAME", "Alex Morgan")),
            "user_email": settings.get("user_email", app.config.get("USER_EMAIL", "alex@volopaystudio.com")),
            "public_mcp_url": app.config.get("PUBLIC_MCP_URL", "http://localhost:8000/mcp"),
            "mcp_auth_enabled": bool(app.config.get("MCP_API_KEY")),
        }

    @app.after_request
    def add_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        return response

    @app.teardown_appcontext
    def remove_session(_exception=None):
        ScopedSession.remove()

    @app.errorhandler(ValidationError)
    def handle_validation_error(err):
        return jsonify({"success": False, "error": str(err)}), 400

    @app.errorhandler(NotFoundError)
    def handle_not_found_error(err):
        return jsonify({"success": False, "error": str(err)}), 404

    @app.errorhandler(404)
    def handle_404(err):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "API endpoint not found."}), 404
        return err

    @app.errorhandler(500)
    def handle_500(err):
        if request.path.startswith("/api/"):
            return jsonify({"success": False, "error": "Internal server error."}), 500
        return err

    return app
