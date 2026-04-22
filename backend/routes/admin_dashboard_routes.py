from flask import Blueprint, jsonify, current_app
from utils.auth_guards import admin_required
from services.admin_dashboard_service import AdminDashboardService

admin_dashboard_bp = Blueprint(
    "admin_dashboard_bp",
    __name__,
    url_prefix="/api/admin/dashboard"
)


def get_admin_dashboard_service():
    mongo_uri = current_app.config.get("MONGO_URI", "mongodb://localhost:27017/")
    db_name = current_app.config.get("DB_NAME", "clusterops_db")
    return AdminDashboardService(mongo_uri=mongo_uri, db_name=db_name)


@admin_dashboard_bp.route("", methods=["GET"])
@admin_required
def get_admin_dashboard():
    try:
        service = get_admin_dashboard_service()
        data = service.get_dashboard_data()

        return jsonify({
            "success": True,
            "message": "Dashboard admin chargé avec succès.",
            "data": data
        }), 200

    except Exception as exc:
        return jsonify({
            "success": False,
            "message": f"Erreur chargement dashboard admin: {str(exc)}"
        }), 500