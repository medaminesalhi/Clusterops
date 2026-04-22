from __future__ import annotations

from pathlib import Path
from typing import Any, Dict, List, Tuple

from services.vm_ssh_service import VmSshConfig, vm_ssh_service
from utils.logger import backend_logger


class AnsibleService:
    def __init__(self) -> None:
        self.backend_root = Path(__file__).resolve().parent.parent
        self.local_ansible_root = self.backend_root / "ansible"
        self.remote_ansible_root = "/home/vagrant/cluster-ansible"

    def _normalize_assignments(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        services = payload.get("services") or {}
        assignments = services.get("assignments") or []

        normalized: List[Dict[str, Any]] = []
        for item in assignments:
            vm_name = str(item.get("vmName") or "").strip()
            roles = [
                str(role).strip().lower()
                for role in (item.get("roles") or [])
                if str(role).strip()
            ]
            if vm_name:
                normalized.append({
                    "vmName": vm_name,
                    "roles": roles
                })
        return normalized

    def _normalize_vms(self, payload: Dict[str, Any]) -> List[Dict[str, Any]]:
        infrastructure = payload.get("infrastructure") or {}
        vms = infrastructure.get("vms") or []

        normalized: List[Dict[str, Any]] = []
        for vm in vms:
            vm_name = str(vm.get("name") or "").strip()
            vm_ip = str(
                vm.get("privateIp") or
                vm.get("ipAddress") or
                vm.get("ip") or
                ""
            ).strip()

            if vm_name and vm_ip:
                normalized.append({
                    "name": vm_name,
                    "ip": vm_ip
                })

        return normalized

    def _platforms(self, payload: Dict[str, Any]) -> Dict[str, bool]:
        services = payload.get("services") or {}
        platforms = services.get("platforms") or {}

        return {
            "hadoop": bool(platforms.get("hadoop", False)),
            "spark": bool(platforms.get("spark", False)),
            "kafka": bool(platforms.get("kafka", False)),
        }

    def _find_hadoop_master_name(self, payload: Dict[str, Any]) -> str | None:
        assignments = self._normalize_assignments(payload)
        hadoop_mode = str(
            (payload.get("services") or {}).get("hadoopMode") or "standard"
        ).strip().lower()

        if hadoop_mode == "ha":
            for item in assignments:
                if "active-namenode" in item["roles"]:
                    return item["vmName"]

        for item in assignments:
            if "namenode" in item["roles"]:
                return item["vmName"]

        return None

    def _find_spark_master_name(self, payload: Dict[str, Any]) -> str | None:
        assignments = self._normalize_assignments(payload)
        spark_mode = str(
            (payload.get("services") or {}).get("sparkMode") or "standalone"
        ).strip().lower()

        if spark_mode != "standalone":
            return None

        for item in assignments:
            if "spark-master" in item["roles"]:
                return item["vmName"]

        return None

    def _find_control_master_name(self, payload: Dict[str, Any]) -> str:
        vms = self._normalize_vms(payload)

        hadoop_master = self._find_hadoop_master_name(payload)
        if hadoop_master:
            return hadoop_master

        spark_master = self._find_spark_master_name(payload)
        if spark_master:
            return spark_master

        if vms:
            return vms[0]["name"]

        raise RuntimeError("Impossible d’identifier la VM master de contrôle.")

    def _find_hadoop_worker_names(self, payload: Dict[str, Any]) -> List[str]:
        assignments = self._normalize_assignments(payload)

        workers: List[str] = []
        for item in assignments:
            roles = item["roles"]
            vm_name = item["vmName"]

            if "datanode" in roles or "nodemanager" in roles:
                if vm_name not in workers:
                    workers.append(vm_name)

        return workers

    def _find_spark_worker_names(self, payload: Dict[str, Any]) -> List[str]:
        assignments = self._normalize_assignments(payload)
        spark_mode = str(
            (payload.get("services") or {}).get("sparkMode") or "standalone"
        ).strip().lower()

        if spark_mode != "standalone":
            return []

        workers: List[str] = []
        for item in assignments:
            roles = item["roles"]
            vm_name = item["vmName"]

            if "spark-worker" in roles:
                if vm_name not in workers:
                    workers.append(vm_name)

        return workers

    def _find_kafka_node_names(self, payload: Dict[str, Any]) -> List[str]:
        assignments = self._normalize_assignments(payload)

        nodes: List[str] = []
        for item in assignments:
            vm_name = item["vmName"]
            if "kafka-node" in item["roles"] and vm_name not in nodes:
                nodes.append(vm_name)
        return nodes

    def _find_kafka_broker_names(self, payload: Dict[str, Any]) -> List[str]:
        assignments = self._normalize_assignments(payload)

        brokers: List[str] = []
        for item in assignments:
            vm_name = item["vmName"]
            if "kafka-broker" in item["roles"] and vm_name not in brokers:
                brokers.append(vm_name)
        return brokers

    def _find_kafka_controller_names(self, payload: Dict[str, Any]) -> List[str]:
        assignments = self._normalize_assignments(payload)

        controllers: List[str] = []
        for item in assignments:
            vm_name = item["vmName"]
            if "kafka-controller" in item["roles"] and vm_name not in controllers:
                controllers.append(vm_name)
        return controllers

    def _get_role_flags_for_vm(
        self,
        payload: Dict[str, Any],
        vm_name: str
    ) -> Tuple[bool, bool, bool, bool, bool]:
        assignments = self._normalize_assignments(payload)

        spark_role_master = False
        spark_role_worker = False
        kafka_role_node = False
        kafka_role_broker = False
        kafka_role_controller = False

        for item in assignments:
            if item["vmName"] != vm_name:
                continue

            roles = item["roles"]
            spark_role_master = "spark-master" in roles
            spark_role_worker = "spark-worker" in roles
            kafka_role_node = "kafka-node" in roles
            kafka_role_broker = "kafka-broker" in roles
            kafka_role_controller = "kafka-controller" in roles
            break

        return (
            spark_role_master,
            spark_role_worker,
            kafka_role_node,
            kafka_role_broker,
            kafka_role_controller
        )

    def _build_inventory_host_line(self, payload: Dict[str, Any], vm_name: str, vm_ip: str) -> str:
        (
            spark_role_master,
            spark_role_worker,
            kafka_role_node,
            kafka_role_broker,
            kafka_role_controller
        ) = self._get_role_flags_for_vm(payload, vm_name)

        return (
            f"{vm_name} "
            f"ansible_host={vm_ip} "
            f"ansible_user=vagrant "
            f"ansible_ssh_private_key_file=/home/vagrant/.ssh/id_rsa "
            f"ansible_python_interpreter=/usr/bin/python3 "
            f"spark_role_master={'True' if spark_role_master else 'False'} "
            f"spark_role_worker={'True' if spark_role_worker else 'False'} "
            f"kafka_role_node={'True' if kafka_role_node else 'False'} "
            f"kafka_role_broker={'True' if kafka_role_broker else 'False'} "
            f"kafka_role_controller={'True' if kafka_role_controller else 'False'}"
        )

    def build_inventory_content(self, payload: Dict[str, Any]) -> str:
        vms = self._normalize_vms(payload)
        platforms = self._platforms(payload)

        control_master_name = self._find_control_master_name(payload)
        hadoop_worker_names = self._find_hadoop_worker_names(payload)
        spark_master_name = self._find_spark_master_name(payload)
        spark_worker_names = self._find_spark_worker_names(payload)

        kafka_mode = str((payload.get("services") or {}).get("kafkaMode") or "combined").strip().lower()
        kafka_node_names = self._find_kafka_node_names(payload)
        kafka_broker_names = self._find_kafka_broker_names(payload)
        kafka_controller_names = self._find_kafka_controller_names(payload)

        vm_map = {vm["name"]: vm for vm in vms}

        if control_master_name not in vm_map:
            raise RuntimeError(
                f"La VM master '{control_master_name}' n’existe pas dans l’infrastructure."
            )

        missing_hadoop_workers = [name for name in hadoop_worker_names if name not in vm_map]
        if missing_hadoop_workers:
            raise RuntimeError(
                "Certaines VM workers Hadoop n’existent pas dans l’infrastructure : "
                + ", ".join(missing_hadoop_workers)
            )

        missing_spark_workers = [name for name in spark_worker_names if name not in vm_map]
        if missing_spark_workers:
            raise RuntimeError(
                "Certaines VM workers Spark n’existent pas dans l’infrastructure : "
                + ", ".join(missing_spark_workers)
            )

        if spark_master_name and spark_master_name not in vm_map:
            raise RuntimeError(
                f"La VM Spark master '{spark_master_name}' n’existe pas dans l’infrastructure."
            )

        missing_kafka_nodes = [name for name in kafka_node_names if name not in vm_map]
        if missing_kafka_nodes:
            raise RuntimeError(
                "Certaines VM Kafka nodes n’existent pas dans l’infrastructure : "
                + ", ".join(missing_kafka_nodes)
            )

        missing_kafka_brokers = [name for name in kafka_broker_names if name not in vm_map]
        if missing_kafka_brokers:
            raise RuntimeError(
                "Certaines VM Kafka brokers n’existent pas dans l’infrastructure : "
                + ", ".join(missing_kafka_brokers)
            )

        missing_kafka_controllers = [name for name in kafka_controller_names if name not in vm_map]
        if missing_kafka_controllers:
            raise RuntimeError(
                "Certaines VM Kafka controllers n’existent pas dans l’infrastructure : "
                + ", ".join(missing_kafka_controllers)
            )

        lines: List[str] = []

        lines.append("[masters]")
        lines.append(
            self._build_inventory_host_line(
                payload,
                control_master_name,
                vm_map[control_master_name]["ip"]
            )
        )
        lines.append("")

        lines.append("[workers]")
        if hadoop_worker_names:
            for worker_name in hadoop_worker_names:
                lines.append(
                    self._build_inventory_host_line(
                        payload,
                        worker_name,
                        vm_map[worker_name]["ip"]
                    )
                )
        else:
            lines.append("# aucun worker Hadoop détecté")
        lines.append("")

        lines.append("[hadoop_cluster:children]")
        lines.append("masters")
        lines.append("workers")
        lines.append("")

        spark_mode = str((payload.get("services") or {}).get("sparkMode") or "standalone").strip().lower()
        if platforms["spark"]:
            if spark_mode == "yarn":
                lines.append("[spark_cluster:children]")
                lines.append("masters")
                lines.append("workers")
                lines.append("")
            else:
                lines.append("[spark_master]")
                if spark_master_name:
                    lines.append(
                        self._build_inventory_host_line(
                            payload,
                            spark_master_name,
                            vm_map[spark_master_name]["ip"]
                        )
                    )
                else:
                    lines.append("# aucun spark master dédié")
                lines.append("")

                lines.append("[spark_workers]")
                if spark_worker_names:
                    for worker_name in spark_worker_names:
                        lines.append(
                            self._build_inventory_host_line(
                                payload,
                                worker_name,
                                vm_map[worker_name]["ip"]
                            )
                        )
                else:
                    lines.append("# aucun spark worker dédié")
                lines.append("")

                lines.append("[spark_cluster:children]")
                lines.append("spark_master")
                lines.append("spark_workers")
                lines.append("")

        if platforms["kafka"]:
            if kafka_mode == "combined":
                lines.append("[kafka_nodes]")
                if kafka_node_names:
                    for node_name in kafka_node_names:
                        lines.append(
                            self._build_inventory_host_line(
                                payload,
                                node_name,
                                vm_map[node_name]["ip"]
                            )
                        )
                else:
                    lines.append("# aucun kafka node détecté")
                lines.append("")

                lines.append("[kafka_cluster:children]")
                lines.append("kafka_nodes")
                lines.append("")
            else:
                lines.append("[kafka_brokers]")
                if kafka_broker_names:
                    for broker_name in kafka_broker_names:
                        lines.append(
                            self._build_inventory_host_line(
                                payload,
                                broker_name,
                                vm_map[broker_name]["ip"]
                            )
                        )
                else:
                    lines.append("# aucun kafka broker détecté")
                lines.append("")

                lines.append("[kafka_controllers]")
                if kafka_controller_names:
                    for controller_name in kafka_controller_names:
                        lines.append(
                            self._build_inventory_host_line(
                                payload,
                                controller_name,
                                vm_map[controller_name]["ip"]
                            )
                        )
                else:
                    lines.append("# aucun kafka controller détecté")
                lines.append("")

                lines.append("[kafka_cluster:children]")
                lines.append("kafka_brokers")
                lines.append("kafka_controllers")
                lines.append("")

        return "\n".join(lines)

    def build_all_yml_content(self, payload: Dict[str, Any]) -> str:
        infrastructure = payload.get("infrastructure") or {}
        services = payload.get("services") or {}

        cluster_name = str(infrastructure.get("clusterName") or "bigdata-cluster").strip()
        hadoop_mode = str(services.get("hadoopMode") or "standard").strip().lower()
        spark_mode = str(services.get("sparkMode") or "standalone").strip().lower()
        kafka_mode = str(services.get("kafkaMode") or "combined").strip().lower()

        platforms = self._platforms(payload)

        hadoop_master_name = self._find_hadoop_master_name(payload)
        control_master_name = self._find_control_master_name(payload)
        spark_master_name = self._find_spark_master_name(payload)

        hadoop_worker_names = self._find_hadoop_worker_names(payload)
        spark_worker_names = self._find_spark_worker_names(payload)

        kafka_node_names = self._find_kafka_node_names(payload)
        kafka_broker_names = self._find_kafka_broker_names(payload)
        kafka_controller_names = self._find_kafka_controller_names(payload)

        namenode_host = hadoop_master_name or control_master_name
        resourcemanager_host = hadoop_master_name or control_master_name
        spark_master_host = spark_master_name or control_master_name

        hdfs_replication = min(3, max(1, len(hadoop_worker_names))) if hadoop_worker_names else 1

        hadoop_workers_yaml = (
            "\n".join([f"  - {worker}" for worker in hadoop_worker_names])
            if hadoop_worker_names else
            "  []"
        )

        spark_workers_yaml = (
            "\n".join([f"  - {worker}" for worker in spark_worker_names])
            if spark_worker_names else
            "  []"
        )

        kafka_nodes_yaml = (
            "\n".join([f"  - {node}" for node in kafka_node_names])
            if kafka_node_names else
            "  []"
        )

        kafka_brokers_yaml = (
            "\n".join([f"  - {broker}" for broker in kafka_broker_names])
            if kafka_broker_names else
            "  []"
        )

        kafka_controllers_yaml = (
            "\n".join([f"  - {controller}" for controller in kafka_controller_names])
            if kafka_controller_names else
            "  []"
        )

        kafka_kraft_nodes = kafka_node_names if kafka_mode == "combined" else kafka_controller_names
        kafka_controller_quorum_voters = ",".join(
            [f"{index + 1}@{node}:9093" for index, node in enumerate(kafka_kraft_nodes)]
        )

        return f"""platforms:
  hadoop: {'true' if platforms['hadoop'] else 'false'}
  spark: {'true' if platforms['spark'] else 'false'}
  kafka: {'true' if platforms['kafka'] else 'false'}

cluster_name: {cluster_name}

java_package: openjdk-11-jdk
java_home: /usr/lib/jvm/java-11-openjdk-amd64

hadoop_version: 3.4.3
hadoop_archive_name: "hadoop-{{{{ hadoop_version }}}}.tar.gz"
hadoop_dir_name: "hadoop-{{{{ hadoop_version }}}}"
hadoop_download_url: "https://archive.apache.org/dist/hadoop/common/{{{{ hadoop_dir_name }}}}/{{{{ hadoop_archive_name }}}}"

hadoop_local_archive: "/home/vagrant/cluster-ansible/files/{{{{ hadoop_archive_name }}}}"
hadoop_master_archive_path: "/tmp/hadoop-dist/{{{{ hadoop_archive_name }}}}"

hadoop_install_dir: /opt
hadoop_target_dir: "{{{{ hadoop_install_dir }}}}/{{{{ hadoop_dir_name }}}}"
hadoop_home: /opt/hadoop
hadoop_conf_dir: "{{{{ hadoop_home }}}}/etc/hadoop"

hdfs_namenode_dir: /var/lib/hadoop/hdfs/namenode
hdfs_datanode_dir: /var/lib/hadoop/hdfs/datanode

namenode_host: {namenode_host}
resourcemanager_host: {resourcemanager_host}

hadoop_mode: {hadoop_mode}
hdfs_replication: {hdfs_replication}

workers:
{hadoop_workers_yaml}

mapreduce_framework_name: yarn
yarn_nodemanager_aux_services: mapreduce_shuffle

spark_mode: {spark_mode}
spark_archive_name: "spark-3.5.8-bin-hadoop3.tgz"
spark_extract_dir_name: "spark-3.5.8-bin-hadoop3"
spark_local_archive: "/home/vagrant/cluster-ansible/files/spark-3.5.8-bin-hadoop3.tgz"
spark_install_root: /opt
spark_install_dir: "/opt/spark-3.5.8-bin-hadoop3"
spark_home: /opt/spark

spark_user: vagrant
spark_group: vagrant

spark_master_host: {spark_master_host}
spark_master_port: 7077
spark_master_webui_port: 8080

spark_worker_memory: 1g
spark_worker_cores: 1
spark_worker_webui_port: 8081

spark_log_dir: "{{{{ spark_home }}}}/logs"
spark_work_dir: "{{{{ spark_home }}}}/work"
spark_events_dir: "{{{{ spark_home }}}}/events"

spark_eventlog_enabled: true
spark_eventlog_dir: "file://{{{{ spark_events_dir }}}}"

spark_workers:
{spark_workers_yaml}

kafka_mode: {kafka_mode}
kafka_version: 3.9.2
kafka_scala_version: 2.13
kafka_archive_name: "kafka_{{{{ kafka_scala_version }}}}-{{{{ kafka_version }}}}.tgz"
kafka_dir_name: "kafka_{{{{ kafka_scala_version }}}}-{{{{ kafka_version }}}}"
kafka_download_url: "https://archive.apache.org/dist/kafka/{{{{ kafka_version }}}}/{{{{ kafka_archive_name }}}}"

kafka_local_archive: "/home/vagrant/cluster-ansible/files/{{{{ kafka_archive_name }}}}"
kafka_install_root: /opt
kafka_install_dir: "/opt/{{{{ kafka_dir_name }}}}"
kafka_home: /opt/kafka

kafka_user: vagrant
kafka_group: vagrant

kafka_data_dir: /var/lib/kafka
kafka_log_dir: "{{{{ kafka_home }}}}/logs"

kafka_broker_port: 9092
kafka_controller_port: 9093

kafka_nodes:
{kafka_nodes_yaml}

kafka_brokers:
{kafka_brokers_yaml}

kafka_controllers:
{kafka_controllers_yaml}

kafka_controller_quorum_voters: "{kafka_controller_quorum_voters}"
"""

    def upload_ansible_project(
        self,
        master_config: VmSshConfig,
        payload: Dict[str, Any],
        deployment_id: str
    ) -> Tuple[str, str]:
        inventory_content = self.build_inventory_content(payload)
        all_yml_content = self.build_all_yml_content(payload)

        if not self.local_ansible_root.exists():
            raise RuntimeError(f"Dossier ansible local introuvable: {self.local_ansible_root}")

        vm_ssh_service.run_command(
            master_config,
            f"rm -rf {self.remote_ansible_root} && mkdir -p {self.remote_ansible_root}",
            timeout=60
        )

        vm_ssh_service.upload_directory(
            master_config,
            str(self.local_ansible_root),
            self.remote_ansible_root,
            timeout=180
        )

        vm_ssh_service.upload_text(
            master_config,
            f"{self.remote_ansible_root}/inventory/hosts.ini",
            inventory_content,
            timeout=60
        )

        vm_ssh_service.run_command(
            master_config,
            f"mkdir -p {self.remote_ansible_root}/inventory/group_vars",
            timeout=60
        )

        vm_ssh_service.upload_text(
            master_config,
            f"{self.remote_ansible_root}/inventory/group_vars/all.yml",
            all_yml_content,
            timeout=60
        )

        backend_logger.log_trace(
            category="ANSIBLE_FILES_MASTER",
            command=f"upload ansible project to {self.remote_ansible_root}",
            target=master_config.vm_name,
            deployment_id=deployment_id,
            status="OK",
            stdout=inventory_content + "\n\n--- all.yml ---\n" + all_yml_content
        )

        return inventory_content, all_yml_content

    def prepare_master_ssh_access(
        self,
        master_config: VmSshConfig,
        vm_ssh_configs: List[VmSshConfig],
        deployment_id: str
    ) -> None:
        create_key_cmd = r'''
mkdir -p ~/.ssh &&
chmod 700 ~/.ssh &&
if [ ! -f ~/.ssh/id_rsa ]; then
  ssh-keygen -t rsa -b 4096 -N "" -f ~/.ssh/id_rsa
fi &&
cat ~/.ssh/id_rsa.pub
'''
        pub_out, pub_err, pub_code = vm_ssh_service.run_command(master_config, create_key_cmd, timeout=120)

        backend_logger.log_trace(
            category="MASTER_SSH_KEYGEN",
            command=create_key_cmd,
            target=master_config.vm_name,
            deployment_id=deployment_id,
            status="OK" if pub_code == 0 else "ERROR",
            stdout=pub_out,
            stderr=pub_err
        )

        if pub_code != 0:
            raise RuntimeError("Impossible de générer ou lire la clé SSH dans master.")

        public_key = ""
        for line in pub_out.splitlines():
            if line.strip().startswith("ssh-rsa") or line.strip().startswith("ssh-ed25519"):
                public_key = line.strip()
                break

        if not public_key:
            raise RuntimeError("Clé publique SSH introuvable dans la sortie de master.")

        for vm_cfg in vm_ssh_configs:
            append_key_cmd = f"""
mkdir -p ~/.ssh &&
chmod 700 ~/.ssh &&
touch ~/.ssh/authorized_keys &&
chmod 600 ~/.ssh/authorized_keys &&
grep -qxF '{public_key}' ~/.ssh/authorized_keys || echo '{public_key}' >> ~/.ssh/authorized_keys
"""
            out, err, code = vm_ssh_service.run_command(vm_cfg, append_key_cmd, timeout=60)

            backend_logger.log_trace(
                category="MASTER_SSH_TRUST",
                command=append_key_cmd,
                target=vm_cfg.vm_name,
                deployment_id=deployment_id,
                status="OK" if code == 0 else "ERROR",
                stdout=out,
                stderr=err
            )

            if code != 0:
                raise RuntimeError(f"Impossible d'ajouter la clé publique master sur {vm_cfg.vm_name}.")

    def bootstrap_ansible_in_master(self, master_config: VmSshConfig, deployment_id: str):
        command = r"""
export DEBIAN_FRONTEND=noninteractive &&
sudo apt-get update -y &&
sudo apt-get install -y software-properties-common python3 python3-pip sshpass rsync &&
python3 -m pip install --user ansible &&
mkdir -p ~/.local/bin &&
export PATH=$PATH:$HOME/.local/bin &&
~/.local/bin/ansible-playbook --version
"""
        out, err, code = vm_ssh_service.run_command(master_config, command, timeout=1800)

        backend_logger.log_trace(
            category="BOOTSTRAP_ANSIBLE_MASTER",
            command=command,
            target=master_config.vm_name,
            deployment_id=deployment_id,
            status="OK" if code == 0 else "ERROR",
            stdout=out,
            stderr=err
        )

        return out, err, code

    def run_site_playbook_in_master(self, master_config: VmSshConfig, deployment_id: str):
        command = f"""
cd {self.remote_ansible_root} &&
export DEBIAN_FRONTEND=noninteractive &&
export PATH=$PATH:$HOME/.local/bin &&
export ANSIBLE_CONFIG={self.remote_ansible_root}/ansible.cfg &&
~/.local/bin/ansible-playbook -i inventory/hosts.ini playbooks/site.yml
"""
        out, err, code = vm_ssh_service.run_command(master_config, command, timeout=3600)

        backend_logger.log_trace(
            category="ANSIBLE_SITE_MASTER",
            command=command,
            target=master_config.vm_name,
            deployment_id=deployment_id,
            status="OK" if code == 0 else "ERROR",
            stdout=out,
            stderr=err
        )

        return out, err, code


ansible_service = AnsibleService()