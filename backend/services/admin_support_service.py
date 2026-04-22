from __future__ import annotations

from datetime import datetime
from typing import Any, Dict, List, Optional

from bson import ObjectId
from flask import current_app


class AdminSupportService:
    def __init__(self, db):
        self.db = db

    @property
    def tickets(self):
        return self.db["support_tickets"]

    @property
    def notifications(self):
        return self.db["admin_notifications"]

    @property
    def users(self):
        return self.db["users"]

    def _to_str(self, value: Any) -> str:
        return "" if value is None else str(value)

    def _serialize_date(self, value: Any) -> str:
        if not value:
            return ""
        if isinstance(value, datetime):
            return value.isoformat()
        return str(value)

    def _get_user(self, user_id: Any) -> Optional[Dict[str, Any]]:
        if not user_id:
            return None
        try:
            return self.users.find_one({"_id": ObjectId(str(user_id))})
        except Exception:
            return None

    def _build_user_label(self, user_doc: Optional[Dict[str, Any]]) -> str:
        if not user_doc:
            return "Utilisateur inconnu"

        first_name = (user_doc.get("firstName") or "").strip()
        last_name = (user_doc.get("lastName") or "").strip()
        full_name = f"{first_name} {last_name}".strip()

        if full_name:
            return full_name

        return user_doc.get("username") or user_doc.get("email") or "Utilisateur inconnu"

    def list_users_for_select(self) -> List[Dict[str, Any]]:
        items = list(
            self.users.find(
                {},
                {
                    "firstName": 1,
                    "lastName": 1,
                    "username": 1,
                    "email": 1,
                    "status": 1,
                    "role": 1
                }
            ).sort("firstName", 1)
        )

        results = []
        for item in items:
            first_name = (item.get("firstName") or "").strip()
            last_name = (item.get("lastName") or "").strip()
            full_name = f"{first_name} {last_name}".strip()

            label = full_name or item.get("username") or item.get("email") or "Utilisateur"

            if item.get("username"):
                label = f"{label} ({item.get('username')})"

            results.append({
                "id": self._to_str(item.get("_id")),
                "label": label,
                "firstName": first_name,
                "lastName": last_name,
                "username": item.get("username") or "",
                "email": item.get("email") or "",
                "status": item.get("status") or "",
                "role": item.get("role") or "user"
            })

        return results

    def list_tickets(self) -> List[Dict[str, Any]]:
        items = list(self.tickets.find().sort("createdAt", -1))
        results = []

        for item in items:
            user_doc = self._get_user(item.get("userId"))

            results.append({
                "id": self._to_str(item.get("_id")),
                "userId": self._to_str(item.get("userId")),
                "userLabel": self._build_user_label(user_doc),
                "username": user_doc.get("username") if user_doc else "",
                "email": user_doc.get("email") if user_doc else "",
                "subject": item.get("subject") or "",
                "message": item.get("message") or "",
                "status": item.get("status") or "open",
                "priority": item.get("priority") or "normal",
                "createdAt": self._serialize_date(item.get("createdAt")),
                "updatedAt": self._serialize_date(item.get("updatedAt")),
                "adminReply": item.get("adminReply") or ""
            })

        return results

    def get_ticket(self, ticket_id: str) -> Optional[Dict[str, Any]]:
        try:
            item = self.tickets.find_one({"_id": ObjectId(ticket_id)})
        except Exception:
            return None

        if not item:
            return None

        user_doc = self._get_user(item.get("userId"))

        return {
            "id": self._to_str(item.get("_id")),
            "userId": self._to_str(item.get("userId")),
            "userLabel": self._build_user_label(user_doc),
            "username": user_doc.get("username") if user_doc else "",
            "email": user_doc.get("email") if user_doc else "",
            "subject": item.get("subject") or "",
            "message": item.get("message") or "",
            "status": item.get("status") or "open",
            "priority": item.get("priority") or "normal",
            "createdAt": self._serialize_date(item.get("createdAt")),
            "updatedAt": self._serialize_date(item.get("updatedAt")),
            "adminReply": item.get("adminReply") or ""
        }

    def update_ticket(self, ticket_id: str, status: str, admin_reply: str = "") -> bool:
        try:
            result = self.tickets.update_one(
                {"_id": ObjectId(ticket_id)},
                {
                    "$set": {
                        "status": status,
                        "adminReply": admin_reply,
                        "updatedAt": datetime.utcnow()
                    }
                }
            )
            return result.modified_count > 0
        except Exception:
            return False

    def list_notifications(self) -> List[Dict[str, Any]]:
        items = list(self.notifications.find().sort("createdAt", -1))
        results = []

        for item in items:
            user_doc = self._get_user(item.get("userId"))

            results.append({
                "id": self._to_str(item.get("_id")),
                "userId": self._to_str(item.get("userId")),
                "userLabel": self._build_user_label(user_doc),
                "username": user_doc.get("username") if user_doc else "",
                "email": user_doc.get("email") if user_doc else "",
                "title": item.get("title") or "",
                "message": item.get("message") or "",
                "type": item.get("type") or "info",
                "isRead": bool(item.get("isRead", False)),
                "createdAt": self._serialize_date(item.get("createdAt"))
            })

        return results

    def create_notification(self, user_id: str, title: str, message: str, notif_type: str = "info") -> bool:
        try:
            self.notifications.insert_one({
                "userId": ObjectId(user_id),
                "title": title,
                "message": message,
                "type": notif_type,
                "isRead": False,
                "createdAt": datetime.utcnow()
            })
            return True
        except Exception:
            return False


_admin_support_service = None


def get_admin_support_service():
    global _admin_support_service

    if _admin_support_service is None:
        db = current_app.config["DB"]
        _admin_support_service = AdminSupportService(db)

    return _admin_support_service