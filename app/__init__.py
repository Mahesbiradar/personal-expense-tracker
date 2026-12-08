
from flask import Flask


def create_app() -> Flask:
    """Create and configure the Flask application."""

    app = Flask(__name__)

    app.config.from_object("app.config")

    from app.routes import main_bp
    app.register_blueprint(main_bp)

    return app
