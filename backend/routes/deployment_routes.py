"""
Ce fichier expose les routes HTTP liées au déploiement du cluster. Il permet
de démarrer un nouveau déploiement, de consulter son état courant et de lire
les logs générés pendant l’exécution afin d’alimenter l’interface frontend.

Il constitue la couche de communication entre le frontend Angular et les
services backend de déploiement. Les routes définies ici s’appuient sur
deployment_service pour lancer le workflow et sur deployment_state_service
pour retourner les informations de suivi en temps réel.
"""

from datetime import datetime

from flask import Blueprint, jsonify, request, current_app
from flask_jwt_extended import jwt_required, get_jwt_identity

from services.deployment_service import deployment_service
from services.deployment_state_service import deployment_state_service

deployment_bp = Blueprint("deployment", __name__, url_prefix="/api/deployment")


def _build_cluster_doc(user_id: str, deployment_id: str, payload: dict) -> dict:
    infrastructure = payload.get("infrastructure") or {}
    services = payload.get("services") or {}
    ssh = payload.get("ssh") or {}

    status = deployment_state_service.get_status(deployment_id) or {}
    logs = deployment_state_service.get_logs(deployment_id) or []

    return {
        "userId": user_id,
        "name": infrastructure.get("clusterName") or "Cluster sans nom",
        "deploymentId": deployment_id,
        "status": status.get("status", "pending"),
        "ssh": {
            "ip": ssh.get("ip"),
            "user": ssh.get("user"),
            "password": ssh.get("password")
        },
        "infrastructure": infrastructure,
        "services": services,
        "runtime": {
            "currentStep": status.get("currentStep"),
            "progress": status.get("progress", 0),
            "error": status.get("error"),
            "startedAt": status.get("startedAt"),
            "finishedAt": status.get("finishedAt"),
            "steps": status.get("steps", []),
            "components": status.get("components", [])
        },
        "logs": logs,
        "createdAt": datetime.utcnow().isoformat() + "Z",
        "updatedAt": datetime.utcnow().isoformat() + "Z"
    }


def _sync_cluster_in_db(deployment_id: str) -> None:
    db = current_app.config.get("DB")
    if db is None:
        return

    status = deployment_state_service.get_status(deployment_id)
    logs = deployment_state_service.get_logs(deployment_id)

    if status is None:
        return

    db.clusters.update_one(
        {"deploymentId": deployment_id},
        {
            "$set": {
                "status": status.get("status"),
                "runtime": {
                    "currentStep": status.get("currentStep"),
                    "progress": status.get("progress", 0),
                    "error": status.get("error"),
                    "startedAt": status.get("startedAt"),
                    "finishedAt": status.get("finishedAt"),
                    "steps": status.get("steps", []),
                    "components": status.get("components", [])
                },
                "logs": logs or [],
                "updatedAt": datetime.utcnow().isoformat() + "Z"
            }
        }
    )


@deployment_bp.route("/start", methods=["POST"])
@jwt_required()
def start_deployment():
    try:
        db = current_app.config["DB"]
        user_id = get_jwt_identity()
        payload = request.get_json(silent=True) or {}

        deployment_id = deployment_service.start_deployment(payload)

        cluster_doc = _build_cluster_doc(user_id, deployment_id, payload)
        db.clusters.insert_one(cluster_doc)

        return jsonify({
            "success": True,
            "message": "Déploiement démarré avec succès.",
            "deploymentId": deployment_id
        }), 202

    except ValueError as exc:
        return jsonify({
            "success": False,
            "message": str(exc)
        }), 400

    except Exception as exc:
        return jsonify({
            "success": False,
            "message": f"Erreur lors du démarrage du déploiement : {str(exc)}"
        }), 500


@deployment_bp.route("/<deployment_id>/status", methods=["GET"])
@jwt_required()
def get_deployment_status(deployment_id: str):
    try:
        status = deployment_state_service.get_status(deployment_id)

        if status is None:
            return jsonify({
                "success": False,
                "message": "Déploiement introuvable."
            }), 404

        _sync_cluster_in_db(deployment_id)

        return jsonify({
            "success": True,
            "data": status
        }), 200

    except Exception as exc:
        return jsonify({
            "success": False,
            "message": f"Erreur lors de la récupération du statut : {str(exc)}"
        }), 500


@deployment_bp.route("/<deployment_id>/logs", methods=["GET"])
@jwt_required()
def get_deployment_logs(deployment_id: str):
    try:
        logs = deployment_state_service.get_logs(deployment_id)

        if logs is None:
            return jsonify({
                "success": False,
                "message": "Déploiement introuvable."
            }), 404

        _sync_cluster_in_db(deployment_id)

        return jsonify({
            "success": True,
            "data": logs
        }), 200

    except Exception as exc:
        return jsonify({
            "success": False,
            "message": f"Erreur lors de la récupération des logs : {str(exc)}"
        }), 500