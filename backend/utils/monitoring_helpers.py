from __future__ import annotations

from datetime import datetime
from bson import ObjectId


def now_iso() -> str:
    return datetime.utcnow().isoformat() + "Z"


def get_cluster_or_raise(db, user_id: str, cluster_id: str):
    cluster = db.clusters.find_one({
        "_id": ObjectId(cluster_id),
        "userId": user_id
    })

    if not cluster:
        raise ValueError("Cluster introuvable pour cet utilisateur.")

    return cluster


def get_network_prefix(cluster: dict) -> str:
    infrastructure = cluster.get("infrastructure", {}) or {}

    prefix = (
        infrastructure.get("privateNetworkPrefix")
        or infrastructure.get("networkPrefix")
        or "192.168.56"
    )

    return str(prefix).strip()


def get_network_mode(cluster: dict) -> str:
    infrastructure = cluster.get("infrastructure", {}) or {}
    network_mode = infrastructure.get("networkMode") or "nat-private"
    return str(network_mode).strip()


def extract_vms(cluster: dict) -> list[dict]:
    infrastructure = cluster.get("infrastructure", {}) or {}
    return infrastructure.get("vms", []) or []


def extract_services(cluster: dict) -> dict:
    return cluster.get("services", {}) or {}


def build_default_monitoring_vm(cluster: dict) -> dict:
    prefix = get_network_prefix(cluster)
    network_mode = get_network_mode(cluster)

    return {
        "name": "monitoring",
        "hostname": "monitoring",
        "ip": f"{prefix}.50",
        "cpu": 2,
        "ramGb": 2,
        "diskGb": 20,
        "networkMode": network_mode,
        "osProfile": "ubuntu-server",
        "box": "ubuntu/jammy64"
    }


def build_default_monitoring_config(cluster: dict) -> dict:
    return {
        "enabled": False,
        "status": "not_deployed",
        "vmStatus": "not_created",
        "mode": "separate-vm",
        "monitoringVm": build_default_monitoring_vm(cluster),
        "stack": {
            "prometheus": True,
            "grafana": True,
            "nodeExporter": True,
            "jmxExporter": True,
            "alertmanager": True
        },
        "alerting": {
            "enabled": True,
            "slackEnabled": False,
            "slackWebhook": "",
            "slackChannel": "#cluster-alerts",
            "emailEnabled": False,
            "smtpHost": "",
            "smtpPort": 587,
            "emailFrom": "",
            "emailTo": ""
        },
        "prometheus": {
            "scrapeInterval": "15s",
            "evaluationInterval": "15s",
            "retentionTime": "5d"
        },
        "targets": {
            "nodeExporter": [],
            "jmx": []
        },
        "urls": {
            "prometheus": "",
            "grafana": "",
            "alertmanager": ""
        },
        "createdAt": now_iso(),
        "updatedAt": now_iso()
    }