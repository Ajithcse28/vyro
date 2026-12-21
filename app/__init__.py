"""VYRO Flask Application Factory."""

import os

from dotenv import load_dotenv
from flask import Flask, render_template

from app.cli import register_cli_commands
from app.config import CONFIG_MAP
from app.extensions import csrf, db, login_manager, migrate
from app.models import Category, User


def create_app(config_name: str | None = None) -> Flask:
    """Create and configure the VYRO Flask application."""
    load_dotenv()

    env_name = config_name or os.environ.get("FLASK_ENV", "development")
    config_cls = CONFIG_MAP.get(env_name, CONFIG_MAP["development"])

    app = Flask(__name__, instance_relative_config=True)
    app.config.from_object(config_cls)

    os.makedirs(app.config["UPLOAD_FOLDER"], exist_ok=True)

    # Initialize extensions
    db.init_app(app)
    login_manager.init_app(app)
    csrf.init_app(app)
    migrate.init_app(app, db)

    @login_manager.user_loader
    def load_user(user_id: str) -> User | None:
        try:
            return db.session.get(User, int(user_id))
        except (TypeError, ValueError):
            return None

    # Register blueprints
    from app.blueprints.admin import admin_bp
    from app.blueprints.main import main_bp
    from app.blueprints.products import products_bp

    app.register_blueprint(main_bp)
    app.register_blueprint(products_bp)
    app.register_blueprint(admin_bp)

    # Global template context
    @app.context_processor
    def inject_site_globals():
        try:
            nav_categories = Category.query.order_by(
                Category.sort_order.asc(), Category.name.asc()
            ).all()
        except Exception:
            nav_categories = []

        return {
            "site_name": app.config["SITE_NAME"],
            "site_tagline": app.config["SITE_TAGLINE"],
            "creator_name": app.config["CREATOR_NAME"],
            "creator_email": app.config["CREATOR_EMAIL"],
            "creator_youtube_url": app.config["CREATOR_YOUTUBE_URL"],
            "creator_instagram_url": app.config["CREATOR_INSTAGRAM_URL"],
            "amazon_affiliate_tag": app.config["AMAZON_AFFILIATE_TAG"],
            "nav_categories": nav_categories,
        }

    # Security response headers
    @app.after_request
    def apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "SAMEORIGIN")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        return response

    # Custom error handlers
    @app.errorhandler(403)
    def forbidden(_error):
        return render_template("errors/403.html"), 403

    @app.errorhandler(404)
    def page_not_found(_error):
        return render_template("errors/404.html"), 404

    @app.errorhandler(500)
    def internal_error(_error):
        db.session.rollback()
        return render_template("errors/500.html"), 500

    register_cli_commands(app)

    return app
