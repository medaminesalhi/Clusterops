from __future__ import annotations

import json
import re
import socket
from pathlib import Path
from typing import Any, Dict, List, Optional

from services.vagrant_service import vagrant_service
from services.vm_ssh_service import VmSshConfig, vm_ssh_service


class RuntimeCheckService:
    """
    Service runtime pour:
    - lire l'état Vagrant sur le host Windows distant via SSH
    - lire vagrant ssh-config
    - exécuter des commandes dans les VMs Linux via leurs configs SSH Vagrant
    - tester les ports
    """

    def build_cluster_paths(self, cluster_name: str) -> Dict[str, str]:
        safe_cluster_name = (
            (cluster_name or "bigdata-cluster")
            .replace(" ", "-")
            .replace("/", "-")
            .replace("\\", "-")
            .replace(":", "-")
            .strip()
        )

        base_dir = f"C:\\cluster-deploy\\{safe_cluster_name}"

        return {
            "clusterName": safe_cluster_name,
            "baseDir": base_dir,
            "vagrantfilePath": f"{base_dir}\\Vagrantfile"
        }

    def get_cluster_dir(self, cluster_name: str) -> Path:
        # Gardé pour compatibilité, mais n'est plus la méthode principale.
        return Path("C:/cluster-deploy") / cluster_name

    def get_vagrant_status_map(self, ssh_data: Dict[str, Any], cluster_name: str) -> Dict[str, str]:
        """
        Exécute `vagrant status --machine-readable` sur le host Windows distant
        puis retourne un dict comme:
        {
          "master": "running",
          "worker1": "poweroff"
        }
        """
        if not ssh_data.get("ip") or not ssh_data.get("user") or not ssh_data.get("password"):
            return {}

        runner = vagrant_service.build_runner(ssh_data)
        paths = self.build_cluster_paths(cluster_name)
        base_dir = paths["baseDir"]

        script = rf"""
$ProgressPreference = 'SilentlyContinue'
if (-not (Test-Path "{base_dir}")) {{
    Write-Output "CLUSTER_DIR_MISSING={base_dir}"
    exit 0
}}

Set-Location "{base_dir}"
vagrant status --machine-readable
$exitCode = $LASTEXITCODE
exit $exitCode
"""
        stdout, stderr, code = runner.run_powershell_encoded(script)
        if code != 0:
            return {}

        status_map: Dict[str, str] = {}

        for line in stdout.splitlines():
            parts = line.split(",")
            if len(parts) >= 4 and parts[2].strip() == "state-human-short":
                vm_name = parts[1].strip()
                state = parts[3].strip().lower()
                status_map[vm_name] = state

        return status_map

    def get_vm_configs(self, ssh_data: Dict[str, Any], cluster_name: str) -> List[VmSshConfig]:
        """
        Récupère vagrant ssh-config depuis le host Windows distant, puis parse
        les configs SSH exploitables des VM Linux.
        """
        if not ssh_data.get("ip") or not ssh_data.get("user") or not ssh_data.get("password"):
            return []

        runner = vagrant_service.build_runner(ssh_data)
        paths = self.build_cluster_paths(cluster_name)

        stdout, stderr, code = vagrant_service.get_vagrant_ssh_config(
            runner,
            paths["baseDir"],
            deployment_id=""
        )
        if code != 0:
            return []

        return vm_ssh_service.parse_vagrant_ssh_config(stdout)

    def run_vm_command(
        self,
        vm_configs: List[VmSshConfig],
        vm_name: str,
        command: str,
        timeout: int = 60
    ) -> tuple[str, str, int]:
        vm_config = vm_ssh_service.find_vm_config(vm_configs, vm_name)
        if not vm_config:
            return "", f"Configuration SSH introuvable pour la VM {vm_name}", 1

        return vm_ssh_service.run_command(vm_config, command, timeout=timeout)

    def check_port(self, host: str, port: int, timeout: float = 2.0) -> bool:
        try:
            with socket.create_connection((host, port), timeout=timeout):
                return True
        except Exception:
            return False

    def get_jps_processes(self, vm_configs: List[VmSshConfig], vm_name: str) -> List[str]:
        stdout, stderr, code = self.run_vm_command(vm_configs, vm_name, "jps", timeout=30)
        if code != 0:
            return []

        processes = []
        for line in stdout.splitlines():
            line = line.strip()
            if not line:
                continue
            parts = line.split()
            if len(parts) >= 2:
                processes.append(parts[1].strip())
        return processes

    def get_node_metrics(self, vm_configs: List[VmSshConfig], vm_name: str) -> Dict[str, Any]:
        """
        Récupère:
        - cpuUsage
        - memoryUsage
        - diskUsage
        - uptime
        """
        command = r"""
python3 - <<'PY'
import json
import shutil
import subprocess
import re

def get_cpu():
    try:
        out = subprocess.check_output("top -bn1 | grep 'Cpu(s)'", shell=True, text=True)
        m = re.search(r'(\d+(?:\.\d+)?)\s*id', out)
        if m:
            idle = float(m.group(1))
            return round(100 - idle, 1)
    except Exception:
        pass
    return 0

def get_mem():
    try:
        with open('/proc/meminfo', 'r', encoding='utf-8') as f:
            lines = f.readlines()
        mem_total = 0
        mem_avail = 0
        for line in lines:
            if line.startswith('MemTotal:'):
                mem_total = int(line.split()[1])
            elif line.startswith('MemAvailable:'):
                mem_avail = int(line.split()[1])
        if mem_total > 0:
            used = mem_total - mem_avail
            return round((used / mem_total) * 100, 1)
    except Exception:
        pass
    return 0

def get_disk():
    try:
        total, used, free = shutil.disk_usage('/')
        if total > 0:
            return round((used / total) * 100, 1)
    except Exception:
        pass
    return 0

def get_uptime():
    try:
        out = subprocess.check_output("uptime -p", shell=True, text=True).strip()
        return out
    except Exception:
        return "-"

print(json.dumps({
    "cpuUsage": get_cpu(),
    "memoryUsage": get_mem(),
    "diskUsage": get_disk(),
    "uptime": get_uptime()
}))
PY
"""
        stdout, stderr, code = self.run_vm_command(vm_configs, vm_name, command, timeout=45)

        if code != 0:
            return {
                "cpuUsage": 0,
                "memoryUsage": 0,
                "diskUsage": 0,
                "uptime": "-"
            }

        try:
            return json.loads(stdout.strip())
        except Exception:
            return {
                "cpuUsage": 0,
                "memoryUsage": 0,
                "diskUsage": 0,
                "uptime": "-"
            }


runtime_check_service = RuntimeCheckService()