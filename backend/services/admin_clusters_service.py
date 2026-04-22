# services/admin_clusters_service.py

from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from bson import ObjectId
from flask import current_app


class AdminClustersService:
    def __init__(self, db):
        self.db = db

    @property
    def clusters(self):
        return self.db["clusters"]

    @property
    def users(self):
        return self.db["users"]

    def _to_str(self, value: Any) -> str:
        return "" if value is None else str(value)

    def _serialize_date(self, value: Any) -> str:
        if not value:
            return ""
        if isinstance(value, datetime):
            return value.isoformat()
        return str(value)

    def _build_owner_label(self, user_doc: Optional[Dict[str, Any]]) -> str:
        if not user_doc:
            return "Utilisateur inconnu"

        first_name = (user_doc.get("firstName") or "").strip()
        last_name = (user_doc.get("lastName") or "").strip()
        full_name = f"{first_name} {last_name}".strip()

        if full_name:
            return full_name

        return user_doc.get("username") or user_doc.get("email") or "Utilisateur inconnu"

    def _normalize_cluster_status(self, cluster: Dict[str, Any]) -> str:
        status = (cluster.get("status") or "").strip().lower()
        if status:
            return status

        monitoring = cluster.get("monitoringAdvanced") or {}
        monitoring_status = (monitoring.get("status") or "").strip().lower()

        if monitoring_status in {"running", "active"}:
            return "running"

        return "unknown"

    def _serialize_cluster_list_item(self, cluster: Dict[str, Any]) -> Dict[str, Any]:
        user_id = cluster.get("userId")
        user_doc = None

        if user_id:
            try:
                user_doc = self.users.find_one({"_id": ObjectId(str(user_id))})
            except Exception:
                user_doc = None

        infrastructure = cluster.get("infrastructure") or {}
        services = cluster.get("services") or {}
        monitoring = cluster.get("monitoringAdvanced") or {}

        vms = infrastructure.get("vms") or []
        assignments = services.get("assignments") or []

        monitoring_enabled = bool(
            monitoring.get("enabled")
            or monitoring.get("monitoringVm")
        )

        return {
            "id": self._to_str(cluster.get("_id")),
            "name": cluster.get("name") or infrastructure.get("clusterName") or "Cluster sans nom",
            "ownerId": self._to_str(user_id),
            "ownerLabel": self._build_owner_label(user_doc),
            "status": self._normalize_cluster_status(cluster),
            "vmCount": len(vms),
            "serviceAssignmentsCount": len(assignments),
            "networkMode": infrastructure.get("networkMode") or "-",
            "privateNetworkPrefix": infrastructure.get("privateNetworkPrefix") or "-",
            "monitoringEnabled": monitoring_enabled,
            "createdAt": self._serialize_date(cluster.get("createdAt")),
            "updatedAt": self._serialize_date(cluster.get("updatedAt")),
        }

    def list_clusters(self) -> List[Dict[str, Any]]:
        items = list(self.clusters.find().sort("createdAt", -1))
        return [self._serialize_cluster_list_item(item) for item in items]

    def get_cluster_by_id(self, cluster_id: str) -> Optional[Dict[str, Any]]:
        try:
            item = self.clusters.find_one({"_id": ObjectId(cluster_id)})
        except Exception:
            return None

        if not item:
            return None

        user_doc = None
        user_id = item.get("userId")

        if user_id:
            try:
                user_doc = self.users.find_one({"_id": ObjectId(str(user_id))})
            except Exception:
                user_doc = None

        infrastructure = item.get("infrastructure") or {}
        services = item.get("services") or {}
        monitoring = item.get("monitoringAdvanced") or {}
        ssh = item.get("ssh") or {}

        return {
            "id": self._to_str(item.get("_id")),
            "name": item.get("name") or infrastructure.get("clusterName") or "Cluster sans nom",
            "ownerId": self._to_str(user_id),
            "ownerLabel": self._build_owner_label(user_doc),
            "status": self._normalize_cluster_status(item),
            "createdAt": self._serialize_date(item.get("createdAt")),
            "updatedAt": self._serialize_date(item.get("updatedAt")),
            "ssh": {
                "ip": ssh.get("ip") or "",
                "user": ssh.get("user") or "",
                "password": ssh.get("password") or "",
            },
            "infrastructure": {
                "clusterName": infrastructure.get("clusterName") or "",
                "networkMode": infrastructure.get("networkMode") or "",
                "privateNetworkPrefix": infrastructure.get("privateNetworkPrefix") or "",
                "box": infrastructure.get("box") or "",
                "osProfile": infrastructure.get("osProfile") or "",
                "vms": infrastructure.get("vms") or [],
            },
            "services": {
                "platforms": services.get("platforms") or {},
                "hadoopMode": services.get("hadoopMode") or "",
                "sparkMode": services.get("sparkMode") or "",
                "kafkaMode": services.get("kafkaMode") or "",
                "assignments": services.get("assignments") or [],
            },
            "monitoringAdvanced": {
                "enabled": bool(monitoring.get("enabled")),
                "status": monitoring.get("status") or "",
                "vmStatus": monitoring.get("vmStatus") or "",
                "urls": monitoring.get("urls") or {},
                "monitoringVm": monitoring.get("monitoringVm") or {},
            },
        }

    def delete_cluster(self, cluster_id: str) -> bool:
        try:
            result = self.clusters.delete_one({"_id": ObjectId(cluster_id)})
            return result.deleted_count > 0
        except Exception:
            return False


_admin_clusters_service = None


def get_admin_clusters_service():
    global _admin_clusters_service

    if _admin_clusters_service is None:
        db = current_app.config["DB"]
        _admin_clusters_service = AdminClustersService(db)

    return _admin_clusters_service