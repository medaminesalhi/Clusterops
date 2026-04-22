from flask import Blueprint, jsonify, current_app, request
from flask_jwt_extended import jwt_required, get_jwt_identity

from services.advanced_monitoring_service import advanced_monitoring_service

advanced_monitoring_bp = Blueprint(
    "advanced_monitoring",
    __name__,
    url_prefix="/api/advanced-monitoring"
)


@advanced_monitoring_bp.route("/page-data", methods=["GET"])
@jwt_required()
def get_advanced_monitoring_page_data_latest():
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        data = advanced_monitoring_service.get_page_data(db, user_id)
        return jsonify(data), 200
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"message": f"Erreur page-data advanced monitoring : {str(exc)}"}), 500


@advanced_monitoring_bp.route("/<cluster_id>/page-data", methods=["GET"])
@jwt_required()
def get_advanced_monitoring_page_data(cluster_id: str):
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        data = advanced_monitoring_service.get_page_data(db, user_id, cluster_id)
        return jsonify(data), 200
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"message": f"Erreur page-data advanced monitoring : {str(exc)}"}), 500


@advanced_monitoring_bp.route("/deploy", methods=["POST"])
@jwt_required()
def deploy_advanced_monitoring_latest():
    db = current_app.config["DB"]
    user_id = get_jwt_identity()
    payload = request.get_json(silent=True) or {}

    try:
        result = advanced_monitoring_service.deploy_monitoring(db, user_id, payload=payload)
        return jsonify({
            "success": True,
            "message": "Déploiement monitoring lancé.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur déploiement monitoring : {str(exc)}"}), 500


@advanced_monitoring_bp.route("/<cluster_id>/deploy", methods=["POST"])
@jwt_required()
def deploy_advanced_monitoring(cluster_id: str):
    db = current_app.config["DB"]
    user_id = get_jwt_identity()
    payload = request.get_json(silent=True) or {}

    try:
        result = advanced_monitoring_service.deploy_monitoring(db, user_id, cluster_id, payload)
        return jsonify({
            "success": True,
            "message": "Déploiement monitoring lancé.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur déploiement monitoring : {str(exc)}"}), 500


@advanced_monitoring_bp.route("/start-vm", methods=["POST"])
@jwt_required()
def start_monitoring_vm_latest():
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = advanced_monitoring_service.start_monitoring_vm(db, user_id)
        return jsonify({
            "success": True,
            "message": "VM monitoring démarrée.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur start VM monitoring : {str(exc)}"}), 500


@advanced_monitoring_bp.route("/<cluster_id>/start-vm", methods=["POST"])
@jwt_required()
def start_monitoring_vm(cluster_id: str):
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = advanced_monitoring_service.start_monitoring_vm(db, user_id, cluster_id)
        return jsonify({
            "success": True,
            "message": "VM monitoring démarrée.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur start VM monitoring : {str(exc)}"}), 500


@advanced_monitoring_bp.route("/stop-vm", methods=["POST"])
@jwt_required()
def stop_monitoring_vm_latest():
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = advanced_monitoring_service.stop_monitoring_vm(db, user_id)
        return jsonify({
            "success": True,
            "message": "VM monitoring arrêtée.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur stop VM monitoring : {str(exc)}"}), 500


@advanced_monitoring_bp.route("/<cluster_id>/stop-vm", methods=["POST"])
@jwt_required()
def stop_monitoring_vm(cluster_id: str):
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = advanced_monitoring_service.stop_monitoring_vm(db, user_id, cluster_id)
        return jsonify({
            "success": True,
            "message": "VM monitoring arrêtée.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur stop VM monitoring : {str(exc)}"}), 500


@advanced_monitoring_bp.route("/redeploy", methods=["POST"])
@jwt_required()
def redeploy_advanced_monitoring_latest():
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = advanced_monitoring_service.redeploy_monitoring(db, user_id)
        return jsonify({
            "success": True,
            "message": "Redéploiement monitoring lancé.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur redéploiement monitoring : {str(exc)}"}), 500


@advanced_monitoring_bp.route("/<cluster_id>/redeploy", methods=["POST"])
@jwt_required()
def redeploy_advanced_monitoring(cluster_id: str):
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = advanced_monitoring_service.redeploy_monitoring(db, user_id, cluster_id)
        return jsonify({
            "success": True,
            "message": "Redéploiement monitoring lancé.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 400
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur redéploiement monitoring : {str(exc)}"}), 500