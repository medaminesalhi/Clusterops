from datetime import datetime
from bson import ObjectId


def serialize_cluster(cluster):
    infrastructure = cluster.get("infrastructure", {}) or {}
    services = cluster.get("services", {}) or {}

    vms = infrastructure.get("vms", []) or []
    assignments = services.get("assignments", []) or []

    hadoop_mode = services.get("hadoopMode", "")
    spark_mode = services.get("sparkMode", "")
    kafka_mode = services.get("kafkaMode", "")

    if hadoop_mode:
        mode = f"Hadoop {hadoop_mode.upper()}" if hadoop_mode == "ha" else "Hadoop Standard"
    elif spark_mode:
        mode = f"Spark {spark_mode}"
    elif kafka_mode:
        mode = f"Kafka {kafka_mode}"
    else:
        mode = "-"

    master_roles = {
        "namenode",
        "active-namenode",
        "standby-namenode",
        "spark-master",
        "resourcemanager",
        "kafka-controller"
    }

    worker_roles = {
        "datanode",
        "nodemanager",
        "spark-worker",
        "kafka-node",
        "kafka-broker"
    }

    masters = 0
    workers = 0

    for item in assignments:
        roles = item.get("roles", []) or []

        if any(role in master_roles for role in roles):
            masters += 1

        if any(role in worker_roles for role in roles):
            workers += 1

    return {
        "id": str(cluster.get("_id")),
        "deploymentId": cluster.get("deploymentId", str(cluster.get("_id"))),
        "name": cluster.get("name", ""),
        "status": cluster.get("status", "draft"),
        "createdAt": cluster.get("createdAt"),
        "updatedAt": cluster.get("updatedAt"),
        "config": {
            "mode": mode,
            "network": infrastructure.get("networkMode", "-"),
            "masters": masters,
            "workers": workers,
            "os": infrastructure.get("osProfile", "-"),
            "vmCount": len(vms),
        }
    }


def get_latest_admin_message(db, user):
    user_id = str(user["_id"])
    username = user.get("username")
    email = user.get("email")

    user_admin_message = user.get("adminMessage")
    if isinstance(user_admin_message, dict):
        return {
            "title": user_admin_message.get("title", "Message administrateur"),
            "content": user_admin_message.get("content") or user_admin_message.get("message", ""),
            "sentAt": user_admin_message.get("sentAt") or user_admin_message.get("createdAt")
        }

    latest_message = None

    try:
        latest_message = db.admin_notifications.find_one(
            {"userId": ObjectId(user_id)},
            sort=[("createdAt", -1)]
        )
    except Exception:
        latest_message = None

    if not latest_message:
        latest_message = db.admin_notifications.find_one(
            {
                "$or": [
                    {"targetUserId": user_id},
                    {"userId": user_id},
                    {"targetUserId": username},
                    {"userId": username},
                    {"targetUserId": email},
                    {"userId": email}
                ]
            },
            sort=[("createdAt", -1)]
        )

    if latest_message:
        return {
            "title": latest_message.get("title") or latest_message.get("subject", "Message administrateur"),
            "content": latest_message.get("content") or latest_message.get("message", ""),
            "sentAt": latest_message.get("createdAt") or latest_message.get("sentAt")
        }

    latest_support_message = db.support_tickets.find_one(
        {
            "$and": [
                {
                    "$or": [
                        {"userId": user_id},
                        {"targetUserId": user_id},
                        {"userId": username},
                        {"targetUserId": username},
                        {"userId": email},
                        {"targetUserId": email}
                    ]
                },
                {
                    "$or": [
                        {"category": "admin_message"},
                        {"type": "admin_message"},
                        {"source": "admin"},
                        {"fromAdmin": True}
                    ]
                }
            ]
        },
        sort=[("createdAt", -1)]
    )

    if latest_support_message:
        return {
            "title": latest_support_message.get("title") or latest_support_message.get("subject", "Message administrateur"),
            "content": latest_support_message.get("content") or latest_support_message.get("message", ""),
            "sentAt": latest_support_message.get("createdAt") or latest_support_message.get("sentAt")
        }

    return {
        "title": "Message administrateur",
        "content": "Aucun message de l’administrateur pour le moment.",
        "sentAt": None
    }
def get_user_dashboard_summary(db, user_id):
    user = db.users.find_one({"_id": ObjectId(user_id)})
    if not user:
        return None

    recent_clusters_cursor = (
        db.clusters
        .find({"userId": user_id})
        .sort("createdAt", -1)
        .limit(5)
    )

    recent_clusters = [serialize_cluster(cluster) for cluster in recent_clusters_cursor]
    clusters_count = db.clusters.count_documents({"userId": user_id})
    admin_message = get_latest_admin_message(db, user)

    return {
        "profile": {
            "firstName": user.get("firstName", ""),
            "lastName": user.get("lastName", ""),
            "email": user.get("email", ""),
            "role": user.get("role", "user"),
            "status": user.get("status", "pending"),
            "createdAt": user.get("createdAt"),
            "lastLogin": user.get("lastLogin"),
            "clustersCount": clusters_count
        },
        "adminMessage": admin_message,
        "stats": {
            "sshStatus": "Non connecté",
            "targetHost": "Non vérifiée",
            "infrastructure": f"{recent_clusters[0]['config']['vmCount']} VM" if recent_clusters else "0 VM",
            "deployment": recent_clusters[0]["status"] if recent_clusters else "En attente"
        },
        "recentClusters": recent_clusters
    }