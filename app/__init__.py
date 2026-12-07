
from flask import Flask


def create_app() -> Flask:
    """Create and configure the Flask application instance."""

    app = Flask(__name__)

    # Load application configuration
    app.config.from_object("app.config")

    # Initialize database tables
    # Importing the model registers Expense with SQLAlchemy metadata.
    from app.models import create_table

    create_table()

    # Register application routes
    from app.routes import main_bp

    app.register_blueprint(main_bp)

    return app
