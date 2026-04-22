from __future__ import annotations

import socket


class MonitoringRuntimeService:
    def check_port(self, host: str, port: int, timeout: float = 2.0) -> bool:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except Exception:
            return False

    def build_live_metrics_placeholder(self, monitoring_config: dict) -> dict:
        """
        Version simple au début.
        Plus tard on remplacera par une vraie lecture Prometheus.
        """
        vm_status = monitoring_config.get("vmStatus", "not_created")
        deployed = monitoring_config.get("status") == "deployed"

        if vm_status == "running" and deployed:
            return {
                "cpu": 42,
                "ram": 58,
                "disk": 37,
                "targetsUp": len(monitoring_config.get("targets", {}).get("nodeExporter", []))
                             + len(monitoring_config.get("targets", {}).get("jmx", [])),
                "alertsFiring": 1 if monitoring_config.get("stack", {}).get("alertmanager") else 0,
                "exportersUp": len(monitoring_config.get("targets", {}).get("nodeExporter", []))
                               + len(monitoring_config.get("targets", {}).get("jmx", []))
            }

        return {
            "cpu": 0,
            "ram": 0,
            "disk": 0,
            "targetsUp": 0,
            "alertsFiring": 0,
            "exportersUp": 0
        }


monitoring_runtime_service = MonitoringRuntimeService()