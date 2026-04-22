from __future__ import annotations

from typing import Any


def _safe_get(obj: dict | None, key: str, default=None):
    if not isinstance(obj, dict):
        return default
    return obj.get(key, default)


def _normalize_role(value: Any) -> str:
    return str(value or "").strip().lower()


def _normalize_vm_name(value: Any) -> str:
    return str(value or "").strip()


def _get_vm_names(vms: list[dict[str, Any]]) -> list[str]:
    names: list[str] = []
    for vm in vms:
        name = _normalize_vm_name(vm.get("name"))
        if name and name not in names:
            names.append(name)
    return names


def _get_names_by_role(assignments: list[dict[str, Any]], role: str) -> list[str]:
    result: list[str] = []
    for item in assignments:
        vm_name = _normalize_vm_name(item.get("vmName"))
        roles = item.get("roles") or []
        normalized_roles = [_normalize_role(r) for r in roles]

        if vm_name and role in normalized_roles and vm_name not in result:
            result.append(vm_name)

    return result


def validate_final_configuration(payload: dict) -> dict:
    ssh = payload.get("ssh") or {}
    host = payload.get("host") or {}
    infra = payload.get("infrastructure") or {}
    services = payload.get("services") or {}

    errors: list[str] = []
    warnings: list[str] = []
    validation_items: list[dict[str, Any]] = []

    # -------------------------
    # SSH
    # -------------------------
    ssh_status = _safe_get(ssh, "lastStatus")
    ssh_ip = _safe_get(ssh, "ip", "")
    ssh_user = _safe_get(ssh, "user", "")

    if ssh_status != "ok":
        errors.append("La connexion SSH n’est pas validée.")
        validation_items.append({
            "label": "Connexion SSH",
            "level": "error",
            "message": "La connexion SSH doit être validée avant le déploiement.",
            "route": "/app/ssh"
        })
    else:
        validation_items.append({
            "label": "Connexion SSH",
            "level": "ok",
            "message": f"Connexion SSH validée vers {ssh_ip} avec l’utilisateur {ssh_user}.",
            "route": "/app/ssh"
        })

    # -------------------------
    # Host check
    # -------------------------
    host_status = _safe_get(host, "status")
    vagrant_ok = _safe_get(host, "vagrantOk")
    virtualbox_ok = _safe_get(host, "virtualBoxOk")
    host_cpu = _safe_get(host, "cpuCores")
    host_ram_free = _safe_get(host, "ramFreeGb")
    host_disk_free = _safe_get(host, "diskFreeGb")

    if host_status not in ("ok", "warning"):
        errors.append("La machine hôte n’est pas validée.")
        validation_items.append({
            "label": "Vérification hôte",
            "level": "error",
            "message": "La machine hôte doit être vérifiée avant le déploiement.",
            "route": "/app/host-check"
        })
    else:
        level = "warning" if host_status == "warning" else "ok"
        msg = (
            "La machine hôte est partiellement valide avec avertissements."
            if host_status == "warning"
            else "La machine hôte est validée."
        )
        validation_items.append({
            "label": "Vérification hôte",
            "level": level,
            "message": msg,
            "route": "/app/host-check"
        })

    if vagrant_ok is False:
        errors.append("Vagrant n’est pas disponible sur la machine hôte.")

    if virtualbox_ok is False:
        errors.append("VirtualBox n’est pas disponible sur la machine hôte.")

    # -------------------------
    # Infrastructure
    # -------------------------
    cluster_name = _safe_get(infra, "clusterName", "")
    network_mode = _safe_get(infra, "networkMode", "")
    box = _safe_get(infra, "box", "")
    vms = _safe_get(infra, "vms", [])

    if not isinstance(vms, list):
        vms = []

    vm_count = len(vms)
    total_cpu = sum(int(vm.get("cpu", 0) or 0) for vm in vms)
    total_ram_mb = sum(int(vm.get("ram", 0) or 0) for vm in vms)
    total_disk_gb = sum(int(vm.get("disk", 0) or 0) for vm in vms)
    total_ram_gb = round(total_ram_mb / 1024, 2)

    if not cluster_name:
        errors.append("Le nom du cluster est obligatoire.")

    if network_mode != "nat-private":
        warnings.append("Le mode réseau recommandé est NAT + Private Network.")

    if not box:
        errors.append("La box Vagrant est obligatoire.")

    if vm_count < 2:
        errors.append("Au minimum 2 VM sont requises pour un cluster.")
        validation_items.append({
            "label": "Nombre de VM",
            "level": "error",
            "message": "Au minimum 2 VM sont requises.",
            "route": "/app/infrastructure"
        })
    else:
        validation_items.append({
            "label": "Nombre de VM",
            "level": "ok",
            "message": f"{vm_count} VM définies.",
            "route": "/app/infrastructure"
        })

    names = [str(vm.get("name", "")).strip().lower() for vm in vms if str(vm.get("name", "")).strip()]
    ips = [str(vm.get("privateIp", "")).strip() for vm in vms if str(vm.get("privateIp", "")).strip()]

    if len(names) != vm_count or len(set(names)) != len(names):
        errors.append("Les noms des VM doivent être uniques et non vides.")
        validation_items.append({
            "label": "Noms des VM",
            "level": "error",
            "message": "Les noms des VM doivent être uniques et non vides.",
            "route": "/app/infrastructure"
        })
    else:
        validation_items.append({
            "label": "Noms des VM",
            "level": "ok",
            "message": "Tous les noms des VM sont valides.",
            "route": "/app/infrastructure"
        })

    if len(ips) != vm_count or len(set(ips)) != len(ips):
        errors.append("Les adresses IP privées doivent être uniques et non vides.")
        validation_items.append({
            "label": "IP privées",
            "level": "error",
            "message": "Les IP privées doivent être uniques et non vides.",
            "route": "/app/infrastructure"
        })
    else:
        validation_items.append({
            "label": "IP privées",
            "level": "ok",
            "message": "Toutes les IP privées sont valides.",
            "route": "/app/infrastructure"
        })

    if isinstance(host_cpu, (int, float)):
        if total_cpu > host_cpu:
            errors.append(f"CPU insuffisant : {total_cpu} demandés / {host_cpu} disponibles.")
            validation_items.append({
                "label": "Budget CPU",
                "level": "error",
                "message": f"{total_cpu} demandés / {host_cpu} disponibles.",
                "route": "/app/infrastructure"
            })
        elif host_cpu and total_cpu / host_cpu >= 0.85:
            warnings.append(f"CPU proche de la limite : {total_cpu}/{host_cpu}.")
            validation_items.append({
                "label": "Budget CPU",
                "level": "warning",
                "message": f"{total_cpu} demandés / {host_cpu} disponibles.",
                "route": "/app/infrastructure"
            })
        else:
            validation_items.append({
                "label": "Budget CPU",
                "level": "ok",
                "message": f"{total_cpu} demandés / {host_cpu} disponibles.",
                "route": "/app/infrastructure"
            })
    else:
        validation_items.append({
            "label": "Budget CPU",
            "level": "warning",
            "message": "CPU hôte indisponible.",
            "route": "/app/infrastructure"
        })

    if isinstance(host_ram_free, (int, float)):
        if total_ram_gb > host_ram_free:
            errors.append(f"RAM insuffisante : {total_ram_gb} GB demandés / {host_ram_free} GB libres.")
            validation_items.append({
                "label": "Budget RAM",
                "level": "error",
                "message": f"{total_ram_gb} GB demandés / {host_ram_free} GB libres.",
                "route": "/app/infrastructure"
            })
        elif host_ram_free and total_ram_gb / host_ram_free >= 0.85:
            warnings.append(f"RAM proche de la limite : {total_ram_gb}/{host_ram_free}.")
            validation_items.append({
                "label": "Budget RAM",
                "level": "warning",
                "message": f"{total_ram_gb} GB demandés / {host_ram_free} GB libres.",
                "route": "/app/infrastructure"
            })
        else:
            validation_items.append({
                "label": "Budget RAM",
                "level": "ok",
                "message": f"{total_ram_gb} GB demandés / {host_ram_free} GB libres.",
                "route": "/app/infrastructure"
            })
    else:
        validation_items.append({
            "label": "Budget RAM",
            "level": "warning",
            "message": "RAM hôte indisponible.",
            "route": "/app/infrastructure"
        })

    if isinstance(host_disk_free, (int, float)):
        if total_disk_gb > host_disk_free:
            errors.append(f"Disque insuffisant : {total_disk_gb} GB demandés / {host_disk_free} GB libres.")
            validation_items.append({
                "label": "Budget disque",
                "level": "error",
                "message": f"{total_disk_gb} GB demandés / {host_disk_free} GB libres.",
                "route": "/app/infrastructure"
            })
        elif host_disk_free and total_disk_gb / host_disk_free >= 0.85:
            warnings.append(f"Disque proche de la limite : {total_disk_gb}/{host_disk_free}.")
            validation_items.append({
                "label": "Budget disque",
                "level": "warning",
                "message": f"{total_disk_gb} GB demandés / {host_disk_free} GB libres.",
                "route": "/app/infrastructure"
            })
        else:
            validation_items.append({
                "label": "Budget disque",
                "level": "ok",
                "message": f"{total_disk_gb} GB demandés / {host_disk_free} GB libres.",
                "route": "/app/infrastructure"
            })
    else:
        validation_items.append({
            "label": "Budget disque",
            "level": "warning",
            "message": "Disque hôte indisponible.",
            "route": "/app/infrastructure"
        })

    # -------------------------
    # Services
    # -------------------------
    hadoop_mode = str(_safe_get(services, "hadoopMode", "standard") or "standard").strip().lower()
    spark_mode = str(_safe_get(services, "sparkMode", "standalone") or "standalone").strip().lower()
    kafka_mode = str(_safe_get(services, "kafkaMode", "combined") or "combined").strip().lower()
    assignments = _safe_get(services, "assignments", [])

    if not isinstance(assignments, list):
        assignments = []

    vm_names = _get_vm_names(vms)

    normalized_assignments: list[dict[str, Any]] = []
    for item in assignments:
        vm_name = _normalize_vm_name(item.get("vmName"))
        roles_raw = item.get("roles") or []
        roles: list[str] = []

        for role in roles_raw:
            r = _normalize_role(role)
            if r and r not in roles:
                roles.append(r)

        if vm_name:
            normalized_assignments.append({
                "vmName": vm_name,
                "roles": roles
            })

    final_assignments: list[dict[str, Any]] = []
    for vm_name in vm_names:
        existing = next((a for a in normalized_assignments if a["vmName"] == vm_name), None)
        final_assignments.append(existing if existing else {"vmName": vm_name, "roles": []})

    def count_role(role: str) -> int:
        return len(_get_names_by_role(final_assignments, role))

    # Hadoop enabled?
    hadoop_enabled = any(
        count_role(role) > 0 for role in [
            "namenode",
            "active-namenode",
            "standby-namenode",
            "journalnode",
            "datanode",
            "resourcemanager",
            "nodemanager",
        ]
    )

    # Spark enabled?
    spark_enabled = spark_mode in {"yarn", "ha"} or any(
        count_role(role) > 0 for role in ["spark-master", "spark-worker"]
    )

    # Kafka enabled?
    kafka_enabled = any(
        count_role(role) > 0 for role in [
            "kafka-node",
            "kafka-broker",
            "kafka-controller",
        ]
    )

    if not hadoop_enabled and not spark_enabled and not kafka_enabled:
        errors.append("Aucune plateforme Big Data n’a été configurée.")
        validation_items.append({
            "label": "Services",
            "level": "error",
            "message": "Aucune plateforme Big Data n’a été configurée.",
            "route": "/app/services"
        })

    # Hadoop validation
    if hadoop_enabled:
        if hadoop_mode == "ha":
            active_count = count_role("active-namenode")
            standby_count = count_role("standby-namenode")
            journal_count = count_role("journalnode")
            data_count = count_role("datanode")
            rm_count = count_role("resourcemanager")
            nm_count = count_role("nodemanager")

            active_vms = _get_names_by_role(final_assignments, "active-namenode")
            standby_vms = _get_names_by_role(final_assignments, "standby-namenode")
            separate_ok = (
                len(active_vms) == 1 and
                len(standby_vms) == 1 and
                active_vms[0] != standby_vms[0]
            )

            validation_items.append({
                "label": "Hadoop HA - NameNodes",
                "level": "ok" if active_count == 1 and standby_count == 1 else "error",
                "message": (
                    "Active et Standby NameNode définis."
                    if active_count == 1 and standby_count == 1
                    else "Le mode HA exige 1 Active NameNode et 1 Standby NameNode."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Hadoop HA - séparation des masters",
                "level": "ok" if separate_ok else "error",
                "message": (
                    "Les deux NameNodes sont sur des VM différentes."
                    if separate_ok
                    else "Les NameNodes HA doivent être sur deux VM différentes."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Hadoop HA - JournalNodes",
                "level": "ok" if journal_count >= 3 else "error",
                "message": (
                    f"{journal_count} JournalNode(s) définis."
                    if journal_count >= 3
                    else "Au moins 3 JournalNodes sont requis."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Hadoop HA - DataNodes",
                "level": "ok" if data_count >= 1 else "error",
                "message": (
                    f"{data_count} DataNode(s) définis."
                    if data_count >= 1
                    else "Au moins 1 DataNode est requis."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Hadoop HA - ResourceManager",
                "level": "ok" if rm_count == 1 else "error",
                "message": (
                    "ResourceManager correctement défini."
                    if rm_count == 1
                    else "Le mode HA V1 exige exactement 1 ResourceManager."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Hadoop HA - NodeManagers",
                "level": "ok" if nm_count >= 1 else "error",
                "message": (
                    f"{nm_count} NodeManager(s) définis."
                    if nm_count >= 1
                    else "Au moins 1 NodeManager est requis."
                ),
                "route": "/app/services"
            })

            if not (
                active_count == 1 and
                standby_count == 1 and
                separate_ok and
                journal_count >= 3 and
                data_count >= 1 and
                rm_count == 1 and
                nm_count >= 1
            ):
                errors.append("La topologie Hadoop HA est invalide.")

        else:
            nn_count = count_role("namenode")
            data_count = count_role("datanode")
            rm_count = count_role("resourcemanager")
            nm_count = count_role("nodemanager")

            validation_items.append({
                "label": "Hadoop Standard - NameNode",
                "level": "ok" if nn_count == 1 else "error",
                "message": (
                    "NameNode correctement défini."
                    if nn_count == 1
                    else "Le mode standard exige exactement 1 NameNode."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Hadoop Standard - DataNodes",
                "level": "ok" if data_count >= 1 else "error",
                "message": (
                    f"{data_count} DataNode(s) définis."
                    if data_count >= 1
                    else "Au moins 1 DataNode est requis."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Hadoop Standard - ResourceManager",
                "level": "ok" if rm_count == 1 else "error",
                "message": (
                    "ResourceManager correctement défini."
                    if rm_count == 1
                    else "Le mode standard exige exactement 1 ResourceManager."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Hadoop Standard - NodeManagers",
                "level": "ok" if nm_count >= 1 else "error",
                "message": (
                    f"{nm_count} NodeManager(s) définis."
                    if nm_count >= 1
                    else "Au moins 1 NodeManager est requis."
                ),
                "route": "/app/services"
            })

            nn_vms = _get_names_by_role(final_assignments, "namenode")
            rm_vms = _get_names_by_role(final_assignments, "resourcemanager")
            if len(nn_vms) == 1 and len(rm_vms) == 1 and nn_vms[0] == rm_vms[0]:
                warnings.append("Le NameNode et le ResourceManager sont placés sur la même VM.")

            if not (nn_count == 1 and data_count >= 1 and rm_count == 1 and nm_count >= 1):
                errors.append("La topologie Hadoop Standard est invalide.")

    # Spark validation
    if spark_enabled:
        if spark_mode == "standalone":
            master_count = count_role("spark-master")
            worker_count = count_role("spark-worker")

            validation_items.append({
                "label": "Spark Standalone - Master",
                "level": "ok" if master_count == 1 else "error",
                "message": (
                    "Spark Master correctement défini."
                    if master_count == 1
                    else "Spark Standalone exige exactement 1 Spark Master."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Spark Standalone - Workers",
                "level": "ok" if worker_count >= 1 else "error",
                "message": (
                    f"{worker_count} Spark Worker(s) définis."
                    if worker_count >= 1
                    else "Au moins 1 Spark Worker est requis."
                ),
                "route": "/app/services"
            })

            if not (master_count == 1 and worker_count >= 1):
                errors.append("La topologie Spark Standalone est invalide.")

        elif spark_mode == "yarn":
            rm_count = count_role("resourcemanager")
            nm_count = count_role("nodemanager")

            validation_items.append({
                "label": "Spark on YARN - Hadoop requis",
                "level": "ok" if hadoop_enabled else "error",
                "message": (
                    "Hadoop activé pour supporter Spark on YARN."
                    if hadoop_enabled
                    else "Spark on YARN nécessite Hadoop activé."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Spark on YARN - ResourceManager",
                "level": "ok" if rm_count >= 1 else "error",
                "message": (
                    f"{rm_count} ResourceManager défini(s)."
                    if rm_count >= 1
                    else "Au moins 1 ResourceManager est requis pour Spark on YARN."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Spark on YARN - NodeManagers",
                "level": "ok" if nm_count >= 1 else "error",
                "message": (
                    f"{nm_count} NodeManager(s) définis."
                    if nm_count >= 1
                    else "Au moins 1 NodeManager est requis pour Spark on YARN."
                ),
                "route": "/app/services"
            })

            if not hadoop_enabled or rm_count < 1 or nm_count < 1:
                errors.append("La topologie Spark on YARN est invalide.")

        elif spark_mode == "ha":
            active_count = count_role("active-namenode")
            standby_count = count_role("standby-namenode")
            journal_count = count_role("journalnode")
            rm_count = count_role("resourcemanager")
            nm_count = count_role("nodemanager")

            validation_items.append({
                "label": "Spark on Hadoop HA - mode Hadoop",
                "level": "ok" if hadoop_mode == "ha" else "error",
                "message": (
                    "Hadoop HA correctement activé."
                    if hadoop_mode == "ha"
                    else "Spark sur Hadoop HA nécessite Hadoop en mode HA."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Spark on Hadoop HA - NameNodes",
                "level": "ok" if active_count == 1 and standby_count == 1 else "error",
                "message": (
                    "Active et Standby NameNode définis."
                    if active_count == 1 and standby_count == 1
                    else "Spark sur Hadoop HA exige 1 Active NameNode et 1 Standby NameNode."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Spark on Hadoop HA - JournalNodes",
                "level": "ok" if journal_count >= 3 else "error",
                "message": (
                    f"{journal_count} JournalNode(s) définis."
                    if journal_count >= 3
                    else "Au moins 3 JournalNodes sont requis."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Spark on Hadoop HA - ResourceManager",
                "level": "ok" if rm_count >= 1 else "error",
                "message": (
                    f"{rm_count} ResourceManager défini(s)."
                    if rm_count >= 1
                    else "Au moins 1 ResourceManager est requis."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Spark on Hadoop HA - NodeManagers",
                "level": "ok" if nm_count >= 1 else "error",
                "message": (
                    f"{nm_count} NodeManager(s) définis."
                    if nm_count >= 1
                    else "Au moins 1 NodeManager est requis."
                ),
                "route": "/app/services"
            })

            if not (
                hadoop_mode == "ha" and
                active_count == 1 and
                standby_count == 1 and
                journal_count >= 3 and
                rm_count >= 1 and
                nm_count >= 1
            ):
                errors.append("La topologie Spark sur Hadoop HA est invalide.")

    # Kafka validation
    if kafka_enabled:
        if kafka_mode == "combined":
            node_count = count_role("kafka-node")

            validation_items.append({
                "label": "Kafka combiné - Nodes",
                "level": "ok" if node_count >= 1 else "error",
                "message": (
                    f"{node_count} Kafka Node(s) définis."
                    if node_count >= 1
                    else "Au moins 1 Kafka Node est requis."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Kafka combiné - recommandation",
                "level": "ok" if node_count >= 3 else "warning",
                "message": (
                    "3 nœuds Kafka ou plus définis."
                    if node_count >= 3
                    else "3 nœuds Kafka sont recommandés pour un quorum KRaft plus robuste."
                ),
                "route": "/app/services"
            })

            if node_count < 1:
                errors.append("La topologie Kafka combinée est invalide.")
            elif node_count < 3:
                warnings.append("Kafka combiné : 3 nœuds sont recommandés pour un quorum KRaft plus robuste.")

        else:
            broker_count = count_role("kafka-broker")
            controller_count = count_role("kafka-controller")

            validation_items.append({
                "label": "Kafka séparé - Brokers",
                "level": "ok" if broker_count >= 1 else "error",
                "message": (
                    f"{broker_count} Kafka Broker(s) définis."
                    if broker_count >= 1
                    else "Au moins 1 Kafka Broker est requis."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Kafka séparé - Controllers",
                "level": "ok" if controller_count >= 1 else "error",
                "message": (
                    f"{controller_count} Kafka Controller(s) définis."
                    if controller_count >= 1
                    else "Au moins 1 Kafka Controller est requis."
                ),
                "route": "/app/services"
            })

            validation_items.append({
                "label": "Kafka séparé - recommandation controllers",
                "level": "ok" if controller_count >= 3 else "warning",
                "message": (
                    "3 controllers Kafka ou plus définis."
                    if controller_count >= 3
                    else "3 controllers Kafka sont recommandés pour un quorum KRaft plus robuste."
                ),
                "route": "/app/services"
            })

            if broker_count < 1 or controller_count < 1:
                errors.append("La topologie Kafka séparée est invalide.")
            elif controller_count < 3:
                warnings.append("Kafka séparé : 3 controllers sont recommandés pour un quorum KRaft plus robuste.")

    ready_to_deploy = len(errors) == 0

    if ready_to_deploy and warnings:
        summary = "La configuration est acceptable avec avertissements."
    elif ready_to_deploy:
        summary = "La configuration est prête pour le déploiement."
    else:
        summary = "Le déploiement est bloqué tant que les erreurs ne sont pas corrigées."

    return {
        "ok": ready_to_deploy,
        "readyToDeploy": ready_to_deploy,
        "summary": summary,
        "errors": errors,
        "warnings": warnings,
        "validationItems": validation_items,
        "totals": {
            "vmCount": vm_count,
            "cpu": total_cpu,
            "ramMb": total_ram_mb,
            "ramGb": total_ram_gb,
            "diskGb": total_disk_gb
        }
    }