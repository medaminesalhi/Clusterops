from flask import Blueprint, jsonify, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

from services.healthcare_service import healthcare_service
from services.cluster_control_service import cluster_control_service

healthcare_bp = Blueprint("healthcare", __name__, url_prefix="/api/healthcare")


@healthcare_bp.route("/page-data", methods=["GET"])
@jwt_required()
def get_healthcare_page_data():
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        data = healthcare_service.build_page_data(db, user_id)
        return jsonify(data), 200
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"message": f"Erreur healthcare : {str(exc)}"}), 500


@healthcare_bp.route("/<cluster_id>/page-data", methods=["GET"])
@jwt_required()
def get_healthcare_page_data_by_cluster(cluster_id: str):
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        data = healthcare_service.build_page_data(db, user_id, cluster_id)
        return jsonify(data), 200
    except ValueError as exc:
        return jsonify({"message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"message": f"Erreur healthcare : {str(exc)}"}), 500


@healthcare_bp.route("/cluster/start", methods=["POST"])
@jwt_required()
def start_cluster():
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = cluster_control_service.start_cluster(db, user_id)
        return jsonify({
            "success": True,
            "message": "Démarrage du cluster lancé avec succès.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur start cluster : {str(exc)}"}), 500


@healthcare_bp.route("/<cluster_id>/cluster/start", methods=["POST"])
@jwt_required()
def start_cluster_by_id(cluster_id: str):
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = cluster_control_service.start_cluster(db, user_id, cluster_id)
        return jsonify({
            "success": True,
            "message": "Démarrage du cluster lancé avec succès.",
            "data": result
        }), 200
    except TypeError:
        return jsonify({
            "success": False,
            "message": "cluster_control_service.start_cluster doit accepter cluster_id."
        }), 500
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur start cluster : {str(exc)}"}), 500


@healthcare_bp.route("/cluster/stop", methods=["POST"])
@jwt_required()
def stop_cluster():
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = cluster_control_service.stop_cluster(db, user_id)
        return jsonify({
            "success": True,
            "message": "Arrêt du cluster lancé avec succès.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur stop cluster : {str(exc)}"}), 500


@healthcare_bp.route("/<cluster_id>/cluster/stop", methods=["POST"])
@jwt_required()
def stop_cluster_by_id(cluster_id: str):
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = cluster_control_service.stop_cluster(db, user_id, cluster_id)
        return jsonify({
            "success": True,
            "message": "Arrêt du cluster lancé avec succès.",
            "data": result
        }), 200
    except TypeError:
        return jsonify({
            "success": False,
            "message": "cluster_control_service.stop_cluster doit accepter cluster_id."
        }), 500
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur stop cluster : {str(exc)}"}), 500


@healthcare_bp.route("/cluster/restart", methods=["POST"])
@jwt_required()
def restart_cluster():
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = cluster_control_service.restart_cluster(db, user_id)
        return jsonify({
            "success": True,
            "message": "Redémarrage du cluster lancé avec succès.",
            "data": result
        }), 200
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur restart cluster : {str(exc)}"}), 500


@healthcare_bp.route("/<cluster_id>/cluster/restart", methods=["POST"])
@jwt_required()
def restart_cluster_by_id(cluster_id: str):
    db = current_app.config["DB"]
    user_id = get_jwt_identity()

    try:
        result = cluster_control_service.restart_cluster(db, user_id, cluster_id)
        return jsonify({
            "success": True,
            "message": "Redémarrage du cluster lancé avec succès.",
            "data": result
        }), 200
    except TypeError:
        return jsonify({
            "success": False,
            "message": "cluster_control_service.restart_cluster doit accepter cluster_id."
        }), 500
    except ValueError as exc:
        return jsonify({"success": False, "message": str(exc)}), 404
    except Exception as exc:
        return jsonify({"success": False, "message": f"Erreur restart cluster : {str(exc)}"}), 500