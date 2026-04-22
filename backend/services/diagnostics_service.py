def get_ssh_suggestions(error_text: str) -> list[str]:
    e = error_text.lower()

    if "authentication failed" in e or "auth" in e:
        return [
            "Vérifiez le nom d’utilisateur et le mot de passe.",
            "Vérifiez que ce compte autorise la connexion SSH.",
            "Testez la connexion manuellement depuis un terminal."
        ]

    if "timed out" in e or "timeout" in e:
        return [
            "Vérifiez que la machine distante est allumée.",
            "Vérifiez que les deux machines sont sur le même réseau.",
            "Vérifiez que le port 22/TCP est ouvert."
        ]

    if "unable to connect" in e or "refused" in e or "actively refused" in e:
        return [
            "Vérifiez que OpenSSH Server est installé sur la machine cible.",
            "Vérifiez que le service sshd est démarré.",
            "Autorisez le port 22/TCP dans le pare-feu."
        ]

    if "host" in e or "name or service not known" in e or "network" in e:
        return [
            "Vérifiez l’adresse IP ou le hostname.",
            "Testez la connectivité réseau avec ping.",
            "Vérifiez la configuration réseau de la machine cible."
        ]

    return [
        "Consultez le détail technique de l’erreur.",
        "Vérifiez la configuration SSH de la machine cible.",
        "Corrigez puis relancez le test."
    ]

def get_host_check_suggestions(result: dict) -> list[str]:
    suggestions = []

    checks = result.get("checks", {})

    vagrant = checks.get("vagrant", {})
    if vagrant and not vagrant.get("ok"):
        suggestions.append("Installez Vagrant ou vérifiez que la commande vagrant est accessible dans le PATH.")

    virtualbox = checks.get("virtualbox", {})
    if virtualbox and not virtualbox.get("ok"):
        suggestions.append("Installez VirtualBox ou vérifiez que VBoxManage est accessible dans le PATH.")

    ram = checks.get("ram", {})
    if ram and not ram.get("ok"):
        suggestions.append("La RAM libre semble insuffisante. Réduisez les ressources futures des VM ou libérez de la mémoire.")

    cpu = checks.get("cpu", {})
    if cpu and not cpu.get("ok"):
        suggestions.append("Le nombre de cœurs disponibles semble insuffisant pour un cluster de test confortable.")

    disk = checks.get("disk", {})
    if disk and not disk.get("ok"):
        suggestions.append("Libérez de l’espace disque ou réduisez la taille prévue des machines virtuelles.")

    if not suggestions:
        suggestions.append("La machine hôte semble prête pour la définition de l’infrastructure.")

    return suggestions