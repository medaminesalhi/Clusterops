from datetime import datetime
from typing import Optional


class DeploymentArchiveService:
    def __init__(self) -> None:
        self._db = None

    def configure(self, db) -> None:
        self._db = db

    def is_ready(self) -> bool:
        return self._db is not None

    def ensure_run(self, deployment_id: str) -> None:
        if not self.is_ready():
            return

        existing = self._db.deployment_runs.find_one({"deploymentId": deployment_id})
        if existing:
            return

        self._db.deployment_runs.insert_one({
            "deploymentId": deployment_id,
            "status": "running",
            "createdAt": self._now_iso(),
            "updatedAt": self._now_iso()
        })

    def append_deployment_log(self, deployment_id: str, level: str, message: str) -> None:
        if not self.is_ready():
            return

        self.ensure_run(deployment_id)

        self._db.deployment_log_entries.insert_one({
            "deploymentId": deployment_id,
            "timestamp": self._now_iso(),
            "level": level.upper(),
            "message": message
        })

        self._db.deployment_runs.update_one(
            {"deploymentId": deployment_id},
            {"$set": {"updatedAt": self._now_iso()}}
        )

    def append_trace(
        self,
        category: str,
        command: str,
        target: str = "",
        deployment_id: Optional[str] = None,
        status: str = "",
        stdout: str = "",
        stderr: str = ""
    ) -> None:
        if not self.is_ready() or not deployment_id:
            return

        self.ensure_run(deployment_id)

        self._db.deployment_trace_entries.insert_one({
            "deploymentId": deployment_id,
            "timestamp": self._now_iso(),
            "category": category,
            "target": target or "-",
            "status": status or "-",
            "command": command,
            "stdout": stdout,
            "stderr": stderr
        })

        self._db.deployment_runs.update_one(
            {"deploymentId": deployment_id},
            {"$set": {"updatedAt": self._now_iso()}}
        )

    def mark_run_status(self, deployment_id: str, status: str, final_error: str = "") -> None:
        if not self.is_ready():
            return

        self.ensure_run(deployment_id)

        self._db.deployment_runs.update_one(
            {"deploymentId": deployment_id},
            {
                "$set": {
                    "status": status,
                    "finalError": final_error,
                    "updatedAt": self._now_iso(),
                    "finishedAt": self._now_iso() if status in ("success", "error") else None
                }
            }
        )

    def _now_iso(self) -> str:
        return datetime.utcnow().isoformat() + "Z"


deployment_archive_service = DeploymentArchiveService()