import re


def parse_first_match(text: str, pattern: str, default=None, cast=str):
    match = re.search(pattern, text, re.IGNORECASE | re.MULTILINE)
    if not match:
        return default
    value = match.group(1)
    try:
        return cast(value)
    except Exception:
        return default


def build_host_check_result(stdout: str, stderr: str, code: int) -> dict:
    # Vagrant
    vagrant_ok = "VAGRANT_OK=True" in stdout
    vagrant_version = parse_first_match(stdout, r"VAGRANT_VERSION=(.+)", default="Non détecté")

    # VirtualBox
    virtualbox_ok = "VIRTUALBOX_OK=True" in stdout
    virtualbox_version = parse_first_match(stdout, r"VIRTUALBOX_VERSION=(.+)", default="Non détecté")

    # RAM
    ram_total = parse_first_match(stdout, r"RAM_TOTAL_GB=([0-9.]+)", default=None, cast=float)
    ram_free = parse_first_match(stdout, r"RAM_FREE_GB=([0-9.]+)", default=None, cast=float)

    # CPU
    cpu_cores = parse_first_match(stdout, r"CPU_CORES=([0-9]+)", default=None, cast=int)

    # Disk
    disk_free = parse_first_match(stdout, r"DISK_FREE_GB=([0-9.]+)", default=None, cast=float)

    # règles simples de validation
    ram_ok = ram_free is not None and ram_free >= 4
    cpu_ok = cpu_cores is not None and cpu_cores >= 2
    disk_ok = disk_free is not None and disk_free >= 20

    ok = vagrant_ok and virtualbox_ok and ram_ok and cpu_ok and disk_ok and code == 0

    return {
        "ok": ok,
        "stdout": stdout,
        "stderr": stderr,
        "code": code,
        "checks": {
            "vagrant": {
                "ok": vagrant_ok,
                "version": vagrant_version,
                "message": "Vagrant détecté" if vagrant_ok else "Vagrant non détecté"
            },
            "virtualbox": {
                "ok": virtualbox_ok,
                "version": virtualbox_version,
                "message": "VirtualBox détecté" if virtualbox_ok else "VirtualBox non détecté"
            },
            "ram": {
                "ok": ram_ok,
                "total_gb": ram_total,
                "free_gb": ram_free,
                "message": "RAM suffisante" if ram_ok else "RAM libre insuffisante"
            },
            "cpu": {
                "ok": cpu_ok,
                "cores": cpu_cores,
                "message": "CPU suffisant" if cpu_ok else "Nombre de cœurs insuffisant"
            },
            "disk": {
                "ok": disk_ok,
                "free_gb": disk_free,
                "message": "Espace disque suffisant" if disk_ok else "Espace disque insuffisant"
            }
        }
    }