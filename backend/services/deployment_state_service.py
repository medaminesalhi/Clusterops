import threading
import uuid
from datetime import datetime
from typing import Any, Dict, List, Optional

from utils.logger import backend_logger


class DeploymentStateService:
    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._deployments: Dict[str, Dict[str, Any]] = {}

    def create_deployment(self, payload: Optional[Dict[str, Any]] = None) -> str:
        deployment_id = str(uuid.uuid4())
        payload = payload or {}

        services = payload.get("services") or {}
        platforms = services.get("platforms") or {}
        spark_mode = str(services.get("sparkMode") or "standalone").strip().lower()
        kafka_mode = str(services.get("kafkaMode") or "combined").strip().lower()

        hadoop_enabled = bool(platforms.get("hadoop", False))
        spark_enabled = bool(platforms.get("spark", False))
        kafka_enabled = bool(platforms.get("kafka", False))

        components = [
            {"name": "Configuration", "status": "pending"},
            {"name": "Vagrantfile", "status": "pending"},
            {"name": "Machines virtuelles", "status": "pending"},
            {"name": "Ansible dans master", "status": "pending"},
            {"name": "Inventory Ansible", "status": "pending"},
            {"name": "Variables Ansible", "status": "pending"},
            {"name": "Java", "status": "pending"},
        ]

        if hadoop_enabled:
            components.extend([
                {"name": "Hadoop", "status": "pending"},
                {"name": "HDFS", "status": "pending"},
                {"name": "YARN", "status": "pending"},
            ])

        if spark_enabled:
            components.append({"name": "Spark", "status": "pending"})

            if spark_mode == "standalone":
                components.extend([
                    {"name": "Spark Master", "status": "pending"},
                    {"name": "Spark Workers", "status": "pending"},
                ])
            elif spark_mode == "yarn":
                components.append({"name": "Spark on YARN", "status": "pending"})
            elif spark_mode == "ha":
                components.append({"name": "Spark on Hadoop HA", "status": "pending"})

        if kafka_enabled:
            components.append({"name": "Kafka", "status": "pending"})

            if kafka_mode == "combined":
                components.append({"name": "Kafka Nodes", "status": "pending"})
            else:
                components.extend([
                    {"name": "Kafka Brokers", "status": "pending"},
                    {"name": "Kafka Controllers", "status": "pending"},
                ])

        deployment = {
            "deploymentId": deployment_id,
            "status": "pending",
            "currentStep": "Initialisation",
            "progress": 0,
            "error": None,
            "startedAt": self._now(),
            "finishedAt": None,
            "payload": payload,
            "steps": [
                {"key": "prepare", "label": "Préparation", "status": "pending"},
                {"key": "generate", "label": "Génération des fichiers", "status": "pending"},
                {"key": "vagrant", "label": "Création des VM", "status": "pending"},
                {"key": "bootstrap_master_ansible", "label": "Bootstrap Ansible dans master", "status": "pending"},
                {"key": "ansible_deploy", "label": "Déploiement Ansible depuis master", "status": "pending"},
                {"key": "verify", "label": "Vérification finale", "status": "pending"},
            ],
            "components": components,
            "logs": [],
        }

        with self._lock:
            self._deployments[deployment_id] = deployment

        self.add_log(deployment_id, "info", "Déploiement créé avec succès. En attente de démarrage.")
        return deployment_id

    def get_status(self, deployment_id: str) -> Optional[Dict[str, Any]]:
        with self._lock:
            deployment = self._deployments.get(deployment_id)
            if deployment is None:
                return None

            return {
                "deploymentId": deployment["deploymentId"],
                "status": deployment["status"],
                "currentStep": deployment["currentStep"],
                "progress": deployment["progress"],
                "error": deployment["error"],
                "startedAt": deployment["startedAt"],
                "finishedAt": deployment["finishedAt"],
                "steps": [dict(x) for x in deployment["steps"]],
                "components": [dict(x) for x in deployment["components"]],
            }

    def get_logs(self, deployment_id: str) -> Optional[List[Dict[str, Any]]]:
        with self._lock:
            deployment = self._deployments.get(deployment_id)
            if deployment is None:
                return None
            return [dict(x) for x in deployment["logs"]]

    def start_deployment(self, deployment_id: str) -> bool:
        with self._lock:
            deployment = self._deployments.get(deployment_id)
            if deployment is None:
                return False

            deployment["status"] = "running"
            deployment["currentStep"] = "Préparation"
            deployment["progress"] = 1

        self.add_log(deployment_id, "info", "Le déploiement a démarré.")
        return True

    def set_step_running(self, deployment_id: str, step_key: str) -> bool:
        with self._lock:
            deployment = self._deployments.get(deployment_id)
            if deployment is None:
                return False

            step_label = step_key
            for step in deployment["steps"]:
                if step["key"] == step_key:
                    step["status"] = "running"
                    step_label = step["label"]
                elif step["status"] == "running":
                    step["status"] = "done"

            deployment["currentStep"] = step_label
            deployment["status"] = "running"
            deployment["progress"] = self._calculate_progress(deployment["steps"])

        self.add_log(deployment_id, "info", f"Étape en cours : {step_label}")
        return True

    def set_step_done(self, deployment_id: str, step_key: str) -> bool:
        with self._lock:
            deployment = self._deployments.get(deployment_id)
            if deployment is None:
                return False

            for step in deployment["steps"]:
                if step["key"] == step_key:
                    step["status"] = "done"
                    break

            deployment["progress"] = self._calculate_progress(deployment["steps"])
        return True

    def set_component_status(self, deployment_id: str, component_name: str, status: str) -> bool:
        with self._lock:
            deployment = self._deployments.get(deployment_id)
            if deployment is None:
                return False

            for component in deployment["components"]:
                if component["name"] == component_name:
                    component["status"] = status
                    return True
        return False

    def add_log(self, deployment_id: str, level: str, message: str) -> bool:
        with self._lock:
            deployment = self._deployments.get(deployment_id)
            if deployment is None:
                return False

            deployment["logs"].append({
                "timestamp": self._now(),
                "level": level,
                "message": message
            })

        backend_logger.log_deployment(deployment_id, level, message)
        return True

    def mark_completed(self, deployment_id: str) -> bool:
        with self._lock:
            deployment = self._deployments.get(deployment_id)
            if deployment is None:
                return False

            for step in deployment["steps"]:
                if step["status"] == "running":
                    step["status"] = "done"

            deployment["status"] = "success"
            deployment["currentStep"] = "Déploiement terminé"
            deployment["progress"] = 100
            deployment["finishedAt"] = self._now()

        self.add_log(deployment_id, "info", "Déploiement terminé avec succès.")
        return True

    def mark_failed(self, deployment_id: str, message: str) -> bool:
        with self._lock:
            deployment = self._deployments.get(deployment_id)
            if deployment is None:
                return False

            deployment["status"] = "error"
            deployment["error"] = message
            deployment["finishedAt"] = self._now()

        self.add_log(deployment_id, "error", message)
        return True

    def _calculate_progress(self, steps: List[Dict[str, Any]]) -> int:
        if not steps:
            return 0

        done_count = sum(1 for step in steps if step["status"] == "done")
        running_count = sum(1 for step in steps if step["status"] == "running")

        progress = (done_count / len(steps)) * 100
        if running_count > 0:
            progress += (1 / len(steps)) * 50

        return min(99, int(progress))

    def _now(self) -> str:
        return datetime.utcnow().isoformat() + "Z"


deployment_state_service = DeploymentStateService()