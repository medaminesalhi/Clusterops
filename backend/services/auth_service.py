from datetime import datetime
from pymongo import MongoClient
from models.user_model import build_user_document
from utils.security import hash_password, check_password


class AuthService:
    def __init__(self, mongo_uri: str, db_name: str):
        self.client = MongoClient(mongo_uri)
        self.db = self.client[db_name]
        self.users = self.db["users"]
        self.support_tickets = self.db["support_tickets"]

    def register_user(self, data: dict):
        first_name = data.get("firstName", "").strip()
        last_name = data.get("lastName", "").strip()
        username = data.get("username", "").strip()
        email = data.get("email", "").strip().lower()
        password = data.get("password", "").strip()

        if not first_name or not last_name or not username or not email or not password:
            return False, {"message": "Tous les champs sont requis"}, 400

        existing_user = self.users.find_one({
            "$or": [
                {"email": email},
                {"username": username}
            ]
        })

        if existing_user:
            return False, {"message": "Email ou nom d'utilisateur déjà utilisé"}, 409

        password_hash = hash_password(password)

        user_doc = build_user_document(
            first_name=first_name,
            last_name=last_name,
            username=username,
            email=email,
            password_hash=password_hash
        )

        self.users.insert_one(user_doc)

        return True, {
            "message": "Compte créé avec succès. En attente d'approbation par l'administrateur."
        }, 201

    def login_user(self, data: dict):
        email_or_username = data.get("emailOrUsername", "").strip()
        password = data.get("password", "").strip()

        if not email_or_username or not password:
            return False, {"message": "Identifiants requis"}, 400

        user = self.users.find_one({
            "$or": [
                {"email": email_or_username.lower()},
                {"username": email_or_username}
            ]
        })

        if not user:
            return False, {"message": "Identifiants invalides"}, 401

        if not check_password(password, user["passwordHash"]):
            return False, {"message": "Identifiants invalides"}, 401

        status = user.get("status", "pending")

        if status == "pending":
            return False, {"message": "Votre compte est en attente d'approbation."}, 403

        if status == "rejected":
            return False, {"message": "Votre demande d'accès a été refusée."}, 403

        if status == "suspended":
            return False, {"message": "Votre compte a été suspendu."}, 403

        if status != "approved":
            return False, {"message": "Compte non autorisé."}, 403

        self.users.update_one(
            {"_id": user["_id"]},
            {"$set": {"lastLogin": datetime.utcnow()}}
        )

        return True, {
            "message": "Connexion réussie",
            "user": {
                "id": str(user["_id"]),
                "firstName": user.get("firstName"),
                "lastName": user.get("lastName"),
                "username": user.get("username"),
                "email": user.get("email"),
                "role": user.get("role"),
                "status": user.get("status")
            }
        }, 200

    def create_login_support_ticket(self, data: dict):
        category = (data.get("category") or "").strip()
        identifier = (data.get("identifier") or "").strip()
        subject = (data.get("subject") or "").strip()
        message = (data.get("message") or "").strip()
        requested_password = (data.get("requestedPassword") or "").strip()

        if category not in ["general", "password_reset"]:
            return False, {"message": "Catégorie invalide."}, 400

        if not identifier or not subject or not message:
            return False, {"message": "Tous les champs obligatoires doivent être remplis."}, 400

        ticket_doc = {
            "userId": None,
            "guestIdentifier": identifier,
            "subject": subject,
            "message": message,
            "category": category,
            "status": "open",
            "priority": "normal",
            "adminReply": "",
            "createdAt": datetime.utcnow(),
            "updatedAt": datetime.utcnow()
        }

        if category == "password_reset":
            if not requested_password:
                return False, {"message": "Le nouveau mot de passe souhaité est requis."}, 400

            ticket_doc["requestedPassword"] = requested_password

        self.support_tickets.insert_one(ticket_doc)

        return True, {
            "message": "Votre demande a été envoyée à l'administrateur avec succès."
        }, 201