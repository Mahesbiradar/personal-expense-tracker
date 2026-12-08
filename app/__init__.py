from flask import Flask
from app.routes import main_bp

def create_app() -> Flask:

    """Create and configure the Flask application instance."""

    app = Flask(__name__)

    app.config.from_object("app.config")

    app.register_blueprint(main_bp)

    return app

