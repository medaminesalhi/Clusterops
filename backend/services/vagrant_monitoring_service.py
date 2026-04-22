from __future__ import annotations

import subprocess
from pathlib import Path


class VagrantMonitoringService:
    def _run(self, cmd: list[str], cwd: Path) -> dict:
        result = subprocess.run(
            cmd,
            cwd=str(cwd),
            capture_output=True,
            text=True
        )
        return {
            "code": result.returncode,
            "stdout": result.stdout or "",
            "stderr": result.stderr or ""
        }

    def _build_monitoring_vm_block(self, monitoring_vm: dict) -> str:
        name = monitoring_vm["name"]
        hostname = monitoring_vm.get("hostname", name)
        ip = (
            monitoring_vm.get("ip")
            or monitoring_vm.get("privateIp")
            or monitoring_vm.get("ipAddress")
            or ""
        )
        cpu = int(monitoring_vm.get("cpu", 2))
        ram_gb = int(monitoring_vm.get("ramGb", 2))
        memory_mb = ram_gb * 1024

        block = f"""
  config.vm.define "{name}" do |{name}|
    {name}.vm.hostname = "{hostname}"
    {name}.vm.network "private_network", ip: "{ip}"
    {name}.vm.provider "virtualbox" do |vb|
      vb.name = "{name}"
      vb.memory = {memory_mb}
      vb.cpus = {cpu}
    end
  end
"""
        return block

    def ensure_monitoring_vm_defined(self, cluster_dir: Path, monitoring_vm: dict) -> dict:
        vagrantfile = cluster_dir / "Vagrantfile"

        if not vagrantfile.exists():
            return {
                "code": 1,
                "stdout": "",
                "stderr": f"Vagrantfile introuvable: {vagrantfile}"
            }

        content = vagrantfile.read_text(encoding="utf-8")

        vm_name = monitoring_vm["name"]
        marker_begin = f"# BEGIN MONITORING VM {vm_name}"
        marker_end = f"# END MONITORING VM {vm_name}"

        block_core = self._build_monitoring_vm_block(monitoring_vm)
        full_block = f"""
{marker_begin}
{block_core}
{marker_end}
"""

        if marker_begin in content and marker_end in content:
            start = content.index(marker_begin)
            end = content.index(marker_end) + len(marker_end)
            new_content = content[:start] + full_block + content[end:]
        elif f'config.vm.define "{vm_name}"' in content:
            return {
                "code": 0,
                "stdout": f"VM {vm_name} déjà définie dans le Vagrantfile.",
                "stderr": ""
            }
        else:
            insert_anchor = "end"
            idx = content.rfind(insert_anchor)
            if idx == -1:
                return {
                    "code": 1,
                    "stdout": "",
                    "stderr": "Impossible de modifier le Vagrantfile : mot-clé final 'end' introuvable."
                }
            new_content = content[:idx] + full_block + "\n" + content[idx:]

        vagrantfile.write_text(new_content, encoding="utf-8")

        return {
            "code": 0,
            "stdout": f"Définition Vagrant ajoutée/mise à jour pour {vm_name}.",
            "stderr": ""
        }

    def start_vm(self, cluster_dir: Path, vm_name: str) -> dict:
        return self._run(["vagrant", "up", vm_name], cluster_dir)

    def stop_vm(self, cluster_dir: Path, vm_name: str) -> dict:
        return self._run(["vagrant", "halt", vm_name], cluster_dir)

    def status_vm(self, cluster_dir: Path, vm_name: str) -> dict:
        return self._run(["vagrant", "status", vm_name], cluster_dir)


vagrant_monitoring_service = VagrantMonitoringService()