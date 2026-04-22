from flask import Blueprint, request, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity
from services.support_service import create_support_ticket

support_bp = Blueprint("support", __name__, url_prefix="/api/support")


@support_bp.route("/tickets", methods=["POST"])
@jwt_required()
def create_ticket():
    db = current_app.config["DB"]
    current_user_id = get_jwt_identity()
    data = request.get_json() or {}

    subject = data.get("subject", "").strip()
    message = data.get("message", "").strip()

    if not subject:
        return jsonify({"message": "Le sujet est obligatoire"}), 400

    if not message:
        return jsonify({"message": "Le message est obligatoire"}), 400

    ticket = create_support_ticket(db, current_user_id, subject, message)
    return jsonify({
        "message": "Réclamation envoyée avec succès",
        "ticket": ticket
    }), 201