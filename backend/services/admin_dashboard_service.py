from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from pymongo import MongoClient


class AdminDashboardService:
    def __init__(self, mongo_uri: str, db_name: str):
        self.client = MongoClient(mongo_uri)
        self.db = self.client[db_name]

        self.users = self.db["users"]
        self.clusters = self.db["clusters"]
        self.deployment_runs = self.db["deployment_runs"]

    def _safe_count(self, collection, query: Optional[dict] = None) -> int:
        try:
            return collection.count_documents(query or {})
        except Exception:
            return 0

    def _safe_find(self, collection, query: Optional[dict] = None, sort=None, limit: int = 10) -> List[dict]:
        try:
            cursor = collection.find(query or {})
            if sort:
                cursor = cursor.sort(sort)
            if limit:
                cursor = cursor.limit(limit)
            return list(cursor)
        except Exception:
            return []

    def _safe_iso(self, value: Any) -> str:
        if not value:
            return ""
        if isinstance(value, datetime):
            return value.isoformat() + "Z"
        return str(value)

    def _to_str(self, value: Any) -> str:
        try:
            return str(value)
        except Exception:
            return ""

    def _extract_owner_label(self, user_doc: Optional[dict]) -> str:
        if not user_doc:
            return "-"
        return (
            user_doc.get("username")
            or user_doc.get("email")
            or f"{user_doc.get('firstName', '')} {user_doc.get('lastName', '')}".strip()
            or "-"
        )

    def _get_user_map(self) -> Dict[str, dict]:
        users = self._safe_find(self.users, sort=[("createdAt", -1)], limit=1000)
        result: Dict[str, dict] = {}

        for user in users:
            result[self._to_str(user.get("_id"))] = user

        return result

    def _extract_cluster_status(self, cluster: dict) -> str:
        monitoring = cluster.get("monitoringAdvanced") or {}
        if monitoring.get("status") == "error":
            return "error"

        infrastructure = cluster.get("infrastructure") or {}
        vms = infrastructure.get("vms") or []

        if not vms:
            return "draft"

        return "active"

    def _build_user_stats(self) -> dict:
        return {
            "total": self._safe_count(self.users),
            "pending": self._safe_count(self.users, {"status": "pending"}),
            "approved": self._safe_count(self.users, {"status": "approved"}),
            "suspended": self._safe_count(self.users, {"status": "suspended"})
        }

    def _build_cluster_stats(self) -> dict:
        clusters = self._safe_find(self.clusters, sort=[("createdAt", -1)], limit=1000)

        total = len(clusters)
        active = 0
        error = 0
        monitoring_enabled = 0

        for cluster in clusters:
            status = self._extract_cluster_status(cluster)
            if status == "active":
                active += 1
            elif status == "error":
                error += 1

            if (cluster.get("monitoringAdvanced") or {}).get("enabled"):
                monitoring_enabled += 1

        return {
            "total": total,
            "active": active,
            "error": error,
            "monitoringEnabled": monitoring_enabled
        }

    def _build_deployment_stats(self) -> dict:
        return {
            "total": self._safe_count(self.deployment_runs),
            "running": self._safe_count(self.deployment_runs, {"status": "running"}),
            "success": self._safe_count(self.deployment_runs, {"status": "success"}),
            "error": self._safe_count(self.deployment_runs, {"status": "error"})
        }

    def _get_support_collection(self):
        try:
            names = self.db.list_collection_names()
            if "support_tickets" in names:
                return self.db["support_tickets"]
            if "reclamations" in names:
                return self.db["reclamations"]
        except Exception:
            pass
        return None

    def _build_support_stats(self) -> dict:
        collection = self._get_support_collection()

        if collection is None:
            return {
                "total": 0,
                "open": 0,
                "resolved": 0
            }

        return {
            "total": self._safe_count(collection),
            "open": self._safe_count(collection, {"status": {"$in": ["open", "pending", "new"]}}),
            "resolved": self._safe_count(collection, {"status": {"$in": ["resolved", "closed"]}})
        }

    def _build_recent_clusters(self, user_map: Dict[str, dict]) -> List[dict]:
        clusters = self._safe_find(self.clusters, sort=[("createdAt", -1)], limit=8)
        items: List[dict] = []

        for cluster in clusters:
            owner_id = self._to_str(cluster.get("userId"))
            owner = user_map.get(owner_id)

            infrastructure = cluster.get("infrastructure") or {}
            monitoring = cluster.get("monitoringAdvanced") or {}

            items.append({
                "id": self._to_str(cluster.get("_id")),
                "name": cluster.get("name") or infrastructure.get("clusterName") or "Cluster",
                "ownerId": owner_id,
                "ownerLabel": self._extract_owner_label(owner),
                "vmCount": len(infrastructure.get("vms") or []),
                "networkMode": infrastructure.get("networkMode") or "-",
                "status": self._extract_cluster_status(cluster),
                "monitoringEnabled": bool(monitoring.get("enabled")),
                "createdAt": self._safe_iso(cluster.get("createdAt"))
            })

        return items

    def _build_recent_deployments(self, user_map: Dict[str, dict]) -> List[dict]:
        runs = self._safe_find(self.deployment_runs, sort=[("createdAt", -1)], limit=8)
        items: List[dict] = []

        for run in runs:
            deployment_id = run.get("deploymentId") or ""
            cluster = self.clusters.find_one({"deploymentId": deployment_id}) or self.clusters.find_one({"deploymentId": str(deployment_id)})

            owner = None
            owner_id = ""
            cluster_id = ""
            cluster_name = "-"

            if cluster:
                owner_id = self._to_str(cluster.get("userId"))
                cluster_id = self._to_str(cluster.get("_id"))
                cluster_name = cluster.get("name") or "-"
                owner = user_map.get(owner_id)

            items.append({
                "deploymentId": str(deployment_id),
                "clusterId": cluster_id,
                "clusterName": cluster_name,
                "ownerLabel": self._extract_owner_label(owner),
                "status": run.get("status") or "unknown",
                "finalError": run.get("finalError") or "",
                "createdAt": self._safe_iso(run.get("createdAt")),
                "updatedAt": self._safe_iso(run.get("updatedAt")),
                "finishedAt": self._safe_iso(run.get("finishedAt"))
            })

        return items

    def _build_recent_tickets(self, user_map: Dict[str, dict]) -> List[dict]:
        collection = self._get_support_collection()

        if collection is None:
            return []

        docs = self._safe_find(collection, sort=[("createdAt", -1)], limit=8)
        items: List[dict] = []

        for doc in docs:
            owner_id = self._to_str(doc.get("userId"))
            owner = user_map.get(owner_id)

            items.append({
                "id": self._to_str(doc.get("_id")),
                "userId": owner_id,
                "userLabel": self._extract_owner_label(owner),
                "subject": doc.get("subject") or doc.get("title") or "Sans sujet",
                "message": doc.get("message") or doc.get("content") or "",
                "status": doc.get("status") or "open",
                "priority": doc.get("priority") or "normal",
                "createdAt": self._safe_iso(doc.get("createdAt"))
            })

        return items

    def _build_recent_activity(
        self,
        recent_clusters: List[dict],
        recent_deployments: List[dict],
        recent_tickets: List[dict]
    ) -> List[dict]:
        items: List[dict] = []

        for cluster in recent_clusters[:4]:
            items.append({
                "type": "cluster",
                "title": f"Cluster créé : {cluster['name']}",
                "subtitle": f"Utilisateur : {cluster['ownerLabel']}",
                "status": cluster["status"],
                "timestamp": cluster["createdAt"]
            })

        for dep in recent_deployments[:4]:
            items.append({
                "type": "deployment",
                "title": f"Déploiement : {dep['clusterName']}",
                "subtitle": f"Statut : {dep['status']}",
                "status": dep["status"],
                "timestamp": dep["updatedAt"] or dep["createdAt"]
            })

        for ticket in recent_tickets[:4]:
            items.append({
                "type": "support",
                "title": f"Ticket : {ticket['subject']}",
                "subtitle": f"Utilisateur : {ticket['userLabel']}",
                "status": ticket["status"],
                "timestamp": ticket["createdAt"]
            })

        items.sort(key=lambda x: x.get("timestamp", ""), reverse=True)
        return items[:10]

    def get_dashboard_data(self) -> dict:
        user_map = self._get_user_map()

        recent_clusters = self._build_recent_clusters(user_map)
        recent_deployments = self._build_recent_deployments(user_map)
        recent_tickets = self._build_recent_tickets(user_map)

        return {
            "summary": {
                "users": self._build_user_stats(),
                "clusters": self._build_cluster_stats(),
                "deployments": self._build_deployment_stats(),
                "support": self._build_support_stats()
            },
            "recentActivity": self._build_recent_activity(
                recent_clusters,
                recent_deployments,
                recent_tickets
            ),
            "recentClusters": recent_clusters,
            "recentDeployments": recent_deployments,
            "recentTickets": recent_tickets,
            "quickActions": [
                {"key": "go-users", "label": "Gérer les utilisateurs", "route": "/admin/users"},
                {"key": "go-clusters", "label": "Voir tous les clusters", "route": "/admin/clusters"},
                {"key": "go-deployments", "label": "Voir les déploiements", "route": "/admin/deployments"},
                {"key": "go-support", "label": "Ouvrir le support", "route": "/admin/support"},
                {"key": "go-platform", "label": "Aller vers la plateforme", "route": "/app/dashboard"}
            ]
        }