from __future__ import annotations

import ipaddress
from typing import Any


def _to_float(value: Any, default: float = 0.0) -> float:
    try:
        return float(value)
    except (TypeError, ValueError):
        return default


def _to_int(value: Any, default: int = 0) -> int:
    try:
        return int(value)
    except (TypeError, ValueError):
        return default


def _is_valid_prefix(prefix: str) -> bool:
    try:
        ipaddress.ip_address(prefix + ".1")
        return True
    except ValueError:
        return False


def _is_valid_ip(ip: str, prefix: str | None = None) -> bool:
    try:
        ipaddress.ip_address(ip)
        if prefix:
            return ip.startswith(prefix + ".")
        return True
    except ValueError:
        return False


def validate_infrastructure(payload: dict) -> dict:
    cluster_name = (payload.get("clusterName") or "").strip()
    network_mode = (payload.get("networkMode") or "").strip()
    os_profile = (payload.get("osProfile") or "").strip()
    box = (payload.get("box") or "").strip()
    private_prefix = (payload.get("privateNetworkPrefix") or "").strip()
    vms = payload.get("vms") or []

    host = payload.get("hostResources") or {}
    host_cpu = _to_int(host.get("cpuCores"), 0)
    host_ram_free = _to_float(host.get("ramFreeGb"), 0.0)
    host_disk_free = _to_float(host.get("diskFreeGb"), 0.0)

    errors: list[str] = []
    warnings: list[str] = []
    suggestions: list[str] = []
    validation_items: list[dict] = []

    if not cluster_name:
        errors.append("Le nom du cluster est obligatoire.")

    # Réseau : un seul choix autorisé maintenant
    if network_mode != "nat-private":
        errors.append("Le mode réseau doit être NAT + Private Network.")

    # OS : on reste souple, on exige seulement une valeur non vide
    if not os_profile:
        errors.append("Le profil système est obligatoire.")

    if not box:
        errors.append("La box Vagrant est obligatoire.")

    if not _is_valid_prefix(private_prefix):
        errors.append("Le préfixe IP privée est invalide. Exemple attendu : 192.168.56")

    if not isinstance(vms, list):
        errors.append("La liste des VM est invalide.")
        vms = []

    if len(vms) < 2:
        errors.append("Un cluster doit contenir au minimum 2 machines virtuelles.")

    seen_names: set[str] = set()
    seen_ips: set[str] = set()

    total_cpu = 0
    total_ram_mb = 0
    total_disk_gb = 0

    for index, vm in enumerate(vms, start=1):
        name = (vm.get("name") or "").strip()
        cpu = _to_int(vm.get("cpu"), 0)
        ram = _to_int(vm.get("ram"), 0)
        disk = _to_int(vm.get("disk"), 0)
        private_ip = (vm.get("privateIp") or "").strip()

        vm_label = name if name else f"VM #{index}"

        if not name:
            errors.append(f"{vm_label} : le nom est obligatoire.")
        elif name.lower() in seen_names:
            errors.append(f"Nom de VM dupliqué : {name}.")
        else:
            seen_names.add(name.lower())

        if cpu < 1:
            errors.append(f"{vm_label} : CPU invalide (minimum 1).")

        if ram < 512:
            errors.append(f"{vm_label} : RAM invalide (minimum 512 MB).")

        if disk < 10:
            errors.append(f"{vm_label} : disque invalide (minimum 10 GB).")

        if not private_ip:
            errors.append(f"{vm_label} : IP privée obligatoire.")
        elif not _is_valid_ip(private_ip, private_prefix if _is_valid_prefix(private_prefix) else None):
            errors.append(
                f"{vm_label} : IP privée invalide ou hors du préfixe {private_prefix}."
            )
        elif private_ip in seen_ips:
            errors.append(f"Adresse IP privée dupliquée : {private_ip}.")
        else:
            seen_ips.add(private_ip)

        total_cpu += max(cpu, 0)
        total_ram_mb += max(ram, 0)
        total_disk_gb += max(disk, 0)

    total_ram_gb = round(total_ram_mb / 1024, 2)

    # Validation ressources hôte
    cpu_level = "ok"
    ram_level = "ok"
    disk_level = "ok"

    if host_cpu > 0:
        if total_cpu > host_cpu:
            errors.append(f"CPU insuffisant : {total_cpu} vCPU demandés pour {host_cpu} disponibles.")
            cpu_level = "error"
        elif total_cpu / host_cpu >= 0.85:
            warnings.append(f"CPU proche de la limite : {total_cpu}/{host_cpu}.")
            cpu_level = "warning"
    else:
        warnings.append("Le nombre de cœurs CPU de l’hôte est indisponible.")
        cpu_level = "warning"

    if host_ram_free > 0:
        if total_ram_gb > host_ram_free:
            errors.append(
                f"RAM insuffisante : {total_ram_gb} GB demandés pour {host_ram_free} GB libres."
            )
            ram_level = "error"
        elif total_ram_gb / host_ram_free >= 0.85:
            warnings.append(f"RAM proche de la limite : {total_ram_gb}/{host_ram_free} GB.")
            ram_level = "warning"
    else:
        warnings.append("La RAM libre de l’hôte est indisponible.")
        ram_level = "warning"

    if host_disk_free > 0:
        if total_disk_gb > host_disk_free:
            errors.append(
                f"Disque insuffisant : {total_disk_gb} GB demandés pour {host_disk_free} GB libres."
            )
            disk_level = "error"
        elif total_disk_gb / host_disk_free >= 0.85:
            warnings.append(f"Disque proche de la limite : {total_disk_gb}/{host_disk_free} GB.")
            disk_level = "warning"
    else:
        warnings.append("L’espace disque libre de l’hôte est indisponible.")
        disk_level = "warning"

    validation_items.append({
        "label": "Nombre minimal de VM",
        "level": "ok" if len(vms) >= 2 else "error",
        "message": f"{len(vms)} VM définie(s)." if len(vms) >= 2 else "Un cluster doit contenir au minimum 2 VM."
    })

    validation_items.append({
        "label": "Mode réseau",
        "level": "ok" if network_mode == "nat-private" else "error",
        "message": (
            "Mode NAT + Private Network validé."
            if network_mode == "nat-private"
            else "Le cluster doit utiliser NAT + Private Network."
        )
    })

    validation_items.append({
        "label": "Profil système",
        "level": "ok" if os_profile else "error",
        "message": os_profile if os_profile else "Profil système non défini."
    })

    validation_items.append({
        "label": "Box Vagrant",
        "level": "ok" if box else "error",
        "message": box if box else "Box non définie."
    })

    validation_items.append({
        "label": "Budget CPU",
        "level": cpu_level,
        "message": f"{total_cpu} demandés / {host_cpu or 'N/A'} disponibles"
    })

    validation_items.append({
        "label": "Budget RAM",
        "level": ram_level,
        "message": f"{total_ram_gb} GB demandés / {host_ram_free or 'N/A'} GB libres"
    })

    validation_items.append({
        "label": "Budget disque",
        "level": disk_level,
        "message": f"{total_disk_gb} GB demandés / {host_disk_free or 'N/A'} GB libres"
    })

    if not errors and not warnings:
        suggestions.append("L’infrastructure est prête pour l’affectation des services Hadoop.")
    elif warnings and not errors:
        suggestions.append("L’infrastructure est acceptable, mais certaines ressources sont proches de la limite.")
    elif errors:
        suggestions.append("Corrigez les éléments en erreur avant de passer à la page Services.")

    suggestions.append("Le mode NAT + Private Network est conservé pour permettre à la fois l’accès Internet et la communication interne du cluster.")

    return {
        "ok": len(errors) == 0,
        "cluster": {
            "clusterName": cluster_name,
            "networkMode": network_mode,
            "osProfile": os_profile,
            "box": box,
            "privateNetworkPrefix": private_prefix
        },
        "totals": {
            "vmCount": len(vms),
            "cpu": total_cpu,
            "ramMb": total_ram_mb,
            "ramGb": total_ram_gb,
            "diskGb": total_disk_gb
        },
        "hostResources": {
            "cpuCores": host_cpu,
            "ramFreeGb": host_ram_free,
            "diskFreeGb": host_disk_free
        },
        "errors": errors,
        "warnings": warnings,
        "suggestions": suggestions,
        "validationItems": validation_items
    }