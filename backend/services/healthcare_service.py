from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from bson import ObjectId

from services.runtime_check_service import runtime_check_service


class HealthcareService:
    def build_page_data(self, db, user_id: str, cluster_id: Optional[str] = None) -> Dict[str, Any]:
        if cluster_id:
            cluster = db.clusters.find_one({
                "_id": ObjectId(cluster_id),
                "userId": user_id
            })
        else:
            cluster = db.clusters.find_one(
                {"userId": user_id},
                sort=[("createdAt", -1)]
            )

        if not cluster:
            raise ValueError("Aucun cluster trouvé pour cet utilisateur.")

        infrastructure = cluster.get("infrastructure", {}) or {}
        services = cluster.get("services", {}) or {}
        platforms = services.get("platforms", {}) or {}
        ssh_data = cluster.get("ssh", {}) or {}

        cluster_name = cluster.get("name") or infrastructure.get("clusterName") or "bigdata-cluster"

        all_vms = infrastructure.get("vms", []) or []
        assignments = services.get("assignments", []) or []

        # IMPORTANT: on ne garde que les VM métier du cluster
        vms = self._assigned_cluster_vms(all_vms, assignments)

        master_vm = self._find_master_vm(vms, assignments, services)
        master_ip = self._get_vm_ip(master_vm)

        can_use_remote_runtime = bool(
            ssh_data.get("ip") and ssh_data.get("user") and ssh_data.get("password")
        )

        vagrant_status_map = (
            runtime_check_service.get_vagrant_status_map(ssh_data, cluster_name)
            if can_use_remote_runtime else {}
        )
        vm_configs = (
            runtime_check_service.get_vm_configs(ssh_data, cluster_name)
            if can_use_remote_runtime else []
        )

        nodes = self._build_nodes(vm_configs, vms, assignments, vagrant_status_map)
        services_table = self._build_services_table(
            vm_configs=vm_configs,
            master_vm_name=str(master_vm.get("name") or "").strip(),
            master_ip=master_ip,
            platforms=platforms,
            services_cfg=services,
            assignments=assignments
        )
        endpoints = self._build_endpoints(services_table)
        metrics = self._build_metrics(nodes, services_table)
        health_cards = self._build_health_cards(platforms, services_table, metrics, nodes)
        diagnostics = self._build_diagnostics(cluster_name, nodes, services_table, platforms, can_use_remote_runtime)

        return {
            "summary": {
                "clusterName": cluster_name,
                "clusterDetected": True,
                "masterHost": master_ip,
                "workerCount": max(0, len(vms) - 1),
                "activeNodes": metrics["nodesUp"],
                "lastRefresh": self._now_human(),
                "monitoringMode": "healthcare",
                "advancedMonitoringEnabled": bool(cluster.get("monitoringAdvanced", {}).get("enabled", False)),
                "deployedServices": self._get_deployed_services_labels(platforms),
                "remoteSshConfigured": can_use_remote_runtime
            },
            "healthCards": health_cards,
            "metrics": metrics,
            "endpoints": endpoints,
            "nodes": nodes,
            "services": services_table,
            "diagnostics": diagnostics
        }

    def _assigned_cluster_vms(
        self,
        all_vms: List[Dict[str, Any]],
        assignments: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        assigned_names = {
            str(item.get("vmName") or "").strip()
            for item in assignments
            if item.get("vmName")
        }

        return [
            vm for vm in all_vms
            if str(vm.get("name") or "").strip() in assigned_names
        ]

    def _find_master_vm(
        self,
        vms: List[Dict[str, Any]],
        assignments: List[Dict[str, Any]],
        services_cfg: Dict[str, Any]
    ) -> Dict[str, Any]:
        hadoop_mode = str(services_cfg.get("hadoopMode") or "standard").strip().lower()

        if hadoop_mode == "ha":
            vm_name = self._find_vm_name_by_role(assignments, "active-namenode")
            if vm_name:
                return self._find_vm_by_name(vms, vm_name)

        for role_name in ["namenode", "spark-master", "resourcemanager"]:
            vm_name = self._find_vm_name_by_role(assignments, role_name)
            if vm_name:
                return self._find_vm_by_name(vms, vm_name)

        if vms:
            return vms[0]

        raise ValueError("Aucune VM métier trouvée dans l’infrastructure.")

    def _find_vm_name_by_role(self, assignments: List[Dict[str, Any]], role_name: str) -> Optional[str]:
        role_name = role_name.strip().lower()
        for item in assignments:
            roles = [str(role).strip().lower() for role in (item.get("roles") or [])]
            if role_name in roles:
                return str(item.get("vmName") or "").strip()
        return None

    def _find_vm_by_name(self, vms: List[Dict[str, Any]], vm_name: str) -> Dict[str, Any]:
        for vm in vms:
            if str(vm.get("name") or "").strip() == vm_name:
                return vm
        return vms[0] if vms else {}

    def _roles_for_vm(self, assignments: List[Dict[str, Any]], vm_name: str) -> List[str]:
        for item in assignments:
            if str(item.get("vmName") or "").strip() == vm_name:
                return [str(role).strip() for role in (item.get("roles") or [])]
        return []

    def _get_vm_ip(self, vm: Dict[str, Any]) -> str:
        return str(
            vm.get("privateIp")
            or vm.get("ipAddress")
            or vm.get("ip")
            or "-"
        ).strip()

    def _build_nodes(
        self,
        vm_configs,
        vms: List[Dict[str, Any]],
        assignments: List[Dict[str, Any]],
        vagrant_status_map: Dict[str, str]
    ) -> List[Dict[str, Any]]:
        rows: List[Dict[str, Any]] = []

        for index, vm in enumerate(vms):
            vm_name = str(vm.get("name") or f"vm-{index + 1}").strip()
            ip = self._get_vm_ip(vm)
            roles = self._roles_for_vm(assignments, vm_name)

            vagrant_state = vagrant_status_map.get(vm_name, "unknown")
            is_running_vm = vagrant_state == "running"

            ssh_ok = False
            cpu_usage = 0
            memory_usage = 0
            disk_usage = 0
            uptime = "-"

            if is_running_vm and vm_configs:
                metrics = runtime_check_service.get_node_metrics(vm_configs, vm_name)
                cpu_usage = int(float(metrics.get("cpuUsage", 0)))
                memory_usage = int(float(metrics.get("memoryUsage", 0)))
                disk_usage = int(float(metrics.get("diskUsage", 0)))
                uptime = metrics.get("uptime", "-")
                ssh_ok = True

            node_status = "ok" if ssh_ok else ("warning" if vagrant_state == "unknown" else "error")

            rows.append({
                "id": vm_name,
                "hostname": vm_name,
                "ip": ip,
                "role": ", ".join(roles) if roles else "-",
                "sshReachable": ssh_ok,
                "cpuUsage": cpu_usage,
                "memoryUsage": memory_usage,
                "diskUsage": disk_usage,
                "uptime": uptime,
                "status": node_status,
                "statusLabel": "OK" if node_status == "ok" else ("Attention" if node_status == "warning" else "Erreur"),
                "statusColor": "green" if node_status == "ok" else ("orange" if node_status == "warning" else "red"),
                "vagrantState": vagrant_state
            })

        return rows

    def _build_services_table(
        self,
        vm_configs,
        master_vm_name: str,
        master_ip: str,
        platforms: Dict[str, bool],
        services_cfg: Dict[str, Any],
        assignments: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        jps_processes = runtime_check_service.get_jps_processes(vm_configs, master_vm_name) if master_vm_name and vm_configs else []

        spark_mode = str(services_cfg.get("sparkMode") or "standalone").strip().lower()
        kafka_mode = str(services_cfg.get("kafkaMode") or "combined").strip().lower()

        rows: List[Dict[str, Any]] = []

        if platforms.get("hadoop"):
            nn_ok = "NameNode" in jps_processes
            rm_ok = "ResourceManager" in jps_processes
            nn_port_ok = runtime_check_service.check_port(master_ip, 9870) if master_ip != "-" else False
            rm_port_ok = runtime_check_service.check_port(master_ip, 8088) if master_ip != "-" else False

            rows.extend([
                self._service_row(
                    "namenode",
                    "NameNode",
                    "Hadoop",
                    True,
                    nn_ok,
                    9870,
                    f"http://{master_ip}:9870",
                    "Processus NameNode détecté" if nn_ok else "NameNode non détecté",
                    self._merge_service_status(nn_ok, nn_port_ok)
                ),
                self._service_row(
                    "resourcemanager",
                    "ResourceManager",
                    "Hadoop",
                    True,
                    rm_ok,
                    8088,
                    f"http://{master_ip}:8088",
                    "Processus ResourceManager détecté" if rm_ok else "ResourceManager non détecté",
                    self._merge_service_status(rm_ok, rm_port_ok)
                ),
                self._service_row(
                    "datanodes",
                    "DataNodes",
                    "Hadoop",
                    True,
                    True,
                    None,
                    None,
                    "Présence attendue sur les workers configurés",
                    "ok"
                ),
                self._service_row(
                    "nodemanagers",
                    "NodeManagers",
                    "Hadoop",
                    True,
                    True,
                    None,
                    None,
                    "Présence attendue sur les workers configurés",
                    "ok"
                )
            ])

        if platforms.get("spark"):
            if spark_mode == "standalone":
                sm_ok = "Master" in jps_processes
                sm_port_ok = runtime_check_service.check_port(master_ip, 8080) if master_ip != "-" else False

                rows.extend([
                    self._service_row(
                        "spark-master",
                        "Spark Master",
                        "Spark",
                        True,
                        sm_ok,
                        8080,
                        f"http://{master_ip}:8080",
                        "Spark standalone détecté" if sm_ok else "Spark Master non détecté",
                        self._merge_service_status(sm_ok, sm_port_ok)
                    ),
                    self._service_row(
                        "spark-workers",
                        "Spark Workers",
                        "Spark",
                        True,
                        True,
                        None,
                        None,
                        "Workers Spark répartis selon les rôles",
                        "ok"
                    )
                ])
            elif spark_mode == "yarn":
                rows.append(
                    self._service_row(
                        "spark-yarn",
                        "Spark on YARN",
                        "Spark",
                        True,
                        True,
                        None,
                        f"http://{master_ip}:8088",
                        "Spark fonctionne sur Hadoop YARN",
                        "ok"
                    )
                )
            elif spark_mode == "ha":
                rows.append(
                    self._service_row(
                        "spark-ha",
                        "Spark on Hadoop HA",
                        "Spark",
                        True,
                        True,
                        None,
                        f"http://{master_ip}:8088",
                        "Spark intégré au cluster Hadoop HA",
                        "ok"
                    )
                )

        if platforms.get("kafka"):
            if kafka_mode == "combined":
                kafka_port_ok = runtime_check_service.check_port(master_ip, 9092) if master_ip != "-" else False
                rows.append(
                    self._service_row(
                        "kafka-combined",
                        "Kafka Nodes",
                        "Kafka",
                        True,
                        kafka_port_ok,
                        9092,
                        f"http://{master_ip}:9092",
                        "Kafka KRaft combiné",
                        "ok" if kafka_port_ok else "warning"
                    )
                )
            else:
                broker_port_ok = runtime_check_service.check_port(master_ip, 9092) if master_ip != "-" else False
                controller_port_ok = runtime_check_service.check_port(master_ip, 9093) if master_ip != "-" else False

                rows.extend([
                    self._service_row(
                        "kafka-brokers",
                        "Kafka Brokers",
                        "Kafka",
                        True,
                        broker_port_ok,
                        9092,
                        f"http://{master_ip}:9092",
                        "Brokers Kafka détectés",
                        "ok" if broker_port_ok else "warning"
                    ),
                    self._service_row(
                        "kafka-controllers",
                        "Kafka Controllers",
                        "Kafka",
                        True,
                        controller_port_ok,
                        9093,
                        None,
                        "Controllers Kafka détectés",
                        "ok" if controller_port_ok else "warning"
                    )
                ])

        return rows

    def _service_row(
        self,
        service_id: str,
        name: str,
        category: str,
        installed: bool,
        running: bool,
        port: Optional[int],
        url: Optional[str],
        message: str,
        status: str
    ) -> Dict[str, Any]:
        return {
            "id": service_id,
            "name": name,
            "category": category,
            "installed": installed,
            "running": running,
            "port": port,
            "url": url,
            "message": message,
            "status": status,
            "statusLabel": "OK" if status == "ok" else ("Attention" if status == "warning" else "Erreur"),
            "statusColor": "green" if status == "ok" else ("orange" if status == "warning" else "red")
        }

    def _merge_service_status(self, process_ok: bool, port_ok: bool) -> str:
        if process_ok and port_ok:
            return "ok"
        if process_ok and not port_ok:
            return "warning"
        return "error"

    def _build_endpoints(self, services_table: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        endpoints = []

        for item in services_table:
            if item.get("url"):
                endpoints.append({
                    "id": item["id"],
                    "name": item["name"],
                    "url": item["url"],
                    "status": item.get("status", "unknown"),
                    "statusLabel": item.get("statusLabel", ""),
                    "statusColor": item.get("statusColor", "red"),
                    "openable": bool(item.get("running"))
                })

        return endpoints

    def _build_metrics(self, nodes: List[Dict[str, Any]], services_table: List[Dict[str, Any]]) -> Dict[str, Any]:
        if nodes:
            average_cpu = int(sum(node["cpuUsage"] for node in nodes) / len(nodes))
            average_memory = int(sum(node["memoryUsage"] for node in nodes) / len(nodes))
            average_disk = int(sum(node["diskUsage"] for node in nodes) / len(nodes))
        else:
            average_cpu = 0
            average_memory = 0
            average_disk = 0

        nodes_up = sum(1 for node in nodes if node["sshReachable"])
        services_running = sum(1 for service in services_table if service["running"])

        return {
            "averageCpu": average_cpu,
            "averageMemory": average_memory,
            "averageDisk": average_disk,
            "nodesUp": nodes_up,
            "servicesRunning": services_running
        }

    def _build_health_cards(
        self,
        platforms: Dict[str, bool],
        services_table: List[Dict[str, Any]],
        metrics: Dict[str, Any],
        nodes: List[Dict[str, Any]]
    ) -> List[Dict[str, Any]]:
        cards = [
            {
                "title": "SSH Cluster",
                "value": f"{metrics['nodesUp']}/{len(nodes)}",
                "subtitle": "Nœuds joignables via SSH",
                "status": "ok" if metrics["nodesUp"] == len(nodes) and len(nodes) > 0 else "warning"
            }
        ]

        if platforms.get("hadoop"):
            hadoop_ok = any(s["category"] == "Hadoop" and s["running"] for s in services_table)
            cards.append({
                "title": "Hadoop",
                "value": "Actif" if hadoop_ok else "Dégradé",
                "subtitle": "HDFS / YARN",
                "status": "ok" if hadoop_ok else "warning"
            })

        if platforms.get("spark"):
            spark_ok = any(s["category"] == "Spark" and s["running"] for s in services_table)
            cards.append({
                "title": "Spark",
                "value": "Actif" if spark_ok else "Dégradé",
                "subtitle": "Moteur Spark",
                "status": "ok" if spark_ok else "warning"
            })

        if platforms.get("kafka"):
            kafka_ok = any(s["category"] == "Kafka" and s["running"] for s in services_table)
            cards.append({
                "title": "Kafka",
                "value": "Actif" if kafka_ok else "Dégradé",
                "subtitle": "Streaming / messaging",
                "status": "ok" if kafka_ok else "warning"
            })

        return cards

    def _build_diagnostics(
        self,
        cluster_name: str,
        nodes: List[Dict[str, Any]],
        services_table: List[Dict[str, Any]],
        platforms: Dict[str, bool],
        remote_runtime_ready: bool
    ) -> List[Dict[str, Any]]:
        diagnostics: List[Dict[str, Any]] = []

        diagnostics.append({
            "level": "success",
            "source": "Infrastructure",
            "message": f"Cluster {cluster_name} détecté avec {len(nodes)} nœud(s) métier.",
            "timestamp": self._now_short()
        })

        if not remote_runtime_ready:
            diagnostics.append({
                "level": "warning",
                "source": "SSH",
                "message": "Les informations SSH du host distant sont incomplètes dans MongoDB. Le Healthcare ne peut pas interroger Vagrant/VM à distance.",
                "timestamp": self._now_short()
            })

        unreachable = [node["hostname"] for node in nodes if not node["sshReachable"]]
        if unreachable:
            diagnostics.append({
                "level": "warning",
                "source": "SSH",
                "message": "Nœuds non joignables : " + ", ".join(unreachable),
                "timestamp": self._now_short()
            })

        for service in services_table:
            if service["status"] == "error":
                diagnostics.append({
                    "level": "error",
                    "source": service["name"],
                    "message": service["message"],
                    "timestamp": self._now_short()
                })
            elif service["status"] == "warning":
                diagnostics.append({
                    "level": "warning",
                    "source": service["name"],
                    "message": service["message"],
                    "timestamp": self._now_short()
                })

        if not diagnostics:
            diagnostics.append({
                "level": "info",
                "source": "Healthcare",
                "message": "Aucun événement notable détecté.",
                "timestamp": self._now_short()
            })

        return diagnostics

    def _get_deployed_services_labels(self, platforms: Dict[str, bool]) -> List[str]:
        labels = []

        if platforms.get("hadoop"):
            labels.append("Hadoop")
        if platforms.get("spark"):
            labels.append("Spark")
        if platforms.get("kafka"):
            labels.append("Kafka")

        return labels

    def _now_human(self) -> str:
        return datetime.now().strftime("%d/%m/%Y %H:%M:%S")

    def _now_short(self) -> str:
        return datetime.now().strftime("%H:%M:%S")


healthcare_service = HealthcareService()