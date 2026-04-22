"""
Ce fichier gère l’accès SSH aux machines virtuelles Linux créées par Vagrant.
Il interprète les informations retournées par 'vagrant ssh-config', construit
les paramètres de connexion SSH des VM et permet d’exécuter des commandes
Linux à distance ainsi que de transférer des fichiers ou dossiers.

Dans l’architecture actuelle, ce service est utilisé par le backend pour
bootstrapper la VM master, copier le projet Ansible, exécuter Ansible dans
master et, si nécessaire, préparer la connectivité SSH entre master et workers.
"""

from __future__ import annotations

import os
import posixpath
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List, Optional, Tuple

import paramiko


@dataclass
class VmSshConfig:
    vm_name: str
    host: str
    port: int
    user: str
    identity_file: str


class VmSshService:
    def parse_vagrant_ssh_config(self, raw_text: str) -> List[VmSshConfig]:
        configs: List[VmSshConfig] = []
        current_vm_name: Optional[str] = None
        current_values: Dict[str, str] = {}

        for raw_line in raw_text.splitlines():
            line = raw_line.strip()
            if not line:
                continue

            host_match = re.match(r"^Host\s+(.+)$", line)
            if host_match:
                if current_vm_name and current_values:
                    parsed = self._build_vm_config(current_vm_name, current_values)
                    if parsed:
                        configs.append(parsed)

                current_vm_name = host_match.group(1).strip()
                current_values = {}
                continue

            kv_match = re.match(r"^([A-Za-z]+)\s+(.+)$", line)
            if kv_match:
                key = kv_match.group(1).strip()
                value = kv_match.group(2).strip().strip('"')
                current_values[key] = value

        if current_vm_name and current_values:
            parsed = self._build_vm_config(current_vm_name, current_values)
            if parsed:
                configs.append(parsed)

        return configs

    def find_vm_config(self, configs: List[VmSshConfig], vm_name: str) -> Optional[VmSshConfig]:
        for config in configs:
            if config.vm_name == vm_name:
                return config
        return None

    def test_vm_connection(self, vm_config: VmSshConfig, timeout: int = 15) -> Tuple[str, str, int]:
        return self.run_command(vm_config, "hostname && whoami && pwd", timeout=timeout)

    def run_command(
        self,
        vm_config: VmSshConfig,
        command: str,
        timeout: int = 60
    ) -> Tuple[str, str, int]:
        client = self._connect(vm_config, timeout=timeout)

        try:
            stdin, stdout, stderr = client.exec_command(command, timeout=timeout)
            out = stdout.read().decode("utf-8", errors="replace")
            err = stderr.read().decode("utf-8", errors="replace")
            exit_status = stdout.channel.recv_exit_status()
            return out, err, exit_status
        finally:
            client.close()

    def upload_text(
        self,
        vm_config: VmSshConfig,
        remote_path: str,
        content: str,
        timeout: int = 60
    ) -> None:
        client = self._connect(vm_config, timeout=timeout)
        try:
            sftp = client.open_sftp()
            try:
                self._ensure_remote_parent_dirs(sftp, remote_path)
                with sftp.file(remote_path, "w") as remote_file:
                    remote_file.write(content)
            finally:
                sftp.close()
        finally:
            client.close()

    def upload_file(
        self,
        vm_config: VmSshConfig,
        local_path: str,
        remote_path: str,
        timeout: int = 60
    ) -> None:
        client = self._connect(vm_config, timeout=timeout)
        try:
            sftp = client.open_sftp()
            try:
                self._ensure_remote_parent_dirs(sftp, remote_path)
                sftp.put(local_path, remote_path)
            finally:
                sftp.close()
        finally:
            client.close()

    def upload_directory(
        self,
        vm_config: VmSshConfig,
        local_dir: str,
        remote_dir: str,
        timeout: int = 120
    ) -> None:
        local_root = Path(local_dir)
        if not local_root.exists() or not local_root.is_dir():
            raise RuntimeError(f"Dossier local introuvable pour upload: {local_dir}")

        client = self._connect(vm_config, timeout=timeout)
        try:
            sftp = client.open_sftp()
            try:
                self._mkdir_p(sftp, remote_dir)

                for item in local_root.rglob("*"):
                    relative = item.relative_to(local_root).as_posix()
                    remote_path = posixpath.join(remote_dir, relative)

                    if item.is_dir():
                        self._mkdir_p(sftp, remote_path)
                    else:
                        self._ensure_remote_parent_dirs(sftp, remote_path)
                        sftp.put(str(item), remote_path)
            finally:
                sftp.close()
        finally:
            client.close()

    def _connect(self, vm_config: VmSshConfig, timeout: int = 60) -> paramiko.SSHClient:
        client = paramiko.SSHClient()
        client.set_missing_host_key_policy(paramiko.AutoAddPolicy())

        key_path = self._normalize_identity_file(vm_config.identity_file)
        key = self._load_private_key(key_path)

        client.connect(
            hostname=vm_config.host,
            port=vm_config.port,
            username=vm_config.user,
            pkey=key,
            timeout=timeout,
            banner_timeout=timeout,
            auth_timeout=timeout,
            look_for_keys=False,
            allow_agent=False
        )
        return client

    def _build_vm_config(self, vm_name: str, values: Dict[str, str]) -> Optional[VmSshConfig]:
        host = values.get("HostName", "127.0.0.1")
        port = self._safe_int(values.get("Port"), 22)
        user = values.get("User", "vagrant")
        identity_file = values.get("IdentityFile", "")

        if not identity_file:
            return None

        return VmSshConfig(
            vm_name=vm_name,
            host=host,
            port=port,
            user=user,
            identity_file=identity_file
        )

    def _safe_int(self, value: Optional[str], default: int) -> int:
        try:
            return int(value) if value is not None else default
        except Exception:
            return default

    def _normalize_identity_file(self, value: str) -> str:
        cleaned = value.strip().strip('"')
        cleaned = os.path.expanduser(cleaned)
        return os.path.normpath(cleaned)

    def _load_private_key(self, key_path: str):
        loaders = [
            paramiko.Ed25519Key.from_private_key_file,
            paramiko.RSAKey.from_private_key_file,
            paramiko.ECDSAKey.from_private_key_file,
        ]

        last_error: Optional[Exception] = None

        for loader in loaders:
            try:
                return loader(key_path)
            except Exception as exc:
                last_error = exc

        raise RuntimeError(f"Impossible de charger la clé privée SSH : {key_path}. Détail: {last_error}")

    def _ensure_remote_parent_dirs(self, sftp: paramiko.SFTPClient, remote_path: str) -> None:
        parent = posixpath.dirname(remote_path)
        self._mkdir_p(sftp, parent)

    def _mkdir_p(self, sftp: paramiko.SFTPClient, remote_dir: str) -> None:
        if not remote_dir or remote_dir == "/":
            return

        parts = remote_dir.strip("/").split("/")
        current = ""
        for part in parts:
            current = f"{current}/{part}" if current else f"/{part}"
            try:
                sftp.stat(current)
            except IOError:
                sftp.mkdir(current)


vm_ssh_service = VmSshService()