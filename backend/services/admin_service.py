from bson import ObjectId
from datetime import datetime
from pymongo import MongoClient
from utils.security import hash_password


class AdminService:
    def __init__(self, mongo_uri: str, db_name: str):
        self.client = MongoClient(mongo_uri)
        self.db = self.client[db_name]
        self.users = self.db["users"]

    def serialize_user(self, user: dict) -> dict:
        return {
            "id": str(user["_id"]),
            "firstName": user.get("firstName"),
            "lastName": user.get("lastName"),
            "username": user.get("username"),
            "email": user.get("email"),
            "role": user.get("role"),
            "status": user.get("status"),
            "createdAt": user.get("createdAt"),
            "approvedAt": user.get("approvedAt"),
            "approvedBy": user.get("approvedBy"),
            "lastLogin": user.get("lastLogin")
        }

    def get_user_by_id(self, user_id: str):
        return self.users.find_one({"_id": ObjectId(user_id)})

    def list_users(self):
        users = self.users.find().sort("createdAt", -1)
        return [self.serialize_user(user) for user in users]

    def list_pending_users(self):
        users = self.users.find({"status": "pending"}).sort("createdAt", -1)
        return [self.serialize_user(user) for user in users]

    def approve_user(self, user_id: str, admin_identifier: str):
        result = self.users.update_one(
            {"_id": ObjectId(user_id)},
            {
                "$set": {
                    "status": "approved",
                    "approvedAt": datetime.utcnow(),
                    "approvedBy": admin_identifier
                }
            }
        )
        return result.modified_count > 0

    def reject_user(self, user_id: str, admin_identifier: str):
        result = self.users.update_one(
            {"_id": ObjectId(user_id)},
            {
                "$set": {
                    "status": "rejected",
                    "approvedAt": datetime.utcnow(),
                    "approvedBy": admin_identifier
                }
            }
        )
        return result.modified_count > 0

    def suspend_user(self, user_id: str):
        result = self.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"status": "suspended"}}
        )
        return result.modified_count > 0

    def update_user(self, user_id: str, data: dict):
        allowed_fields = {
            "firstName": data.get("firstName"),
            "lastName": data.get("lastName"),
            "username": data.get("username"),
            "email": data.get("email"),
            "role": data.get("role"),
            "status": data.get("status")
        }

        update_data = {k: v for k, v in allowed_fields.items() if v is not None}

        if "email" in update_data and update_data["email"]:
            update_data["email"] = update_data["email"].strip().lower()

        result = self.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": update_data}
        )
        return result.modified_count > 0

    def reset_password(self, user_id: str, new_password: str):
        new_hash = hash_password(new_password)

        result = self.users.update_one(
            {"_id": ObjectId(user_id)},
            {"$set": {"passwordHash": new_hash}}
        )
        return result.modified_count > 0