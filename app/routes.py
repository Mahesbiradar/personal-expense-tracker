from flask import Blueprint, jsonify

main_bp  = Blueprint("main", __name__)

@main_bp.route("/health", methods=["GET"])
def health_check():
    """Verify that the Flask application is running."""
    return jsonify({
        "status": "ok",
        "message": "Application is running"
    }), 200

