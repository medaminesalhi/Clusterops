from flask import Blueprint, jsonify, request
from flask_jwt_extended import create_access_token
from services.auth_service import AuthService
from flask import current_app

auth_bp = Blueprint("auth", __name__)


def get_auth_service():
    mongo_uri = current_app.config["MONGO_URI"]
    db_name = current_app.config["DB_NAME"]
    return AuthService(mongo_uri, db_name)


@auth_bp.route("/register", methods=["POST"])
def register():
    service = get_auth_service()
    data = request.get_json() or {}

    ok, payload, status = service.register_user(data)
    return jsonify(payload), status


@auth_bp.route("/login", methods=["POST"])
def login():
    service = get_auth_service()
    data = request.get_json() or {}

    ok, payload, status = service.login_user(data)

    if not ok:
        return jsonify(payload), status

    user = payload["user"]

    access_token = create_access_token(
        identity=user["id"],
        additional_claims={
            "role": user.get("role"),
            "email": user.get("email"),
            "username": user.get("username")
        }
    )

    return jsonify({
        "message": payload["message"],
        "user": user,
        "accessToken": access_token
    }), 200


@auth_bp.route("/support-request", methods=["POST"])
def create_support_request():
    service = get_auth_service()
    data = request.get_json() or {}

    ok, payload, status = service.create_login_support_ticket(data)
    return jsonify(payload), status