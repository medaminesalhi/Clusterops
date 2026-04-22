"""
Ce fichier gère la partie Vagrant du déploiement. Son rôle est de préparer
le dossier de travail sur la machine Windows distante, de générer le contenu
du Vagrantfile à partir de la configuration reçue et d’exécuter les commandes
Vagrant nécessaires à la création et à l’inspection des machines virtuelles.

Chaque commande PowerShell/Vagrant exécutée sur la machine cliente est aussi
journalisée afin de conserver une traçabilité complète des opérations.
"""

from typing import Any, Dict, List, Tuple

from services.ssh_service import SSHCreds, SSHRunner
from utils.logger import backend_logger


class VagrantService:
    def build_runner(self, ssh_data: Dict[str, Any]) -> SSHRunner:
        creds = SSHCreds(
            ip=(ssh_data.get("ip") or "").strip(),
            user=(ssh_data.get("user") or "").strip(),
            password=ssh_data.get("password", "")
        )
        return SSHRunner(creds)

    def build_deployment_paths(self, payload: Dict[str, Any]) -> Dict[str, str]:
        infrastructure = payload.get("infrastructure") or {}
        cluster_name = (infrastructure.get("clusterName") or "cluster-hadoop").strip()

        safe_cluster_name = (
            cluster_name
            .replace(" ", "-")
            .replace("/", "-")
            .replace("\\", "-")
            .replace(":", "-")
        )

        base_dir = f"C:\\cluster-deploy\\{safe_cluster_name}"

        return {
            "clusterName": safe_cluster_name,
            "baseDir": base_dir,
            "vagrantfilePath": f"{base_dir}\\Vagrantfile"
        }

    def generate_vagrantfile(self, payload: Dict[str, Any]) -> str:
        infrastructure = payload.get("infrastructure") or {}
        vms = infrastructure.get("vms") or []
        network_mode = (infrastructure.get("networkMode") or "private_network").strip().lower()
        box = (infrastructure.get("box") or "ubuntu/jammy64").strip()

        lines: List[str] = []
        lines.append('Vagrant.configure("2") do |config|')
        lines.append(f'  config.vm.box = "{box}"')
        lines.append("  config.vm.boot_timeout = 600")
        lines.append("")

        for index, vm in enumerate(vms, start=1):
            vm_name = (vm.get("name") or f"vm-{index}").strip()
            vm_hostname = (vm.get("hostname") or vm_name).strip()
            vm_ip = (vm.get("ipAddress") or vm.get("ip") or f"192.168.56.{100 + index}").strip()

            cpu = self._safe_int(vm.get("cpu"), 2)
            ram = self._safe_int(vm.get("ram"), 2048)

            lines.append(f'  config.vm.define "{vm_name}" do |node|')
            lines.append(f'    node.vm.hostname = "{vm_hostname}"')

            if network_mode in ["private_network", "private", "nat-private"]:
                lines.append(f'    node.vm.network "private_network", ip: "{vm_ip}"')
            elif network_mode in ["public_network", "public"]:
                lines.append('    node.vm.network "public_network"')
            else:
                lines.append(f'    node.vm.network "private_network", ip: "{vm_ip}"')

            lines.append('    node.vm.provider "virtualbox" do |vb|')
            lines.append(f'      vb.name = "{vm_name}"')
            lines.append(f'      vb.memory = "{ram}"')
            lines.append(f'      vb.cpus = {cpu}')
            lines.append("    end")
            lines.append("  end")
            lines.append("")

        lines.append("end")
        return "\n".join(lines)

    def prepare_remote_directory(
        self,
        runner: SSHRunner,
        base_dir: str,
        deployment_id: str = ""
    ) -> Tuple[str, str, int]:
        script = rf"""
$ProgressPreference = 'SilentlyContinue'
$dir = "{base_dir}"

if (-not (Test-Path $dir)) {{
    New-Item -ItemType Directory -Path $dir -Force | Out-Null
}}

Write-Output ("DEPLOY_DIR=" + $dir)
exit 0
"""
        out, err, code = runner.run_powershell_encoded(script)
        self._trace("POWERSHELL_PREPARE_DIR", script, deployment_id, code, out, err)
        return out, err, code

    def upload_vagrantfile(
        self,
        runner: SSHRunner,
        vagrantfile_content: str,
        vagrantfile_path: str,
        deployment_id: str = ""
    ) -> Tuple[str, str, int]:
        escaped = vagrantfile_content.replace("`", "``").replace('"', '`"')

        script = rf"""
$ProgressPreference = 'SilentlyContinue'
$content = @"
{escaped}
"@

$path = "{vagrantfile_path}"
Set-Content -Path $path -Value $content -Encoding UTF8
Write-Output ("VAGRANTFILE_WRITTEN=" + $path)
exit 0
"""
        out, err, code = runner.run_powershell_encoded(script)
        self._trace("POWERSHELL_WRITE_VAGRANTFILE", script, deployment_id, code, out, err)
        return out, err, code

    def run_vagrant_up(
        self,
        runner: SSHRunner,
        base_dir: str,
        deployment_id: str = ""
    ) -> Tuple[str, str, int]:
        script = rf"""
$ProgressPreference = 'SilentlyContinue'
Set-Location "{base_dir}"

Write-Output "RUNNING_COMMAND=vagrant up"
vagrant up
$exitCode = $LASTEXITCODE

Write-Output ("VAGRANT_EXIT_CODE=" + $exitCode)
exit $exitCode
"""
        out, err, code = runner.run_powershell_encoded(script)
        self._trace("VAGRANT_UP", script, deployment_id, code, out, err)
        return out, err, code

    def get_vagrant_status(
        self,
        runner: SSHRunner,
        base_dir: str,
        deployment_id: str = ""
    ) -> Tuple[str, str, int]:
        script = rf"""
$ProgressPreference = 'SilentlyContinue'
Set-Location "{base_dir}"

Write-Output "RUNNING_COMMAND=vagrant status"
vagrant status
$exitCode = $LASTEXITCODE

Write-Output ("VAGRANT_STATUS_EXIT_CODE=" + $exitCode)
exit 0
"""
        out, err, code = runner.run_powershell_encoded(script)
        self._trace("VAGRANT_STATUS", script, deployment_id, code, out, err)
        return out, err, code

    def get_vagrant_ssh_config(
        self,
        runner: SSHRunner,
        base_dir: str,
        deployment_id: str = ""
    ) -> Tuple[str, str, int]:
        script = rf"""
$ProgressPreference = 'SilentlyContinue'
Set-Location "{base_dir}"

Write-Output "RUNNING_COMMAND=vagrant ssh-config"
vagrant ssh-config
$exitCode = $LASTEXITCODE

Write-Output ("VAGRANT_SSH_CONFIG_EXIT_CODE=" + $exitCode)
exit $exitCode
"""
        out, err, code = runner.run_powershell_encoded(script)
        self._trace("VAGRANT_SSH_CONFIG", script, deployment_id, code, out, err)
        return out, err, code

    def _trace(
        self,
        category: str,
        command: str,
        deployment_id: str,
        code: int,
        stdout: str,
        stderr: str
    ) -> None:
        backend_logger.log_trace(
            category=category,
            command=command,
            target="client-windows-host",
            deployment_id=deployment_id or None,
            status="OK" if code == 0 else "ERROR",
            stdout=stdout,
            stderr=stderr
        )

    def _safe_int(self, value: Any, default: int) -> int:
        try:
            parsed = int(value)
            return parsed if parsed > 0 else default
        except Exception:
            return default


vagrant_service = VagrantService()