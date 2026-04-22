# routes/admin_support_routes.py

from flask import Blueprint, jsonify, request
from flask_jwt_extended import jwt_required
from services.admin_support_service import get_admin_support_service

admin_support_bp = Blueprint("admin_support", __name__, url_prefix="/api/admin")


@admin_support_bp.route("/support", methods=["GET", "OPTIONS"])
@jwt_required(optional=True)
def get_support_data():
    if request.method == "OPTIONS":
        return "", 200

    service = get_admin_support_service()
    tickets = service.list_tickets()
    notifications = service.list_notifications()

    return jsonify({
        "success": True,
        "message": "Support admin chargé avec succès.",
        "data": {
            "tickets": tickets,
            "notifications": notifications,
            "stats": {
                "totalTickets": len(tickets),
                "openTickets": len([t for t in tickets if t["status"] == "open"]),
                "inProgressTickets": len([t for t in tickets if t["status"] == "in_progress"]),
                "resolvedTickets": len([t for t in tickets if t["status"] == "resolved"]),
                "totalNotifications": len(notifications),
            }
        }
    }), 200


@admin_support_bp.route("/support/tickets/<ticket_id>", methods=["GET", "OPTIONS"])
@jwt_required(optional=True)
def get_support_ticket(ticket_id):
    if request.method == "OPTIONS":
        return "", 200

    service = get_admin_support_service()
    ticket = service.get_ticket(ticket_id)

    if not ticket:
        return jsonify({
            "success": False,
            "message": "Ticket introuvable."
        }), 404

    return jsonify({
        "success": True,
        "message": "Ticket chargé avec succès.",
        "data": ticket
    }), 200


@admin_support_bp.route("/support/tickets/<ticket_id>", methods=["PUT", "OPTIONS"])
@jwt_required(optional=True)
def update_support_ticket(ticket_id):
    if request.method == "OPTIONS":
        return "", 200

    service = get_admin_support_service()
    payload = request.get_json(silent=True) or {}

    status = (payload.get("status") or "").strip()
    admin_reply = (payload.get("adminReply") or "").strip()

    if status not in {"open", "in_progress", "resolved"}:
        return jsonify({
            "success": False,
            "message": "Statut invalide."
        }), 400

    ok = service.update_ticket(ticket_id, status, admin_reply)

    if not ok:
        return jsonify({
            "success": False,
            "message": "Impossible de mettre à jour le ticket."
        }), 404

    return jsonify({
        "success": True,
        "message": "Ticket mis à jour avec succès."
    }), 200


@admin_support_bp.route("/support/notifications", methods=["POST", "OPTIONS"])
@jwt_required(optional=True)
def create_support_notification():
    if request.method == "OPTIONS":
        return "", 200

    service = get_admin_support_service()
    payload = request.get_json(silent=True) or {}

    user_id = (payload.get("userId") or "").strip()
    title = (payload.get("title") or "").strip()
    message = (payload.get("message") or "").strip()
    notif_type = (payload.get("type") or "info").strip()

    if not user_id or not title or not message:
        return jsonify({
            "success": False,
            "message": "userId, title et message sont obligatoires."
        }), 400

    if notif_type not in {"info", "warning", "alert"}:
        notif_type = "info"

    ok = service.create_notification(user_id, title, message, notif_type)

    if not ok:
        return jsonify({
            "success": False,
            "message": "Impossible d’envoyer la notification."
        }), 400

    return jsonify({
        "success": True,
        "message": "Notification envoyée avec succès."
    }), 201