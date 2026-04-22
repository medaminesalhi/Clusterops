from flask import Blueprint, jsonify, request, current_app
from flask_jwt_extended import get_jwt

from services.admin_service import AdminService
from services.mail_service import MailService
from services.admin_support_service import get_admin_support_service
from utils.auth_guards import admin_required

admin_bp = Blueprint("admin_bp", __name__)


def get_admin_service():
    mongo_uri = current_app.config.get("MONGO_URI", "mongodb://localhost:27017/")
    db_name = current_app.config.get("DB_NAME", "clusterops_db")
    return AdminService(mongo_uri=mongo_uri, db_name=db_name)


def get_mail_service():
    return MailService(
        mail_server=current_app.config.get("MAIL_SERVER"),
        mail_port=current_app.config.get("MAIL_PORT"),
        mail_username=current_app.config.get("MAIL_USERNAME"),
        mail_password=current_app.config.get("MAIL_PASSWORD"),
        mail_use_tls=current_app.config.get("MAIL_USE_TLS"),
        mail_use_ssl=current_app.config.get("MAIL_USE_SSL"),
        default_sender=current_app.config.get("MAIL_DEFAULT_SENDER")
    )


@admin_bp.route("/users", methods=["GET"])
@admin_required
def get_users():
    admin_service = get_admin_service()
    users = admin_service.list_users()
    return jsonify(users), 200


@admin_bp.route("/users/pending", methods=["GET"])
@admin_required
def get_pending_users():
    admin_service = get_admin_service()
    users = admin_service.list_pending_users()
    return jsonify(users), 200


@admin_bp.route("/users/<user_id>/approve", methods=["POST"])
@admin_required
def approve_user(user_id):
    admin_service = get_admin_service()
    mail_service = get_mail_service()

    claims = get_jwt()
    admin_identifier = claims.get("email") or claims.get("username") or "admin"

    user = admin_service.get_user_by_id(user_id)
    if not user:
        return jsonify({"message": "Utilisateur introuvable"}), 404

    success = admin_service.approve_user(user_id, admin_identifier)
    if not success:
        return jsonify({"message": "Impossible d'approuver ce compte"}), 400

    try:
        updated_user = admin_service.get_user_by_id(user_id)

        if updated_user and updated_user.get("email"):
            mail_service.send_account_approved_email(
                to_email=updated_user["email"],
                first_name=updated_user.get("firstName", "Utilisateur")
            )

        return jsonify({"message": "Compte approuvé et email envoyé avec succès"}), 200

    except Exception as e:
        return jsonify({
            "message": "Compte approuvé, mais erreur lors de l'envoi du mail",
            "error": str(e)
        }), 200


@admin_bp.route("/users/<user_id>/reject", methods=["POST"])
@admin_required
def reject_user(user_id):
    admin_service = get_admin_service()
    claims = get_jwt()
    admin_identifier = claims.get("email") or claims.get("username") or "admin"

    success = admin_service.reject_user(user_id, admin_identifier)

    if not success:
        return jsonify({"message": "Impossible de refuser ce compte"}), 400

    return jsonify({"message": "Compte refusé avec succès"}), 200


@admin_bp.route("/users/<user_id>/suspend", methods=["POST"])
@admin_required
def suspend_user(user_id):
    admin_service = get_admin_service()

    success = admin_service.suspend_user(user_id)

    if not success:
        return jsonify({"message": "Impossible de suspendre ce compte"}), 400

    return jsonify({"message": "Compte suspendu avec succès"}), 200


@admin_bp.route("/users/<user_id>", methods=["PUT"])
@admin_required
def update_user(user_id):
    admin_service = get_admin_service()
    data = request.get_json() or {}

    success = admin_service.update_user(user_id, data)

    if not success:
        return jsonify({"message": "Aucune modification effectuée"}), 400

    return jsonify({"message": "Compte mis à jour avec succès"}), 200


@admin_bp.route("/users/<user_id>/reset-password", methods=["POST"])
@admin_required
def reset_password(user_id):
    admin_service = get_admin_service()
    data = request.get_json() or {}
    new_password = data.get("newPassword", "").strip()

    if not new_password or len(new_password) < 8:
        return jsonify({"message": "Le nouveau mot de passe doit contenir au moins 8 caractères"}), 400

    success = admin_service.reset_password(user_id, new_password)

    if not success:
        return jsonify({"message": "Impossible de réinitialiser le mot de passe"}), 400

    return jsonify({"message": "Mot de passe réinitialisé avec succès"}), 200


@admin_bp.route("/support", methods=["GET"])
@admin_required
def get_support_data():
    support_service = get_admin_support_service()

    tickets = support_service.list_tickets()
    notifications = support_service.list_notifications()

    open_tickets = [item for item in tickets if (item.get("status") or "").lower() == "open"]
    in_progress_tickets = [item for item in tickets if (item.get("status") or "").lower() == "in_progress"]
    resolved_tickets = [item for item in tickets if (item.get("status") or "").lower() == "resolved"]

    return jsonify({
        "success": True,
        "message": "Support admin chargé avec succès.",
        "data": {
            "tickets": tickets,
            "notifications": notifications,
            "stats": {
                "totalTickets": len(tickets),
                "openTickets": len(open_tickets),
                "inProgressTickets": len(in_progress_tickets),
                "resolvedTickets": len(resolved_tickets),
                "totalNotifications": len(notifications)
            }
        }
    }), 200


@admin_bp.route("/support/tickets/<ticket_id>", methods=["GET"])
@admin_required
def get_support_ticket(ticket_id):
    support_service = get_admin_support_service()
    ticket = support_service.get_ticket(ticket_id)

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


@admin_bp.route("/support/tickets/<ticket_id>", methods=["PUT"])
@admin_required
def update_support_ticket(ticket_id):
    support_service = get_admin_support_service()
    data = request.get_json() or {}

    status = (data.get("status") or "").strip()
    admin_reply = (data.get("adminReply") or "").strip()

    if not status:
        return jsonify({
            "success": False,
            "message": "Le statut est obligatoire."
        }), 400

    success = support_service.update_ticket(ticket_id, status, admin_reply)

    if not success:
        return jsonify({
            "success": False,
            "message": "Impossible de mettre à jour le ticket."
        }), 400

    return jsonify({
        "success": True,
        "message": "Ticket mis à jour avec succès."
    }), 200


@admin_bp.route("/support/notifications", methods=["POST"])
@admin_required
def create_support_notification():
    support_service = get_admin_support_service()
    data = request.get_json() or {}

    user_id = (data.get("userId") or "").strip()
    title = (data.get("title") or "").strip()
    message = (data.get("message") or "").strip()
    notif_type = (data.get("type") or "info").strip().lower()

    if not user_id or not title or not message:
        return jsonify({
            "success": False,
            "message": "Utilisateur, titre et message sont obligatoires."
        }), 400

    success = support_service.create_notification(
        user_id=user_id,
        title=title,
        message=message,
        notif_type=notif_type
    )

    if not success:
        return jsonify({
            "success": False,
            "message": "Impossible d'envoyer la notification."
        }), 400

    return jsonify({
        "success": True,
        "message": "Notification envoyée avec succès."
    }), 201


@admin_bp.route("/support/users-select", methods=["GET"])
@admin_required
def get_support_users_select():
    support_service = get_admin_support_service()
    users = support_service.list_users_for_select()

    return jsonify({
        "success": True,
        "message": "Liste des utilisateurs récupérée avec succès.",
        "data": users
    }), 200