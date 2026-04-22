from flask import Blueprint, jsonify
from flask_jwt_extended import jwt_required

from services.admin_clusters_service import get_admin_clusters_service

admin_clusters_bp = Blueprint("admin_clusters", __name__, url_prefix="/api/admin")


@admin_clusters_bp.route("/clusters", methods=["GET"])
@jwt_required()
def get_admin_clusters():
    service = get_admin_clusters_service()
    clusters = service.list_clusters()

    return jsonify({
        "success": True,
        "message": "Clusters chargés avec succès.",
        "data": {
            "items": clusters,
            "total": len(clusters),
            "running": len([c for c in clusters if c["status"] == "running"]),
            "stopped": len([c for c in clusters if c["status"] == "stopped"]),
            "error": len([c for c in clusters if c["status"] == "error"]),
        }
    }), 200


@admin_clusters_bp.route("/clusters/<cluster_id>", methods=["GET"])
@jwt_required()
def get_admin_cluster_details(cluster_id):
    service = get_admin_clusters_service()
    cluster = service.get_cluster_by_id(cluster_id)

    if not cluster:
        return jsonify({
            "success": False,
            "message": "Cluster introuvable."
        }), 404

    return jsonify({
        "success": True,
        "message": "Détails du cluster chargés avec succès.",
        "data": cluster
    }), 200


@admin_clusters_bp.route("/clusters/<cluster_id>", methods=["DELETE"])
@jwt_required()
def delete_admin_cluster(cluster_id):
    service = get_admin_clusters_service()

    ok = service.delete_cluster(cluster_id)
    if not ok:
        return jsonify({
            "success": False,
            "message": "Impossible de supprimer le cluster."
        }), 404

    return jsonify({
        "success": True,
        "message": "Cluster supprimé avec succès."
    }), 200