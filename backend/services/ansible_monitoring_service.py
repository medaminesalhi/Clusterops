from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from services.ansible_service import ansible_service
from services.vm_ssh_service import VmSshConfig, vm_ssh_service
from utils.logger import backend_logger


class AnsibleMonitoringService:
    def __init__(self) -> None:
        self.backend_root = Path(__file__).resolve().parent.parent
        self.local_monitoring_root = self.backend_root / "ansible" / "monitoring"
        self.remote_monitoring_root = "/home/vagrant/monitoring-ansible"

    def _get_vm_ip(self, vm: dict) -> str:
        return (
            vm.get("privateIp")
            or vm.get("ipAddress")
            or vm.get("ip")
            or ""
        )

    def build_inventory_content(
        self,
        monitoring_vm: dict,
        cluster_vms: List[dict],
        jmx_targets: List[dict]
    ) -> str:
        monitoring_name = monitoring_vm.get("name", "monitoring")
        monitoring_ip = self._get_vm_ip(monitoring_vm)

        if not monitoring_ip:
            raise RuntimeError("IP de la VM monitoring introuvable.")

        lines: List[str] = []

        lines.append("[monitoring]")
        lines.append(
            f"{monitoring_name} "
            f"ansible_host={monitoring_ip} "
            f"ansible_user=vagrant "
            f"ansible_ssh_private_key_file=/home/vagrant/.ssh/id_rsa "
            f"ansible_python_interpreter=/usr/bin/python3"
        )
        lines.append("")

        lines.append("[cluster_nodes]")
        seen = set()
        for vm in cluster_vms:
            vm_name = str(vm.get("name") or "").strip()
            vm_ip = self._get_vm_ip(vm)

            if not vm_name or not vm_ip or vm_name in seen:
                continue

            seen.add(vm_name)
            lines.append(
                f"{vm_name} "
                f"ansible_host={vm_ip} "
                f"ansible_user=vagrant "
                f"ansible_ssh_private_key_file=/home/vagrant/.ssh/id_rsa "
                f"ansible_python_interpreter=/usr/bin/python3"
            )
        lines.append("")

        if jmx_targets:
            lines.append("[jmx_nodes]")
            for item in jmx_targets:
                item_name = str(item.get("name") or "").strip()
                item_ip = str(item.get("ip") or "").strip()
                item_port = item.get("jmxPort") or 9404

                if not item_name or not item_ip:
                    continue

                lines.append(
                    f"{item_name} "
                    f"ansible_host={item_ip} "
                    f"ansible_user=vagrant "
                    f"ansible_ssh_private_key_file=/home/vagrant/.ssh/id_rsa "
                    f"ansible_python_interpreter=/usr/bin/python3 "
                    f"jmx_port={item_port}"
                )
            lines.append("")

        lines.append("[all:vars]")
        lines.append("ansible_ssh_common_args='-o StrictHostKeyChecking=no -o UserKnownHostsFile=/dev/null'")
        lines.append("")

        return "\n".join(lines)

    def build_vars_content(
        self,
        monitoring_vm: dict,
        monitoring_config: dict,
        cluster_vms: List[dict],
        jmx_targets: List[dict]
    ) -> str:
        node_exporter_targets = []
        for vm in cluster_vms:
            ip = self._get_vm_ip(vm)
            if ip:
                node_exporter_targets.append(f"{ip}:9100")

        jmx_scrape_targets = []
        for item in jmx_targets:
            ip = str(item.get("ip") or "").strip()
            port = item.get("jmxPort") or 9404
            if ip:
                jmx_scrape_targets.append(f"{ip}:{port}")

        data = {
            "monitoring_vm": monitoring_vm,
            "stack": monitoring_config.get("stack", {}),
            "alerting": monitoring_config.get("alerting", {}),
            "prometheus_cfg": monitoring_config.get("prometheus", {}),
            "node_exporter_targets": node_exporter_targets,
            "jmx_targets": jmx_scrape_targets
        }

        return json.dumps(data, indent=2)

    def prepare_monitoring_ssh_access_safe(
        self,
        monitoring_config_vm: VmSshConfig,
        vm_ssh_configs: List[VmSshConfig],
        deployment_id: str
    ) -> Dict[str, object]:
        try:
            # On réutilise la logique existante : "master" = monitoring VM
            ansible_service.prepare_master_ssh_access(
                monitoring_config_vm,
                vm_ssh_configs,
                deployment_id
            )
            return {
                "code": 0,
                "stdout": "Confiance SSH monitoring -> autres VM préparée avec succès.",
                "stderr": "",
                "target": monitoring_config_vm.vm_name
            }
        except Exception as exc:
            return {
                "code": 1,
                "stdout": "",
                "stderr": str(exc),
                "target": monitoring_config_vm.vm_name
            }

    def bootstrap_ansible_in_monitoring_safe(
        self,
        monitoring_config_vm: VmSshConfig,
        deployment_id: str
    ) -> Dict[str, object]:
        command = r"""
export DEBIAN_FRONTEND=noninteractive &&
sudo apt-get update -y &&
sudo apt-get install -y software-properties-common python3 python3-pip sshpass rsync &&
python3 -m pip install --user ansible &&
mkdir -p ~/.local/bin &&
export PATH=$PATH:$HOME/.local/bin &&
~/.local/bin/ansible-playbook --version
"""
        try:
            out, err, code = vm_ssh_service.run_command(monitoring_config_vm, command, timeout=1800)

            backend_logger.log_trace(
                category="BOOTSTRAP_ANSIBLE_MONITORING_VM",
                command=command,
                target=monitoring_config_vm.vm_name,
                deployment_id=deployment_id,
                status="OK" if code == 0 else "ERROR",
                stdout=out,
                stderr=err
            )

            return {
                "code": code,
                "stdout": out,
                "stderr": err,
                "target": monitoring_config_vm.vm_name
            }
        except Exception as exc:
            return {
                "code": 1,
                "stdout": "",
                "stderr": str(exc),
                "target": monitoring_config_vm.vm_name
            }

    def upload_monitoring_project_to_monitoring_vm(
        self,
        monitoring_config_vm: VmSshConfig,
        monitoring_vm: dict,
        cluster_vms: List[dict],
        jmx_targets: List[dict],
        monitoring_config: dict,
        deployment_id: str
    ) -> Dict[str, object]:
        try:
            inventory_content = self.build_inventory_content(
                monitoring_vm=monitoring_vm,
                cluster_vms=cluster_vms,
                jmx_targets=jmx_targets
            )
            vars_content = self.build_vars_content(
                monitoring_vm=monitoring_vm,
                monitoring_config=monitoring_config,
                cluster_vms=cluster_vms,
                jmx_targets=jmx_targets
            )

            if not self.local_monitoring_root.exists():
                raise RuntimeError(f"Dossier ansible monitoring local introuvable: {self.local_monitoring_root}")

            vm_ssh_service.run_command(
                monitoring_config_vm,
                f"rm -rf {self.remote_monitoring_root} && mkdir -p {self.remote_monitoring_root}",
                timeout=60
            )

            vm_ssh_service.upload_directory(
                monitoring_config_vm,
                str(self.local_monitoring_root),
                self.remote_monitoring_root,
                timeout=180
            )

            vm_ssh_service.run_command(
                monitoring_config_vm,
                f"mkdir -p {self.remote_monitoring_root}/inventory",
                timeout=60
            )

            vm_ssh_service.upload_text(
                monitoring_config_vm,
                f"{self.remote_monitoring_root}/inventory/hosts.ini",
                inventory_content,
                timeout=60
            )

            vm_ssh_service.upload_text(
                monitoring_config_vm,
                f"{self.remote_monitoring_root}/inventory/vars.json",
                vars_content,
                timeout=60
            )

            backend_logger.log_trace(
                category="MONITORING_ANSIBLE_FILES_MONITORING_VM",
                command=f"upload monitoring ansible project to {self.remote_monitoring_root}",
                target=monitoring_config_vm.vm_name,
                deployment_id=deployment_id,
                status="OK",
                stdout=inventory_content + "\n\n--- vars.json ---\n" + vars_content
            )

            return {
                "code": 0,
                "stdout": inventory_content,
                "stderr": "",
                "target": monitoring_config_vm.vm_name,
                "remoteRoot": self.remote_monitoring_root
            }
        except Exception as exc:
            return {
                "code": 1,
                "stdout": "",
                "stderr": str(exc),
                "target": monitoring_config_vm.vm_name,
                "remoteRoot": self.remote_monitoring_root
            }

    def run_monitoring_playbook_in_monitoring_vm_safe(
        self,
        monitoring_config_vm: VmSshConfig,
        deployment_id: str
    ) -> Dict[str, object]:
        command = f"""
cd {self.remote_monitoring_root} &&
export DEBIAN_FRONTEND=noninteractive &&
export PATH=$PATH:$HOME/.local/bin &&
export ANSIBLE_CONFIG={self.remote_monitoring_root}/ansible.cfg &&
~/.local/bin/ansible-playbook -i inventory/hosts.ini site.yml -e @inventory/vars.json
"""
        try:
            out, err, code = vm_ssh_service.run_command(monitoring_config_vm, command, timeout=3600)

            backend_logger.log_trace(
                category="MONITORING_ANSIBLE_SITE_MONITORING_VM",
                command=command,
                target=monitoring_config_vm.vm_name,
                deployment_id=deployment_id,
                status="OK" if code == 0 else "ERROR",
                stdout=out,
                stderr=err
            )

            return {
                "code": code,
                "stdout": out,
                "stderr": err,
                "target": monitoring_config_vm.vm_name
            }
        except Exception as exc:
            return {
                "code": 1,
                "stdout": "",
                "stderr": str(exc),
                "target": monitoring_config_vm.vm_name
            }


ansible_monitoring_service = AnsibleMonitoringService()