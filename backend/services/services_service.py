from __future__ import annotations

from typing import Any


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


def validate_services(payload: dict[str, Any]) -> dict[str, Any]:
    payload = payload or {}

    platforms = payload.get("platforms") or {}
    hadoop_enabled = bool(platforms.get("hadoop", True))
    spark_enabled = bool(platforms.get("spark", False))
    kafka_enabled = bool(platforms.get("kafka", False))

    hadoop_mode = str(payload.get("hadoopMode") or "standard").strip().lower()
    spark_mode = str(payload.get("sparkMode") or "standalone").strip().lower()
    kafka_mode = str(payload.get("kafkaMode") or "combined").strip().lower()

    assignments_raw = payload.get("assignments") or []
    vms = payload.get("vms") or []

    errors: list[str] = []
    warnings: list[str] = []
    suggestions: list[str] = []
    validation_items: list[dict[str, str]] = []

    if not isinstance(vms, list) or not vms:
        errors.append("Aucune machine virtuelle n’a été fournie depuis la page Infrastructure.")
        return {
            "ok": False,
            "errors": errors,
            "warnings": warnings,
            "suggestions": ["Revenez à la page Infrastructure et définissez au moins 2 VM."],
            "validationItems": [
                {
                    "label": "Infrastructure disponible",
                    "level": "error",
                    "message": "Aucune VM n’est disponible pour l’affectation des services."
                }
            ]
        }

    if not isinstance(assignments_raw, list):
        assignments_raw = []

    vm_names = _get_vm_names(vms)

    normalized_assignments: list[dict[str, Any]] = []
    for item in assignments_raw:
        vm_name = _normalize_vm_name(item.get("vmName"))
        roles_raw = item.get("roles") or []

        roles: list[str] = []
        for role in roles_raw:
            normalized = _normalize_role(role)
            if normalized and normalized not in roles:
                roles.append(normalized)

        if vm_name:
            normalized_assignments.append({
                "vmName": vm_name,
                "roles": roles
            })

    final_assignments: list[dict[str, Any]] = []
    for vm_name in vm_names:
        existing = next((a for a in normalized_assignments if a["vmName"] == vm_name), None)
        if existing:
            final_assignments.append(existing)
        else:
            final_assignments.append({
                "vmName": vm_name,
                "roles": []
            })

    unknown_vm_names = sorted({
        a["vmName"] for a in normalized_assignments if a["vmName"] not in vm_names
    })
    if unknown_vm_names:
        errors.append(
            "Certaines affectations pointent vers des VM inconnues : " + ", ".join(unknown_vm_names) + "."
        )

    if not hadoop_enabled and not spark_enabled and not kafka_enabled:
        errors.append("Aucune plateforme Big Data n’a été activée.")
        validation_items.append({
          "label": "Plateformes activées",
          "level": "error",
          "message": "Activez au moins une plateforme."
        })
    else:
        selected = [
            name for name, enabled in [
                ("Hadoop", hadoop_enabled),
                ("Spark", spark_enabled),
                ("Kafka", kafka_enabled),
            ] if enabled
        ]
        validation_items.append({
            "label": "Plateformes activées",
            "level": "ok",
            "message": ", ".join(selected)
        })

    # -----------------------------
    # HADOOP
    # -----------------------------
    hadoop_summary = {
        "mode": hadoop_mode,
        "namenodes": [],
        "datanodes": [],
        "journalnodes": [],
        "resourcemanagers": [],
        "nodemanagers": [],
    }

    if hadoop_enabled:
        if hadoop_mode not in {"standard", "ha"}:
            errors.append("Le mode Hadoop est invalide.")
            validation_items.append({
                "label": "Mode Hadoop",
                "level": "error",
                "message": "Le mode Hadoop doit être 'standard' ou 'ha'."
            })
        else:
            validation_items.append({
                "label": "Mode Hadoop",
                "level": "ok",
                "message": "Hadoop Standard" if hadoop_mode == "standard" else "Hadoop HA"
            })

        if hadoop_mode == "standard":
            nn_names = _get_names_by_role(final_assignments, "namenode")
            dn_names = _get_names_by_role(final_assignments, "datanode")
            rm_names = _get_names_by_role(final_assignments, "resourcemanager")
            nm_names = _get_names_by_role(final_assignments, "nodemanager")

            hadoop_summary["namenodes"] = nn_names
            hadoop_summary["datanodes"] = dn_names
            hadoop_summary["resourcemanagers"] = rm_names
            hadoop_summary["nodemanagers"] = nm_names

            validation_items.append({
                "label": "Hadoop Standard - NameNode",
                "level": "ok" if len(nn_names) == 1 else "error",
                "message": f"{len(nn_names)} défini(s), 1 requis."
            })
            validation_items.append({
                "label": "Hadoop Standard - DataNode",
                "level": "ok" if len(dn_names) >= 1 else "error",
                "message": f"{len(dn_names)} défini(s), au moins 1 requis."
            })
            validation_items.append({
                "label": "Hadoop Standard - ResourceManager",
                "level": "ok" if len(rm_names) == 1 else "error",
                "message": f"{len(rm_names)} défini(s), 1 requis."
            })
            validation_items.append({
                "label": "Hadoop Standard - NodeManager",
                "level": "ok" if len(nm_names) >= 1 else "error",
                "message": f"{len(nm_names)} défini(s), au moins 1 requis."
            })

            if len(nn_names) != 1:
                errors.append("Un cluster Hadoop simple doit contenir exactement un NameNode.")
            if len(dn_names) < 1:
                errors.append("Un cluster Hadoop simple doit contenir au moins un DataNode.")
            if len(rm_names) != 1:
                errors.append("Un cluster Hadoop simple doit contenir exactement un ResourceManager.")
            if len(nm_names) < 1:
                errors.append("Un cluster Hadoop simple doit contenir au moins un NodeManager.")

            if len(nn_names) == 1 and len(rm_names) == 1 and nn_names[0] == rm_names[0]:
                warnings.append("Le NameNode et le ResourceManager sont placés sur la même VM.")

        elif hadoop_mode == "ha":
            active_nn_names = _get_names_by_role(final_assignments, "active-namenode")
            standby_nn_names = _get_names_by_role(final_assignments, "standby-namenode")
            jn_names = _get_names_by_role(final_assignments, "journalnode")
            dn_names = _get_names_by_role(final_assignments, "datanode")
            rm_names = _get_names_by_role(final_assignments, "resourcemanager")
            nm_names = _get_names_by_role(final_assignments, "nodemanager")

            hadoop_summary["namenodes"] = [*active_nn_names, *standby_nn_names]
            hadoop_summary["journalnodes"] = jn_names
            hadoop_summary["datanodes"] = dn_names
            hadoop_summary["resourcemanagers"] = rm_names
            hadoop_summary["nodemanagers"] = nm_names

            validation_items.append({
                "label": "Hadoop HA - Active NameNode",
                "level": "ok" if len(active_nn_names) == 1 else "error",
                "message": f"{len(active_nn_names)} défini(s), 1 requis."
            })
            validation_items.append({
                "label": "Hadoop HA - Standby NameNode",
                "level": "ok" if len(standby_nn_names) == 1 else "error",
                "message": f"{len(standby_nn_names)} défini(s), 1 requis."
            })
            validation_items.append({
                "label": "Hadoop HA - JournalNode",
                "level": "ok" if len(jn_names) >= 3 else "error",
                "message": f"{len(jn_names)} défini(s), au moins 3 requis."
            })
            validation_items.append({
                "label": "Hadoop HA - DataNode",
                "level": "ok" if len(dn_names) >= 1 else "error",
                "message": f"{len(dn_names)} défini(s), au moins 1 requis."
            })
            validation_items.append({
                "label": "Hadoop HA - ResourceManager",
                "level": "ok" if len(rm_names) == 1 else "error",
                "message": f"{len(rm_names)} défini(s), 1 requis."
            })
            validation_items.append({
                "label": "Hadoop HA - NodeManager",
                "level": "ok" if len(nm_names) >= 1 else "error",
                "message": f"{len(nm_names)} défini(s), au moins 1 requis."
            })

            if len(active_nn_names) != 1:
                errors.append("Un cluster Hadoop HA doit contenir exactement un Active NameNode.")
            if len(standby_nn_names) != 1:
                errors.append("Un cluster Hadoop HA doit contenir exactement un Standby NameNode.")
            if len(jn_names) < 3:
                errors.append("Un cluster Hadoop HA doit contenir au moins trois JournalNodes.")
            if len(dn_names) < 1:
                errors.append("Un cluster Hadoop HA doit contenir au moins un DataNode.")
            if len(rm_names) != 1:
                errors.append("Un cluster Hadoop HA doit contenir exactement un ResourceManager.")
            if len(nm_names) < 1:
                errors.append("Un cluster Hadoop HA doit contenir au moins un NodeManager.")

            if (
                len(active_nn_names) == 1
                and len(standby_nn_names) == 1
                and active_nn_names[0] == standby_nn_names[0]
            ):
                errors.append("Les NameNodes HA doivent être placés sur deux VM différentes.")

    # -----------------------------
    # SPARK
    # -----------------------------
    spark_summary = {
        "mode": spark_mode,
        "masters": [],
        "workers": [],
        "attachedVms": vm_names if spark_enabled else [],
    }

    if spark_enabled:
        if spark_mode not in {"standalone", "yarn", "ha"}:
            errors.append("Le mode Spark est invalide.")
            validation_items.append({
                "label": "Mode Spark",
                "level": "error",
                "message": "Le mode Spark doit être 'standalone', 'yarn' ou 'ha'."
            })
        else:
            validation_items.append({
                "label": "Mode Spark",
                "level": "ok",
                "message": {
                    "standalone": "Spark Standalone",
                    "yarn": "Spark on YARN",
                    "ha": "Spark on Hadoop HA",
                }[spark_mode]
            })

        if spark_mode == "standalone":
            spark_master_names = _get_names_by_role(final_assignments, "spark-master")
            spark_worker_names = _get_names_by_role(final_assignments, "spark-worker")

            spark_summary["masters"] = spark_master_names
            spark_summary["workers"] = spark_worker_names

            validation_items.append({
                "label": "Spark Standalone - Master",
                "level": "ok" if len(spark_master_names) == 1 else "error",
                "message": f"{len(spark_master_names)} défini(s), 1 requis."
            })
            validation_items.append({
                "label": "Spark Standalone - Worker",
                "level": "ok" if len(spark_worker_names) >= 1 else "error",
                "message": f"{len(spark_worker_names)} défini(s), au moins 1 requis."
            })

            if len(spark_master_names) != 1:
                errors.append("Un cluster Spark standalone doit contenir exactement un Spark Master.")
            if len(spark_worker_names) < 1:
                errors.append("Un cluster Spark standalone doit contenir au moins un Spark Worker.")

            if (
                len(spark_master_names) == 1
                and spark_master_names[0] in spark_worker_names
            ):
                warnings.append("Le Spark Master est aussi configuré comme Spark Worker sur la même VM.")

        elif spark_mode == "yarn":
            validation_items.append({
                "label": "Spark on YARN - Hadoop requis",
                "level": "ok" if hadoop_enabled else "error",
                "message": "Hadoop est activé." if hadoop_enabled else "Spark on YARN nécessite Hadoop activé."
            })

            rm_names = _get_names_by_role(final_assignments, "resourcemanager")
            nm_names = _get_names_by_role(final_assignments, "nodemanager")

            validation_items.append({
                "label": "Spark on YARN - ResourceManager",
                "level": "ok" if len(rm_names) >= 1 else "error",
                "message": f"{len(rm_names)} défini(s), au moins 1 requis."
            })
            validation_items.append({
                "label": "Spark on YARN - NodeManager",
                "level": "ok" if len(nm_names) >= 1 else "error",
                "message": f"{len(nm_names)} défini(s), au moins 1 requis."
            })
            validation_items.append({
                "label": "Spark on YARN - affichage",
                "level": "ok",
                "message": "Spark est rattaché logiquement aux VM sans rôles Master/Worker dédiés."
            })

            if not hadoop_enabled:
                errors.append("Spark on YARN nécessite Hadoop activé.")
            if len(rm_names) < 1:
                errors.append("Spark on YARN nécessite au moins un ResourceManager.")
            if len(nm_names) < 1:
                errors.append("Spark on YARN nécessite au moins un NodeManager.")

            warnings.append("En mode Spark on YARN, aucun rôle Spark Master/Worker dédié n’est attendu.")

        elif spark_mode == "ha":
            validation_items.append({
                "label": "Spark on Hadoop HA - Hadoop requis",
                "level": "ok" if hadoop_enabled else "error",
                "message": "Hadoop est activé." if hadoop_enabled else "Spark on Hadoop HA nécessite Hadoop activé."
            })

            validation_items.append({
                "label": "Spark on Hadoop HA - mode Hadoop",
                "level": "ok" if hadoop_mode == "ha" else "error",
                "message": "Hadoop est en mode HA." if hadoop_mode == "ha" else "Spark on Hadoop HA nécessite un Hadoop en mode HA."
            })

            validation_items.append({
                "label": "Spark on Hadoop HA - affichage",
                "level": "ok",
                "message": "Spark est rattaché logiquement aux VM sans rôles Spark standalone dédiés."
            })

            if not hadoop_enabled:
                errors.append("Spark on Hadoop HA nécessite Hadoop activé.")
            if hadoop_mode != "ha":
                errors.append("Spark on Hadoop HA nécessite un cluster Hadoop en mode HA.")

            active_nn_names = _get_names_by_role(final_assignments, "active-namenode")
            standby_nn_names = _get_names_by_role(final_assignments, "standby-namenode")
            jn_names = _get_names_by_role(final_assignments, "journalnode")
            rm_names = _get_names_by_role(final_assignments, "resourcemanager")
            nm_names = _get_names_by_role(final_assignments, "nodemanager")

            validation_items.append({
                "label": "Spark on Hadoop HA - Active NameNode",
                "level": "ok" if len(active_nn_names) == 1 else "error",
                "message": f"{len(active_nn_names)} défini(s), 1 requis."
            })
            validation_items.append({
                "label": "Spark on Hadoop HA - Standby NameNode",
                "level": "ok" if len(standby_nn_names) == 1 else "error",
                "message": f"{len(standby_nn_names)} défini(s), 1 requis."
            })
            validation_items.append({
                "label": "Spark on Hadoop HA - JournalNode",
                "level": "ok" if len(jn_names) >= 3 else "error",
                "message": f"{len(jn_names)} défini(s), au moins 3 requis."
            })
            validation_items.append({
                "label": "Spark on Hadoop HA - ResourceManager",
                "level": "ok" if len(rm_names) >= 1 else "error",
                "message": f"{len(rm_names)} défini(s), au moins 1 requis."
            })
            validation_items.append({
                "label": "Spark on Hadoop HA - NodeManager",
                "level": "ok" if len(nm_names) >= 1 else "error",
                "message": f"{len(nm_names)} défini(s), au moins 1 requis."
            })

            if len(active_nn_names) != 1:
                errors.append("Spark on Hadoop HA nécessite exactement un Active NameNode.")
            if len(standby_nn_names) != 1:
                errors.append("Spark on Hadoop HA nécessite exactement un Standby NameNode.")
            if len(jn_names) < 3:
                errors.append("Spark on Hadoop HA nécessite au moins trois JournalNodes.")
            if len(rm_names) < 1:
                errors.append("Spark on Hadoop HA nécessite au moins un ResourceManager.")
            if len(nm_names) < 1:
                errors.append("Spark on Hadoop HA nécessite au moins un NodeManager.")

            warnings.append("En mode Spark on Hadoop HA, aucun rôle Spark Master/Worker dédié n’est attendu.")

    # -----------------------------
    # KAFKA
    # -----------------------------
    kafka_summary = {
        "mode": kafka_mode,
        "nodes": [],
        "brokers": [],
        "controllers": [],
    }

    if kafka_enabled:
        if kafka_mode not in {"combined", "separated"}:
            errors.append("Le mode Kafka est invalide.")
            validation_items.append({
                "label": "Mode Kafka",
                "level": "error",
                "message": "Le mode Kafka doit être 'combined' ou 'separated'."
            })
        else:
            validation_items.append({
                "label": "Mode Kafka",
                "level": "ok",
                "message": "Kafka combiné" if kafka_mode == "combined" else "Kafka séparé"
            })

        if kafka_mode == "combined":
            kafka_node_names = _get_names_by_role(final_assignments, "kafka-node")
            kafka_summary["nodes"] = kafka_node_names

            validation_items.append({
                "label": "Kafka combiné - nœuds Kafka",
                "level": "ok" if len(kafka_node_names) >= 1 else "error",
                "message": f"{len(kafka_node_names)} défini(s), au moins 1 requis."
            })

            validation_items.append({
                "label": "Kafka combiné - recommandation quorum",
                "level": "ok" if len(kafka_node_names) >= 3 else "warning",
                "message": (
                    f"{len(kafka_node_names)} nœud(x) défini(s), 3 ou plus recommandés."
                )
            })

            if len(kafka_node_names) < 1:
                errors.append("Un cluster Kafka combiné doit contenir au moins un Kafka Node.")

            if 1 <= len(kafka_node_names) < 3:
                warnings.append(
                    "Kafka combiné fonctionne avec moins de 3 nœuds, mais 3 nœuds sont recommandés pour un quorum KRaft plus robuste."
                )

        elif kafka_mode == "separated":
            kafka_broker_names = _get_names_by_role(final_assignments, "kafka-broker")
            kafka_controller_names = _get_names_by_role(final_assignments, "kafka-controller")

            kafka_summary["brokers"] = kafka_broker_names
            kafka_summary["controllers"] = kafka_controller_names

            validation_items.append({
                "label": "Kafka séparé - brokers",
                "level": "ok" if len(kafka_broker_names) >= 1 else "error",
                "message": f"{len(kafka_broker_names)} défini(s), au moins 1 requis."
            })

            validation_items.append({
                "label": "Kafka séparé - controllers",
                "level": "ok" if len(kafka_controller_names) >= 1 else "error",
                "message": f"{len(kafka_controller_names)} défini(s), au moins 1 requis."
            })

            validation_items.append({
                "label": "Kafka séparé - recommandation controllers",
                "level": "ok" if len(kafka_controller_names) >= 3 else "warning",
                "message": (
                    f"{len(kafka_controller_names)} controller(s) défini(s), 3 recommandés."
                )
            })

            if len(kafka_broker_names) < 1:
                errors.append("Un cluster Kafka séparé doit contenir au moins un broker Kafka.")
            if len(kafka_controller_names) < 1:
                errors.append("Un cluster Kafka séparé doit contenir au moins un controller Kafka.")

            if 1 <= len(kafka_controller_names) < 3:
                warnings.append(
                    "Kafka séparé fonctionne avec moins de 3 controllers, mais 3 controllers sont recommandés pour un quorum KRaft plus robuste."
                )

    if not errors:
        suggestions.append("La configuration des services est cohérente pour passer à l’étape Validation finale.")
    else:
        suggestions.append("Corrigez les erreurs de topologie avant de continuer.")

    if hadoop_enabled and hadoop_mode == "ha" and len(hadoop_summary["journalnodes"]) < 3:
        suggestions.append("Pour Hadoop HA, prévoyez trois JournalNodes sur des VM distinctes si possible.")

    if spark_enabled and spark_mode == "yarn":
        suggestions.append("Pour Spark on YARN, vérifiez que Spark sera soumis avec '--master yarn'.")
    if spark_enabled and spark_mode == "ha":
        suggestions.append("Pour Spark on Hadoop HA, préparez un cluster Hadoop HA stable avant l’intégration Spark.")

    if kafka_enabled and kafka_mode == "combined":
        suggestions.append("Pour Kafka combiné, commencez par un petit cluster KRaft simple avant d’aller vers une architecture séparée.")
    if kafka_enabled and kafka_mode == "separated":
        suggestions.append("Pour Kafka séparé, gardez des controllers dédiés et des brokers dédiés pour une architecture plus propre.")

    normalized_draft = {
        "hadoopMode": hadoop_mode,
        "sparkMode": spark_mode,
        "kafkaMode": kafka_mode,
        "assignments": final_assignments,
    }

    return {
        "ok": len(errors) == 0,
        "errors": errors,
        "warnings": warnings,
        "suggestions": suggestions,
        "validationItems": validation_items,
        "draft": normalized_draft,
        "summary": {
            "hadoop": hadoop_summary,
            "spark": spark_summary,
            "kafka": kafka_summary,
        }
    }