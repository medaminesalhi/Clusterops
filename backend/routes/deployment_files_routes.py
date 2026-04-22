from pathlib import Path

from flask import Blueprint, jsonify, send_file
from flask_jwt_extended import jwt_required

deployment_files_bp = Blueprint(
    "deployment_files",
    __name__,
    url_prefix="/api/deployment-files"
)

LOGS_ROOT = Path("logs")
DEPLOYMENTS_DIR = LOGS_ROOT / "deployments"
TRACE_DIR = LOGS_ROOT / "trace"


@deployment_files_bp.route("/<deployment_id>", methods=["GET"])
@jwt_required()
def get_deployment_files(deployment_id: str):
    deployment_log = DEPLOYMENTS_DIR / f"{deployment_id}.log"
    trace_log = TRACE_DIR / f"{deployment_id}_commands.log"

    return jsonify({
        "success": True,
        "data": {
            "deploymentId": deployment_id,
            "files": {
                "deploymentLog": {
                    "exists": deployment_log.exists(),
                    "downloadUrl": f"/api/deployment-files/{deployment_id}/deployment-log"
                },
                "traceLog": {
                    "exists": trace_log.exists(),
                    "downloadUrl": f"/api/deployment-files/{deployment_id}/trace-log"
                }
            }
        }
    }), 200


@deployment_files_bp.route("/<deployment_id>/deployment-log", methods=["GET"])
@jwt_required()
def download_deployment_log(deployment_id: str):
    path = DEPLOYMENTS_DIR / f"{deployment_id}.log"

    if not path.exists():
        return jsonify({
            "success": False,
            "message": "Fichier de déploiement introuvable."
        }), 404

    return send_file(
        path,
        as_attachment=True,
        download_name=f"{deployment_id}.log",
        mimetype="text/plain"
    )


@deployment_files_bp.route("/<deployment_id>/trace-log", methods=["GET"])
@jwt_required()
def download_trace_log(deployment_id: str):
    path = TRACE_DIR / f"{deployment_id}_commands.log"

    if not path.exists():
        return jsonify({
            "success": False,
            "message": "Fichier de trace introuvable."
        }), 404

    return send_file(
        path,
        as_attachment=True,
        download_name=f"{deployment_id}_commands.log",
        mimetype="text/plain"
    )