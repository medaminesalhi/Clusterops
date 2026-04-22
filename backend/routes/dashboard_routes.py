from flask import Blueprint, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from services.dashboard_service import get_user_dashboard_summary

dashboard_bp = Blueprint("dashboard", __name__, url_prefix="/api/dashboard")


@dashboard_bp.route("/summary", methods=["GET"])
@jwt_required()
def get_dashboard_summary():
    db = current_app.config["DB"]
    current_user_id = get_jwt_identity()

    data = get_user_dashboard_summary(db, current_user_id)
    if not data:
        return jsonify({"message": "Utilisateur introuvable"}), 404

    return jsonify(data), 200