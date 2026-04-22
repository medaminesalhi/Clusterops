"""
Ce fichier centralise l’écriture des logs du backend. Il permet de conserver
des traces persistantes dans des fichiers .log pour chaque déploiement, ainsi
qu’un journal global des commandes exécutées sur la machine cible afin
d’assurer la traçabilité complète des actions réalisées.

Deux types de journaux sont gérés ici :
- les logs métier du déploiement, consultables aussi par le frontend ;
- les logs de traçabilité des commandes réellement lancées (PowerShell,
  Vagrant, Ansible), afin de garder un historique technique exploitable.
"""

from pathlib import Path
from datetime import datetime
from typing import Optional

from services.deployment_archive_service import deployment_archive_service


class BackendLogger:
    def __init__(self) -> None:
        self.logs_root = Path("logs")
        self.deployments_dir = self.logs_root / "deployments"
        self.trace_dir = self.logs_root / "trace"

        self.global_trace_file = self.trace_dir / "client_commands.log"
        self.system_file = self.logs_root / "system.log"

        self.deployments_dir.mkdir(parents=True, exist_ok=True)
        self.trace_dir.mkdir(parents=True, exist_ok=True)

    def configure_db(self, db) -> None:
        deployment_archive_service.configure(db)

    def log_system(self, level: str, message: str) -> None:
        self._append_line(
            self.system_file,
            f"[{self._now()}] [{level.upper()}] {message}"
        )

    def log_deployment(self, deployment_id: str, level: str, message: str) -> None:
        path = self.deployments_dir / f"{deployment_id}.log"
        self._append_line(
            path,
            f"[{self._now()}] [{level.upper()}] {message}"
        )

        deployment_archive_service.append_deployment_log(
            deployment_id=deployment_id,
            level=level,
            message=message
        )

    def log_trace(
        self,
        category: str,
        command: str,
        target: str = "",
        deployment_id: Optional[str] = None,
        status: str = "",
        stdout: str = "",
        stderr: str = ""
    ) -> None:
        base_line = (
            f"[{self._now()}] "
            f"CATEGORY={category} "
            f"TARGET={target or '-'} "
            f"DEPLOYMENT={deployment_id or '-'} "
            f"STATUS={status or '-'} "
            f"COMMAND={command}"
        )

        self._append_line(self.global_trace_file, base_line)

        if deployment_id:
            path = self.trace_dir / f"{deployment_id}_commands.log"
            self._append_line(path, base_line)

            if stdout.strip():
                self._append_line(path, "--- STDOUT BEGIN ---")
                self._append_multiline(path, stdout)
                self._append_line(path, "--- STDOUT END ---")

            if stderr.strip():
                self._append_line(path, "--- STDERR BEGIN ---")
                self._append_multiline(path, stderr)
                self._append_line(path, "--- STDERR END ---")

        deployment_archive_service.append_trace(
            category=category,
            command=command,
            target=target,
            deployment_id=deployment_id,
            status=status,
            stdout=stdout,
            stderr=stderr
        )

    def _append_line(self, path: Path, line: str) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        with open(path, "a", encoding="utf-8") as f:
            f.write(line.rstrip() + "\n")

    def _append_multiline(self, path: Path, content: str) -> None:
        for line in content.splitlines():
            self._append_line(path, line)

    def _now(self) -> str:
        return datetime.now().strftime("%Y-%m-%d %H:%M:%S")


backend_logger = BackendLogger()