from __future__ import annotations

from copy import deepcopy
from typing import Any, Dict, List, Optional

from bson import ObjectId

from services.ansible_monitoring_service import ansible_monitoring_service
from services.vagrant_service import vagrant_service
from services.vm_ssh_service import vm_ssh_service
from utils.monitoring_helpers import (
    build_default_monitoring_config,
    extract_services,
    extract_vms,
    get_network_mode,
    get_network_prefix,
    now_iso
)


class AdvancedMonitoringService:
    def _get_latest_cluster(self, db, user_id: str) -> dict:
        cluster = db.clusters.find_one(
            {"userId": user_id},
            sort=[("createdAt", -1)]
        )
        if not cluster:
            raise ValueError("Aucun cluster trouvé pour cet utilisateur.")
        return cluster

    def _get_cluster_by_id(self, db, user_id: str, cluster_id: str) -> dict:
        cluster = db.clusters.find_one({
            "_id": ObjectId(cluster_id),
            "userId": user_id
        })
        if not cluster:
            raise ValueError("Cluster introuvable pour cet utilisateur.")
        return cluster

    def _get_target_cluster(self, db, user_id: str, cluster_id: Optional[str] = None) -> dict:
        if cluster_id:
            return self._get_cluster_by_id(db, user_id, cluster_id)
        return self._get_latest_cluster(db, user_id)

    def _get_vm_ip(self, vm: dict) -> str:
        return (
            vm.get("privateIp")
            or vm.get("ipAddress")
            or vm.get("ip")
            or ""
        )

    def _tail(self, text: str, max_len: int = 6000) -> str:
        text = text or ""
        return text[-max_len:]

    def _append_deploy_log(
        self,
        logs: List[Dict[str, Any]],
        level: str,
        step: str,
        message: str
    ) -> None:
        logs.append({
            "timestamp": now_iso(),
            "level": level,
            "step": step,
            "message": message
        })

    def _append_command_result(
        self,
        logs: List[Dict[str, Any]],
        steps: List[Dict[str, Any]],
        key: str,
        label: str,
        stdout: str,
        stderr: str,
        code: int
    ) -> None:
        status = "done" if code == 0 else "error"

        steps.append({
            "key": key,
            "label": label,
            "status": status,
            "code": code,
            "stdout": self._tail(stdout),
            "stderr": self._tail(stderr)
        })

        if stdout.strip():
            self._append_deploy_log(logs, "info", key, self._tail(stdout))
        if stderr.strip():
            self._append_deploy_log(logs, "error", key, self._tail(stderr))

    def _find_existing_monitoring_vm(self, cluster: dict) -> Optional[dict]:
        monitoring_cfg = cluster.get("monitoringAdvanced") or {}
        monitoring_vm = monitoring_cfg.get("monitoringVm") or {}
        if monitoring_vm.get("name"):
            return monitoring_vm

        for vm in extract_vms(cluster):
            if str(vm.get("name") or "").strip().lower() == "monitoring":
                return vm

        return None

    def _normalize_monitoring_config(self, cluster: dict, raw_monitoring: Optional[dict]) -> dict:
        default_cfg = build_default_monitoring_config(cluster)
        monitoring = raw_monitoring or {}

        existing_vm = self._find_existing_monitoring_vm(cluster)
        has_real_monitoring = bool(
            monitoring.get("enabled")
            or monitoring.get("monitoringVm")
            or existing_vm
        )

        if has_real_monitoring:
            monitoring_vm = {
                **default_cfg["monitoringVm"],
                **(existing_vm or {}),
                **(monitoring.get("monitoringVm") or {})
            }
        else:
            monitoring_vm = {
                "name": "",
                "hostname": "",
                "ip": "",
                "cpu": default_cfg["monitoringVm"].get("cpu", 2),
                "ramGb": default_cfg["monitoringVm"].get("ramGb", 2),
                "diskGb": default_cfg["monitoringVm"].get("diskGb", 20),
                "networkMode": default_cfg["monitoringVm"].get("networkMode", get_network_mode(cluster)),
                "osProfile": default_cfg["monitoringVm"].get("osProfile", "ubuntu-server"),
                "box": default_cfg["monitoringVm"].get("box", "ubuntu/jammy64")
            }

        stack = {
            **default_cfg["stack"],
            **(monitoring.get("stack") or {})
        }
        stack["prometheus"] = True
        stack["grafana"] = True
        stack["nodeExporter"] = True

        alerting = {
            **default_cfg["alerting"],
            **(monitoring.get("alerting") or {})
        }

        prometheus = {
            **default_cfg["prometheus"],
            **(monitoring.get("prometheus") or {})
        }

        targets = {
            **default_cfg["targets"],
            **(monitoring.get("targets") or {})
        }

        urls = {
            **default_cfg["urls"],
            **(monitoring.get("urls") or {})
        }

        enabled = bool(monitoring.get("enabled", False))
        if existing_vm and not monitoring.get("status"):
            enabled = True

        status = monitoring.get("status")
        vm_status = monitoring.get("vmStatus")

        if not has_real_monitoring:
            status = "not_deployed"
            vm_status = "not_created"
            urls = {
                "prometheus": "",
                "grafana": "",
                "alertmanager": ""
            }
            targets = {
                "nodeExporter": [],
                "jmx": []
            }
        else:
            status = status or ("detected" if enabled else "not_deployed")
            vm_status = vm_status or ("running" if enabled else "stopped")

        return {
            **default_cfg,
            **monitoring,
            "monitoringVm": monitoring_vm,
            "stack": stack,
            "alerting": alerting,
            "prometheus": prometheus,
            "targets": targets,
            "urls": urls,
            "enabled": enabled if has_real_monitoring else False,
            "status": status,
            "vmStatus": vm_status,
            "mode": monitoring.get("mode", default_cfg["mode"]),
            "createdAt": monitoring.get("createdAt", default_cfg["createdAt"]),
            "updatedAt": monitoring.get("updatedAt", default_cfg["updatedAt"]),
            "deploymentLogs": monitoring.get("deploymentLogs", []),
            "deploymentSteps": monitoring.get("deploymentSteps", [])
        }

    def _build_ui_state(self, monitoring: dict) -> dict:
        vm = monitoring.get("monitoringVm") or {}

        vm_exists = bool(
            monitoring.get("enabled")
            or (vm.get("name") and self._get_vm_ip(vm))
        )

        return {
            "vmExists": vm_exists,
            "showDeployForm": not vm_exists,
            "showMonitoringDetails": vm_exists,
            "canDeploy": not vm_exists,
            "canStart": vm_exists and monitoring.get("vmStatus") in ["stopped", "error", "not_created"],
            "canStop": vm_exists and monitoring.get("vmStatus") == "running"
        }

    def get_page_data(self, db, user_id: str, cluster_id: Optional[str] = None) -> dict:
        cluster = self._get_target_cluster(db, user_id, cluster_id)
        monitoring = self._normalize_monitoring_config(cluster, cluster.get("monitoringAdvanced"))

        monitoring_vm = monitoring.get("monitoringVm") or {}
        if monitoring.get("enabled") and self._get_vm_ip(monitoring_vm):
            monitoring["urls"] = self.build_urls(monitoring_vm, monitoring)

        cluster_nodes = self._cluster_nodes_only(cluster)

        return {
            "clusterId": str(cluster["_id"]),
            "clusterInfo": {
                "clusterName": cluster.get("name", "Cluster"),
                "masterIp": self.find_master_ip(cluster),
                "networkPrefix": get_network_prefix(cluster),
                "networkMode": get_network_mode(cluster),
                "detectedNodes": len(cluster_nodes),
                "detectedPlatforms": self.detect_platforms(cluster)
            },
            "monitoring": monitoring,
            "uiState": self._build_ui_state(monitoring),
            "liveMetrics": {
                "prometheusTargetsUp": 0,
                "nodeExporterTargets": len(monitoring.get("targets", {}).get("nodeExporter", []) or []),
                "jmxTargets": len(monitoring.get("targets", {}).get("jmx", []) or []),
                "lastRefreshAt": now_iso()
            }
        }

    def deploy_monitoring(
        self,
        db,
        user_id: str,
        cluster_id: Optional[str] = None,
        payload: Optional[dict] = None
    ) -> dict:
        payload = payload or {}

        cluster = self._get_target_cluster(db, user_id, cluster_id)
        effective_cluster_id = str(cluster["_id"])

        monitoring_config = self._normalize_monitoring_config(
            cluster,
            cluster.get("monitoringAdvanced")
        )

        existing_vm = self._find_existing_monitoring_vm(cluster)
        if existing_vm and monitoring_config.get("enabled"):
            monitoring_config["urls"] = self.build_urls(existing_vm, monitoring_config)
            return {
                "success": False,
                "message": "Une VM monitoring existe déjà pour ce cluster. Utilisez démarrer/arrêter au lieu de redéployer.",
                "clusterId": effective_cluster_id,
                "monitoring": monitoring_config,
                "uiState": self._build_ui_state(monitoring_config),
                "logs": monitoring_config.get("deploymentLogs", []),
                "steps": monitoring_config.get("deploymentSteps", [])
            }

        ssh_data = cluster.get("ssh") or {}
        if not ssh_data.get("ip") or not ssh_data.get("user") or not ssh_data.get("password"):
            raise ValueError("Configuration SSH introuvable ou incomplète pour ce cluster.")

        runner = vagrant_service.build_runner(ssh_data)
        paths = self._build_remote_paths(cluster)

        logs: List[Dict[str, Any]] = []
        steps: List[Dict[str, Any]] = []

        monitoring_vm = payload.get("monitoringVm") or monitoring_config["monitoringVm"]
        alerting = payload.get("alerting") or monitoring_config["alerting"]
        prometheus_cfg = payload.get("prometheus") or monitoring_config["prometheus"]
        stack_payload = payload.get("stack") or {}

        if not monitoring_vm.get("name"):
            raise ValueError("Le nom de la VM monitoring est obligatoire.")
        if not self._get_vm_ip(monitoring_vm):
            raise ValueError("L'adresse IP de la VM monitoring est obligatoire.")

        monitoring_config["stack"]["prometheus"] = True
        monitoring_config["stack"]["grafana"] = True
        monitoring_config["stack"]["nodeExporter"] = True
        monitoring_config["stack"]["jmxExporter"] = bool(
            stack_payload.get("jmxExporter", monitoring_config["stack"].get("jmxExporter", True))
        )
        monitoring_config["stack"]["alertmanager"] = bool(
            stack_payload.get("alertmanager", monitoring_config["stack"].get("alertmanager", True))
        )

        monitoring_config["enabled"] = True
        monitoring_config["status"] = "provisioning"
        monitoring_config["vmStatus"] = "provisioning"
        monitoring_config["monitoringVm"] = monitoring_vm
        monitoring_config["alerting"] = {
            **monitoring_config["alerting"],
            **alerting
        }
        monitoring_config["prometheus"] = {
            **monitoring_config["prometheus"],
            **prometheus_cfg
        }
        monitoring_config["updatedAt"] = now_iso()
        monitoring_config["deploymentLogs"] = logs
        monitoring_config["deploymentSteps"] = steps

        db.clusters.update_one(
            {"_id": cluster["_id"]},
            {"$set": {"monitoringAdvanced": monitoring_config}}
        )

        updated_cluster_doc = self._save_monitoring_vm_into_cluster(cluster, monitoring_vm, db)
        effective_payload = self._build_cluster_payload_for_monitoring(updated_cluster_doc, monitoring_config)

        self._append_deploy_log(logs, "info", "prepare", "Préparation du dossier distant...")
        prepare_out, prepare_err, prepare_code = vagrant_service.prepare_remote_directory(
            runner,
            paths["baseDir"],
            deployment_id=f"monitoring-{effective_cluster_id}"
        )
        self._append_command_result(logs, steps, "prepare", "Préparation dossier distant", prepare_out, prepare_err, prepare_code)
        if prepare_code != 0:
            return self._mark_monitoring_error(
                db, cluster["_id"], monitoring_config, logs, steps,
                "Erreur préparation dossier distant."
            )

        vagrantfile_content = vagrant_service.generate_vagrantfile(effective_payload)

        self._append_deploy_log(logs, "info", "vagrantfile", "Écriture du Vagrantfile...")
        write_out, write_err, write_code = vagrant_service.upload_vagrantfile(
            runner,
            vagrantfile_content,
            paths["vagrantfilePath"],
            deployment_id=f"monitoring-{effective_cluster_id}"
        )
        self._append_command_result(logs, steps, "writeVagrantfile", "Écriture Vagrantfile", write_out, write_err, write_code)
        if write_code != 0:
            return self._mark_monitoring_error(
                db, cluster["_id"], monitoring_config, logs, steps,
                "Erreur écriture Vagrantfile."
            )

        self._append_deploy_log(logs, "info", "vagrantUp", f"Démarrage de la VM monitoring '{monitoring_vm['name']}'...")
        up_out, up_err, up_code = self._run_remote_vagrant_target_action(
            runner=runner,
            base_dir=paths["baseDir"],
            vm_name=monitoring_vm["name"],
            action="up"
        )
        self._append_command_result(logs, steps, "vagrantUp", "Création / démarrage VM monitoring", up_out, up_err, up_code)
        if up_code != 0:
            return self._mark_monitoring_error(
                db, cluster["_id"], monitoring_config, logs, steps,
                "Erreur vagrant up monitoring."
            )

        self._append_deploy_log(logs, "info", "sshConfig", "Lecture de vagrant ssh-config...")
        ssh_out, ssh_err, ssh_code = vagrant_service.get_vagrant_ssh_config(
            runner,
            paths["baseDir"],
            deployment_id=f"monitoring-{effective_cluster_id}"
        )
        self._append_command_result(logs, steps, "vagrantSshConfig", "Lecture vagrant ssh-config", ssh_out, ssh_err, ssh_code)
        if ssh_code != 0:
            return self._mark_monitoring_error(
                db, cluster["_id"], monitoring_config, logs, steps,
                "Impossible de lire vagrant ssh-config."
            )

        vm_configs = vm_ssh_service.parse_vagrant_ssh_config(ssh_out)
        if not vm_configs:
            self._append_deploy_log(logs, "error", "sshConfig", "Aucune configuration SSH VM exploitable trouvée.")
            return self._mark_monitoring_error(
                db, cluster["_id"], monitoring_config, logs, steps,
                "Aucune configuration SSH VM exploitable trouvée."
            )

        executor_vm_name = monitoring_vm["name"]
        monitoring_vm_config = vm_ssh_service.find_vm_config(vm_configs, executor_vm_name)

        if not monitoring_vm_config:
            self._append_deploy_log(logs, "error", "sshConfig", f"VM monitoring '{executor_vm_name}' introuvable dans ssh-config.")
            return self._mark_monitoring_error(
                db, cluster["_id"], monitoring_config, logs, steps,
                f"VM monitoring '{executor_vm_name}' introuvable dans ssh-config."
            )

        self._append_deploy_log(logs, "info", "trust", "Préparation de la confiance SSH monitoring -> cluster...")
        trust_info = ansible_monitoring_service.prepare_monitoring_ssh_access_safe(
            monitoring_vm_config,
            vm_configs,
            deployment_id=f"monitoring-{effective_cluster_id}"
        )
        self._append_command_result(
            logs, steps, "trust", "Préparation confiance SSH",
            trust_info.get("stdout", ""), trust_info.get("stderr", ""), trust_info.get("code", 1)
        )
        if trust_info["code"] != 0:
            return self._mark_monitoring_error(
                db, cluster["_id"], monitoring_config, logs, steps,
                "Impossible de préparer la confiance SSH depuis la VM monitoring."
            )

        self._append_deploy_log(logs, "info", "bootstrap", "Installation d'Ansible dans la VM monitoring...")
        bootstrap_info = ansible_monitoring_service.bootstrap_ansible_in_monitoring_safe(
            monitoring_vm_config,
            deployment_id=f"monitoring-{effective_cluster_id}"
        )
        self._append_command_result(
            logs, steps, "bootstrap", "Bootstrap Ansible",
            bootstrap_info.get("stdout", ""), bootstrap_info.get("stderr", ""), bootstrap_info.get("code", 1)
        )
        if bootstrap_info["code"] != 0:
            return self._mark_monitoring_error(
                db, cluster["_id"], monitoring_config, logs, steps,
                "Impossible d’installer Ansible dans la VM monitoring."
            )

        cluster_nodes_only = self._cluster_nodes_only(updated_cluster_doc)

        targets = self.build_targets(updated_cluster_doc, monitoring_config)
        monitoring_config["targets"] = targets
        monitoring_config["urls"] = self.build_urls(monitoring_vm, monitoring_config)

        jmx_nodes = self.build_jmx_nodes(updated_cluster_doc)

        self._append_deploy_log(logs, "info", "uploadMonitoringProject", "Copie du projet monitoring Ansible...")
        upload_info = ansible_monitoring_service.upload_monitoring_project_to_monitoring_vm(
            monitoring_config_vm=monitoring_vm_config,
            monitoring_vm=monitoring_vm,
            cluster_vms=cluster_nodes_only,
            jmx_targets=jmx_nodes,
            monitoring_config=monitoring_config,
            deployment_id=f"monitoring-{effective_cluster_id}"
        )
        self._append_command_result(
            logs, steps, "uploadMonitoringProject", "Copie projet monitoring",
            upload_info.get("stdout", ""), upload_info.get("stderr", ""), upload_info.get("code", 1)
        )
        if upload_info["code"] != 0:
            return self._mark_monitoring_error(
                db, cluster["_id"], monitoring_config, logs, steps,
                "Impossible de copier le projet monitoring Ansible dans la VM monitoring."
            )

        self._append_deploy_log(logs, "info", "ansible", "Exécution du playbook monitoring...")
        playbook_info = ansible_monitoring_service.run_monitoring_playbook_in_monitoring_vm_safe(
            monitoring_config_vm=monitoring_vm_config,
            deployment_id=f"monitoring-{effective_cluster_id}"
        )
        self._append_command_result(
            logs, steps, "ansible", "Exécution playbook monitoring",
            playbook_info.get("stdout", ""), playbook_info.get("stderr", ""), playbook_info.get("code", 1)
        )

        monitoring_config["status"] = "deployed" if playbook_info["code"] == 0 else "error"
        monitoring_config["vmStatus"] = "running" if playbook_info["code"] == 0 else "error"
        monitoring_config["updatedAt"] = now_iso()
        monitoring_config["deploymentLogs"] = logs
        monitoring_config["deploymentSteps"] = steps

        db.clusters.update_one(
            {"_id": cluster["_id"]},
            {"$set": {"monitoringAdvanced": monitoring_config}}
        )

        return {
            "success": playbook_info["code"] == 0,
            "clusterId": effective_cluster_id,
            "executorVm": executor_vm_name,
            "monitoring": monitoring_config,
            "uiState": self._build_ui_state(monitoring_config),
            "logs": logs,
            "steps": steps
        }

    def start_monitoring_vm(self, db, user_id: str, cluster_id: Optional[str] = None) -> dict:
        cluster = self._get_target_cluster(db, user_id, cluster_id)
        monitoring = self._normalize_monitoring_config(cluster, cluster.get("monitoringAdvanced"))

        ssh_data = cluster.get("ssh") or {}
        if not ssh_data.get("ip") or not ssh_data.get("user") or not ssh_data.get("password"):
            raise ValueError("Configuration SSH cluster introuvable ou incomplète.")

        monitoring_vm = monitoring.get("monitoringVm") or {}
        vm_name = monitoring_vm.get("name")
        if not vm_name:
            raise ValueError("Nom de la VM monitoring introuvable.")

        runner = vagrant_service.build_runner(ssh_data)
        paths = self._build_remote_paths(cluster)

        out, err, code = self._run_remote_vagrant_target_action(
            runner=runner,
            base_dir=paths["baseDir"],
            vm_name=vm_name,
            action="up"
        )

        monitoring["vmStatus"] = "running" if code == 0 else "error"
        monitoring["status"] = "deployed" if code == 0 else monitoring.get("status", "error")
        monitoring["updatedAt"] = now_iso()
        monitoring["urls"] = self.build_urls(monitoring_vm, monitoring)

        db.clusters.update_one(
            {"_id": cluster["_id"]},
            {"$set": {"monitoringAdvanced": monitoring}}
        )

        return {
            "clusterId": str(cluster["_id"]),
            "monitoring": monitoring,
            "uiState": self._build_ui_state(monitoring),
            "result": {"stdout": out, "stderr": err, "code": code}
        }

    def stop_monitoring_vm(self, db, user_id: str, cluster_id: Optional[str] = None) -> dict:
        cluster = self._get_target_cluster(db, user_id, cluster_id)
        monitoring = self._normalize_monitoring_config(cluster, cluster.get("monitoringAdvanced"))

        ssh_data = cluster.get("ssh") or {}
        if not ssh_data.get("ip") or not ssh_data.get("user") or not ssh_data.get("password"):
            raise ValueError("Configuration SSH cluster introuvable ou incomplète.")

        monitoring_vm = monitoring.get("monitoringVm") or {}
        vm_name = monitoring_vm.get("name")
        if not vm_name:
            raise ValueError("Nom de la VM monitoring introuvable.")

        runner = vagrant_service.build_runner(ssh_data)
        paths = self._build_remote_paths(cluster)

        out, err, code = self._run_remote_vagrant_target_action(
            runner=runner,
            base_dir=paths["baseDir"],
            vm_name=vm_name,
            action="halt"
        )

        monitoring["vmStatus"] = "stopped" if code == 0 else "error"
        monitoring["updatedAt"] = now_iso()
        monitoring["urls"] = self.build_urls(monitoring_vm, monitoring)

        db.clusters.update_one(
            {"_id": cluster["_id"]},
            {"$set": {"monitoringAdvanced": monitoring}}
        )

        return {
            "clusterId": str(cluster["_id"]),
            "monitoring": monitoring,
            "uiState": self._build_ui_state(monitoring),
            "result": {"stdout": out, "stderr": err, "code": code}
        }

    def redeploy_monitoring(self, db, user_id: str, cluster_id: Optional[str] = None) -> dict:
        cluster = self._get_target_cluster(db, user_id, cluster_id)
        monitoring = self._normalize_monitoring_config(cluster, cluster.get("monitoringAdvanced"))

        if monitoring.get("enabled") and self._find_existing_monitoring_vm(cluster):
            raise ValueError("La VM monitoring existe déjà. Supprimez-la explicitement avant un redéploiement complet.")

        return self.deploy_monitoring(db, user_id, str(cluster["_id"]), monitoring)

    def _cluster_nodes_only(self, cluster: dict) -> List[dict]:
        vms = extract_vms(cluster)
        assignments = extract_services(cluster).get("assignments", []) or []
        assigned_names = {
            str(item.get("vmName") or "").strip()
            for item in assignments
            if item.get("vmName")
        }

        return [
            vm for vm in vms
            if str(vm.get("name") or "").strip() in assigned_names
        ]

    def build_targets(self, cluster: dict, monitoring_config: dict) -> dict:
        node_targets = []
        jmx_targets = []

        for vm in self._cluster_nodes_only(cluster):
            ip = self._get_vm_ip(vm)
            if ip:
                node_targets.append(f"{ip}:9100")

        if monitoring_config.get("stack", {}).get("jmxExporter"):
            jmx_nodes = self.build_jmx_nodes(cluster)
            for node in jmx_nodes:
                if node.get("ip"):
                    jmx_targets.append(f"{node['ip']}:{node['jmxPort']}")

        return {
            "nodeExporter": node_targets,
            "jmx": jmx_targets
        }

    def build_urls(self, monitoring_vm: dict, monitoring_config: dict) -> dict:
        ip = self._get_vm_ip(monitoring_vm)
        urls = {
            "prometheus": f"http://{ip}:9090" if ip else "",
            "grafana": f"http://{ip}:3000" if ip else "",
            "alertmanager": ""
        }

        if monitoring_config.get("stack", {}).get("alertmanager") and ip:
            urls["alertmanager"] = f"http://{ip}:9093"

        return urls

    def detect_platforms(self, cluster: dict) -> list[str]:
        services = extract_services(cluster)
        platforms = services.get("platforms", {}) or {}

        labels = []
        if platforms.get("hadoop"):
            labels.append("Hadoop")
        if platforms.get("spark"):
            labels.append("Spark")
        if platforms.get("kafka"):
            labels.append("Kafka")

        return labels

    def find_master_ip(self, cluster: dict) -> str:
        vms = extract_vms(cluster)
        services = extract_services(cluster)
        assignments = services.get("assignments", []) or []

        for item in assignments:
            roles = [str(r).strip().lower() for r in (item.get("roles") or [])]
            if "namenode" in roles or "active-namenode" in roles or "spark-master" in roles:
                vm_name = item.get("vmName")
                for vm in vms:
                    if vm.get("name") == vm_name:
                        return self._get_vm_ip(vm) or "-"

        assigned = self._cluster_nodes_only(cluster)
        if assigned:
            return self._get_vm_ip(assigned[0]) or "-"

        return "-"

    def build_jmx_nodes(self, cluster: dict) -> list[dict]:
        services = extract_services(cluster)
        assignments = services.get("assignments", []) or []
        vms = extract_vms(cluster)

        jmx_nodes = []
        seen = set()

        for item in assignments:
            vm_name = item.get("vmName")
            roles = [str(r).strip().lower() for r in (item.get("roles") or [])]

            has_java_service = any(role in [
                "namenode",
                "active-namenode",
                "standby-namenode",
                "resourcemanager",
                "nodemanager",
                "spark-master",
                "spark-worker",
                "kafka-node",
                "kafka-broker",
                "kafka-controller"
            ] for role in roles)

            if not has_java_service or vm_name in seen:
                continue

            for vm in vms:
                if vm.get("name") == vm_name:
                    ip = self._get_vm_ip(vm)
                    if not ip:
                        continue

                    seen.add(vm_name)
                    jmx_nodes.append({
                        "name": vm_name,
                        "ip": ip,
                        "jmxPort": 9404
                    })

        return jmx_nodes

    def _build_remote_paths(self, cluster: dict) -> Dict[str, str]:
        infrastructure = cluster.get("infrastructure") or {}
        cluster_name = (
            cluster.get("name")
            or infrastructure.get("clusterName")
            or "cluster-hadoop"
        ).strip()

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

    def _build_cluster_payload_for_monitoring(self, cluster: dict, monitoring_config: dict) -> Dict[str, Any]:
        infrastructure = deepcopy(cluster.get("infrastructure") or {})
        services = deepcopy(cluster.get("services") or {})
        ssh = deepcopy(cluster.get("ssh") or {})

        vms = infrastructure.get("vms") or []
        monitoring_vm = monitoring_config["monitoringVm"]

        monitoring_vm_name = monitoring_vm["name"]
        existing_names = [str(vm.get("name") or "").strip() for vm in vms]

        if monitoring_vm_name not in existing_names:
            vms.append({
                "id": len(vms) + 1,
                "name": monitoring_vm_name,
                "hostname": monitoring_vm.get("hostname", monitoring_vm_name),
                "cpu": monitoring_vm.get("cpu", 2),
                "ram": monitoring_vm.get("ramGb", 2) * 1024,
                "disk": monitoring_vm.get("diskGb", 20),
                "privateIp": self._get_vm_ip(monitoring_vm),
                "ipAddress": self._get_vm_ip(monitoring_vm),
                "ip": self._get_vm_ip(monitoring_vm)
            })

        infrastructure["vms"] = vms
        infrastructure["clusterName"] = (
            infrastructure.get("clusterName")
            or cluster.get("name")
            or "cluster-hadoop"
        )

        network_mode = monitoring_vm.get("networkMode") or infrastructure.get("networkMode") or "nat-private"
        infrastructure["networkMode"] = network_mode

        if "box" not in infrastructure or not infrastructure.get("box"):
            infrastructure["box"] = "ubuntu/jammy64"

        return {
            "ssh": ssh,
            "infrastructure": infrastructure,
            "services": services
        }

    def _save_monitoring_vm_into_cluster(self, cluster: dict, monitoring_vm: dict, db) -> dict:
        vms = extract_vms(cluster)
        names = [vm.get("name") for vm in vms]

        monitoring_entry = {
            "id": len(vms) + 1 if monitoring_vm["name"] not in names else None,
            "name": monitoring_vm["name"],
            "hostname": monitoring_vm.get("hostname", monitoring_vm["name"]),
            "cpu": monitoring_vm.get("cpu", 2),
            "ram": monitoring_vm.get("ramGb", 2) * 1024,
            "disk": monitoring_vm.get("diskGb", 20),
            "privateIp": self._get_vm_ip(monitoring_vm),
            "ipAddress": self._get_vm_ip(monitoring_vm),
            "ip": self._get_vm_ip(monitoring_vm)
        }

        if monitoring_vm["name"] not in names:
            db.clusters.update_one(
                {"_id": cluster["_id"]},
                {
                    "$push": {"infrastructure.vms": monitoring_entry},
                    "$set": {
                        "infrastructure.networkMode": monitoring_vm.get("networkMode", "nat-private"),
                        "monitoringAdvanced.monitoringVm": monitoring_vm
                    }
                }
            )
        else:
            db.clusters.update_one(
                {"_id": cluster["_id"]},
                {"$set": {"monitoringAdvanced.monitoringVm": monitoring_vm}}
            )

        return db.clusters.find_one({"_id": cluster["_id"]})

    def _mark_monitoring_error(
        self,
        db,
        cluster_object_id,
        monitoring_config: dict,
        logs: List[Dict[str, Any]],
        steps: List[Dict[str, Any]],
        message: str
    ) -> dict:
        monitoring_config["status"] = "error"
        monitoring_config["vmStatus"] = "error"
        monitoring_config["updatedAt"] = now_iso()
        monitoring_config["deploymentLogs"] = logs
        monitoring_config["deploymentSteps"] = steps

        db.clusters.update_one(
            {"_id": cluster_object_id},
            {"$set": {"monitoringAdvanced": monitoring_config}}
        )

        return {
            "success": False,
            "message": message,
            "monitoring": monitoring_config,
            "uiState": self._build_ui_state(monitoring_config),
            "logs": logs,
            "steps": steps
        }

    def _run_remote_vagrant_target_action(
        self,
        runner,
        base_dir: str,
        vm_name: str,
        action: str
    ):
        if action not in ["up", "halt", "reload", "destroy", "status"]:
            raise ValueError("Action Vagrant non supportée.")

        if action == "status":
            script = rf"""
$ProgressPreference = 'SilentlyContinue'
Set-Location "{base_dir}"

Write-Output "RUNNING_COMMAND=vagrant status {vm_name}"
vagrant status "{vm_name}"
$exitCode = $LASTEXITCODE

Write-Output ("VAGRANT_EXIT_CODE=" + $exitCode)
exit $exitCode
"""
        else:
            script = rf"""
$ProgressPreference = 'SilentlyContinue'
Set-Location "{base_dir}"

Write-Output "RUNNING_COMMAND=vagrant {action} {vm_name}"
vagrant {action} "{vm_name}"
$exitCode = $LASTEXITCODE

Write-Output ("VAGRANT_EXIT_CODE=" + $exitCode)
exit $exitCode
"""
        return runner.run_powershell_encoded(script)


advanced_monitoring_service = AdvancedMonitoringService()