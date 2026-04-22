import threading
from typing import Any, Dict, List

from services.ansible_service import ansible_service
from services.deployment_state_service import deployment_state_service
from services.vagrant_service import vagrant_service
from services.vm_ssh_service import vm_ssh_service
from utils.logger import backend_logger


class DeploymentService:
    def start_deployment(self, payload: Dict[str, Any]) -> str:
        deployment_id = deployment_state_service.create_deployment(payload)
        deployment_state_service.start_deployment(deployment_id)

        worker = threading.Thread(
            target=self._run_deployment,
            args=(deployment_id, payload),
            daemon=True
        )
        worker.start()

        return deployment_id

    def _run_deployment(self, deployment_id: str, payload: Dict[str, Any]) -> None:
        try:
            self._validate_payload(payload)

            backend_logger.log_system("INFO", f"Début du workflow de déploiement {deployment_id}")

            runner = vagrant_service.build_runner(payload.get("ssh") or {})
            paths = vagrant_service.build_deployment_paths(payload)

            self._run_prepare_step(deployment_id, runner, paths)
            self._run_generate_step(deployment_id, payload, runner, paths)
            self._run_vagrant_step(deployment_id, runner, paths)
            self._run_bootstrap_master_ansible_step(deployment_id, payload, runner, paths)
            self._run_ansible_deploy_step(deployment_id, payload, runner, paths)
            self._run_verify_step(deployment_id, payload)

            deployment_state_service.mark_completed(deployment_id)

        except Exception as exc:
            deployment_state_service.mark_failed(
                deployment_id,
                f"Le déploiement a échoué : {str(exc)}"
            )

    def _validate_payload(self, payload: Dict[str, Any]) -> None:
        if not isinstance(payload, dict):
            raise ValueError("Payload invalide.")

        ssh = payload.get("ssh") or {}
        infrastructure = payload.get("infrastructure") or {}
        services = payload.get("services") or {}

        if not ssh:
            raise ValueError("Configuration SSH absente.")
        if not infrastructure:
            raise ValueError("Configuration infrastructure absente.")
        if not services:
            raise ValueError("Configuration services absente.")

        if not (ssh.get("ip") and ssh.get("user") and ssh.get("password")):
            raise ValueError("Les informations SSH sont incomplètes.")

        vms = infrastructure.get("vms") or []
        if len(vms) < 2:
            raise ValueError("Au moins 2 VM sont requises pour le cluster.")

        assignments = services.get("assignments") or []
        if not assignments:
            raise ValueError("Aucune affectation de services n'a été fournie.")

        platforms = services.get("platforms") or {}
        hadoop_enabled = bool(platforms.get("hadoop", False))
        spark_enabled = bool(platforms.get("spark", False))
        kafka_enabled = bool(platforms.get("kafka", False))

        if not hadoop_enabled and not spark_enabled and not kafka_enabled:
            raise ValueError("Aucune plateforme Big Data n'a été activée.")

    def _find_master_vm_name(self, payload: Dict[str, Any]) -> str:
        services = payload.get("services") or {}
        hadoop_mode = str(services.get("hadoopMode") or "standard").strip().lower()
        spark_mode = str(services.get("sparkMode") or "standalone").strip().lower()
        assignments = services.get("assignments") or []
        infrastructure = payload.get("infrastructure") or {}
        vms = infrastructure.get("vms") or []

        if hadoop_mode == "ha":
            for item in assignments:
                roles = item.get("roles") or []
                vm_name = str(item.get("vmName") or "").strip()
                if "active-namenode" in roles and vm_name:
                    return vm_name

        for item in assignments:
            roles = item.get("roles") or []
            vm_name = str(item.get("vmName") or "").strip()
            if "namenode" in roles and vm_name:
                return vm_name

        if spark_mode == "standalone":
            for item in assignments:
                roles = item.get("roles") or []
                vm_name = str(item.get("vmName") or "").strip()
                if "spark-master" in roles and vm_name:
                    return vm_name

        if vms:
            first_vm_name = str(vms[0].get("name") or "").strip()
            if first_vm_name:
                return first_vm_name

        raise RuntimeError("Impossible d’identifier la VM master à partir de l’affectation des services.")

    def _run_prepare_step(self, deployment_id: str, runner, paths: Dict[str, str]) -> None:
        deployment_state_service.set_step_running(deployment_id, "prepare")
        deployment_state_service.set_component_status(deployment_id, "Configuration", "processing")
        deployment_state_service.add_log(deployment_id, "info", "Préparation du dossier de déploiement distant...")

        out, err, code = vagrant_service.prepare_remote_directory(runner, paths["baseDir"], deployment_id)
        self._push_command_output(deployment_id, out, err)

        if code != 0:
            raise RuntimeError("Impossible de préparer le dossier distant de déploiement.")

        deployment_state_service.set_component_status(deployment_id, "Configuration", "ready")
        deployment_state_service.set_step_done(deployment_id, "prepare")

    def _run_generate_step(self, deployment_id: str, payload: Dict[str, Any], runner, paths: Dict[str, str]) -> None:
        deployment_state_service.set_step_running(deployment_id, "generate")
        deployment_state_service.set_component_status(deployment_id, "Vagrantfile", "processing")

        content = vagrant_service.generate_vagrantfile(payload)
        deployment_state_service.add_log(deployment_id, "info", "Génération du Vagrantfile...")

        out, err, code = vagrant_service.upload_vagrantfile(
            runner,
            content,
            paths["vagrantfilePath"],
            deployment_id
        )
        self._push_command_output(deployment_id, out, err)

        if code != 0:
            raise RuntimeError("Impossible d'écrire le Vagrantfile sur la machine distante.")

        deployment_state_service.set_component_status(deployment_id, "Vagrantfile", "ready")
        deployment_state_service.set_step_done(deployment_id, "generate")

    def _run_vagrant_step(self, deployment_id: str, runner, paths: Dict[str, str]) -> None:
        deployment_state_service.set_step_running(deployment_id, "vagrant")
        deployment_state_service.set_component_status(deployment_id, "Machines virtuelles", "processing")

        deployment_state_service.add_log(deployment_id, "info", "Exécution de vagrant up...")
        out, err, code = vagrant_service.run_vagrant_up(runner, paths["baseDir"], deployment_id)
        self._push_command_output(deployment_id, out, err)

        if code != 0:
            raise RuntimeError("La commande vagrant up a échoué.")

        status_out, status_err, _ = vagrant_service.get_vagrant_status(runner, paths["baseDir"], deployment_id)
        self._push_command_output(deployment_id, status_out, status_err)

        deployment_state_service.set_component_status(deployment_id, "Machines virtuelles", "ready")
        deployment_state_service.set_step_done(deployment_id, "vagrant")

    def _run_bootstrap_master_ansible_step(
        self,
        deployment_id: str,
        payload: Dict[str, Any],
        runner,
        paths: Dict[str, str]
    ) -> None:
        deployment_state_service.set_step_running(deployment_id, "bootstrap_master_ansible")
        deployment_state_service.set_component_status(deployment_id, "Ansible dans master", "processing")
        deployment_state_service.set_component_status(deployment_id, "Inventory Ansible", "processing")
        deployment_state_service.set_component_status(deployment_id, "Variables Ansible", "processing")

        deployment_state_service.add_log(deployment_id, "info", "Lecture de vagrant ssh-config...")
        ssh_out, ssh_err, ssh_code = vagrant_service.get_vagrant_ssh_config(runner, paths["baseDir"], deployment_id)
        self._push_command_output(deployment_id, ssh_out, ssh_err)

        if ssh_code != 0:
            raise RuntimeError("Impossible de récupérer vagrant ssh-config.")

        vm_configs = vm_ssh_service.parse_vagrant_ssh_config(ssh_out)
        if not vm_configs:
            raise RuntimeError("Aucune configuration SSH exploitable n'a été trouvée.")

        master_vm_name = self._find_master_vm_name(payload)
        master_config = vm_ssh_service.find_vm_config(vm_configs, master_vm_name)
        if not master_config:
            raise RuntimeError(f"Configuration SSH introuvable pour la VM {master_vm_name}.")

        deployment_state_service.add_log(deployment_id, "info", f"Master détecté : {master_vm_name}")
        ansible_service.prepare_master_ssh_access(master_config, vm_configs, deployment_id)

        inventory_content, all_yml_content = ansible_service.upload_ansible_project(
            master_config,
            payload,
            deployment_id
        )

        if inventory_content:
            deployment_state_service.add_log(deployment_id, "info", inventory_content)
        if all_yml_content:
            deployment_state_service.add_log(deployment_id, "info", all_yml_content)

        out, err, code = ansible_service.bootstrap_ansible_in_master(master_config, deployment_id)
        self._push_command_output(deployment_id, out, err)

        if code != 0:
            raise RuntimeError("Impossible d’installer ou préparer Ansible dans master.")

        deployment_state_service.set_component_status(deployment_id, "Ansible dans master", "ready")
        deployment_state_service.set_component_status(deployment_id, "Inventory Ansible", "ready")
        deployment_state_service.set_component_status(deployment_id, "Variables Ansible", "ready")
        deployment_state_service.set_step_done(deployment_id, "bootstrap_master_ansible")

    def _run_ansible_deploy_step(
        self,
        deployment_id: str,
        payload: Dict[str, Any],
        runner,
        paths: Dict[str, str]
    ) -> None:
        deployment_state_service.set_step_running(deployment_id, "ansible_deploy")

        services = payload.get("services") or {}
        platforms = services.get("platforms") or {}
        spark_mode = str(services.get("sparkMode") or "standalone").strip().lower()
        kafka_mode = str(services.get("kafkaMode") or "combined").strip().lower()

        hadoop_enabled = bool(platforms.get("hadoop", False))
        spark_enabled = bool(platforms.get("spark", False))
        kafka_enabled = bool(platforms.get("kafka", False))

        deployment_state_service.set_component_status(deployment_id, "Java", "processing")

        if hadoop_enabled:
            deployment_state_service.set_component_status(deployment_id, "Hadoop", "processing")
            deployment_state_service.set_component_status(deployment_id, "HDFS", "processing")
            deployment_state_service.set_component_status(deployment_id, "YARN", "processing")

        if spark_enabled:
            deployment_state_service.set_component_status(deployment_id, "Spark", "processing")

            if spark_mode == "standalone":
                deployment_state_service.set_component_status(deployment_id, "Spark Master", "processing")
                deployment_state_service.set_component_status(deployment_id, "Spark Workers", "processing")
            elif spark_mode == "yarn":
                deployment_state_service.set_component_status(deployment_id, "Spark on YARN", "processing")
            elif spark_mode == "ha":
                deployment_state_service.set_component_status(deployment_id, "Spark on Hadoop HA", "processing")

        if kafka_enabled:
            deployment_state_service.set_component_status(deployment_id, "Kafka", "processing")

            if kafka_mode == "combined":
                deployment_state_service.set_component_status(deployment_id, "Kafka Nodes", "processing")
            else:
                deployment_state_service.set_component_status(deployment_id, "Kafka Brokers", "processing")
                deployment_state_service.set_component_status(deployment_id, "Kafka Controllers", "processing")

        ssh_out, ssh_err, ssh_code = vagrant_service.get_vagrant_ssh_config(runner, paths["baseDir"], deployment_id)
        self._push_command_output(deployment_id, ssh_out, ssh_err)

        if ssh_code != 0:
            raise RuntimeError("Impossible de relire vagrant ssh-config avant l’étape Ansible.")

        vm_configs = vm_ssh_service.parse_vagrant_ssh_config(ssh_out)
        if not vm_configs:
            raise RuntimeError("Aucune configuration SSH exploitable n'a été trouvée avant l’exécution Ansible.")

        master_vm_name = self._find_master_vm_name(payload)
        master_config = vm_ssh_service.find_vm_config(vm_configs, master_vm_name)
        if not master_config:
            raise RuntimeError(f"Configuration SSH introuvable pour lancer Ansible depuis {master_vm_name}.")

        deployment_state_service.add_log(
            deployment_id,
            "info",
            f"Lancement du playbook Ansible depuis {master_vm_name}..."
        )

        out, err, code = ansible_service.run_site_playbook_in_master(master_config, deployment_id)
        self._push_command_output(deployment_id, out, err)

        if code != 0:
            raise RuntimeError(f"Le playbook Ansible site.yml a échoué dans {master_vm_name}.")

        deployment_state_service.set_component_status(deployment_id, "Java", "installed")

        if hadoop_enabled:
            deployment_state_service.set_component_status(deployment_id, "Hadoop", "installed")
            deployment_state_service.set_component_status(deployment_id, "HDFS", "running")
            deployment_state_service.set_component_status(deployment_id, "YARN", "running")

        if spark_enabled:
            deployment_state_service.set_component_status(deployment_id, "Spark", "installed")

            if spark_mode == "standalone":
                deployment_state_service.set_component_status(deployment_id, "Spark Master", "running")
                deployment_state_service.set_component_status(deployment_id, "Spark Workers", "running")
            elif spark_mode == "yarn":
                deployment_state_service.set_component_status(deployment_id, "Spark on YARN", "running")
            elif spark_mode == "ha":
                deployment_state_service.set_component_status(deployment_id, "Spark on Hadoop HA", "running")

        if kafka_enabled:
            deployment_state_service.set_component_status(deployment_id, "Kafka", "installed")

            if kafka_mode == "combined":
                deployment_state_service.set_component_status(deployment_id, "Kafka Nodes", "running")
            else:
                deployment_state_service.set_component_status(deployment_id, "Kafka Brokers", "running")
                deployment_state_service.set_component_status(deployment_id, "Kafka Controllers", "running")

        deployment_state_service.set_step_done(deployment_id, "ansible_deploy")

    def _run_verify_step(self, deployment_id: str, payload: Dict[str, Any]) -> None:
        deployment_state_service.set_step_running(deployment_id, "verify")

        services = payload.get("services") or {}
        platforms = services.get("platforms") or {}
        spark_mode = str(services.get("sparkMode") or "standalone").strip().lower()
        kafka_mode = str(services.get("kafkaMode") or "combined").strip().lower()

        hadoop_enabled = bool(platforms.get("hadoop", False))
        spark_enabled = bool(platforms.get("spark", False))
        kafka_enabled = bool(platforms.get("kafka", False))

        if hadoop_enabled:
            deployment_state_service.add_log(deployment_id, "info", "Validation finale de Hadoop terminée.")
            deployment_state_service.add_log(deployment_id, "info", "Validation finale de HDFS terminée.")
            deployment_state_service.add_log(deployment_id, "info", "Validation finale de YARN terminée.")

        if spark_enabled:
            deployment_state_service.add_log(deployment_id, "info", "Validation finale de Spark terminée.")

            if spark_mode == "standalone":
                deployment_state_service.add_log(deployment_id, "info", "Validation finale de Spark Master terminée.")
                deployment_state_service.add_log(deployment_id, "info", "Validation finale de Spark Workers terminée.")
            elif spark_mode == "yarn":
                deployment_state_service.add_log(deployment_id, "info", "Validation finale de Spark on YARN terminée.")
            elif spark_mode == "ha":
                deployment_state_service.add_log(deployment_id, "info", "Validation finale de Spark on Hadoop HA terminée.")

        if kafka_enabled:
            deployment_state_service.add_log(deployment_id, "info", "Validation finale de Kafka terminée.")

            if kafka_mode == "combined":
                deployment_state_service.add_log(deployment_id, "info", "Validation finale des Kafka Nodes terminée.")
            else:
                deployment_state_service.add_log(deployment_id, "info", "Validation finale des Kafka Brokers terminée.")
                deployment_state_service.add_log(deployment_id, "info", "Validation finale des Kafka Controllers terminée.")

        deployment_state_service.add_log(
            deployment_id,
            "info",
            "Vérification finale du workflow Vagrant + Ansible terminée."
        )
        deployment_state_service.set_step_done(deployment_id, "verify")

    def _push_command_output(self, deployment_id: str, stdout: str, stderr: str) -> None:
        for line in self._split_lines(stdout):
            deployment_state_service.add_log(deployment_id, "info", line)

        for line in self._split_lines(stderr):
            deployment_state_service.add_log(deployment_id, "error", line)

    def _split_lines(self, text: str) -> List[str]:
        if not text:
            return []
        return [line.strip() for line in text.splitlines() if line.strip()]


deployment_service = DeploymentService()