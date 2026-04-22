from datetime import datetime

def build_user_document(first_name: str, last_name: str, username: str, email: str, password_hash: str) -> dict:
    return {
        "firstName": first_name.strip(),
        "lastName": last_name.strip(),
        "username": username.strip(),
        "email": email.strip().lower(),
        "passwordHash": password_hash,
        "role": "user",
        "status": "pending",   # pending | approved | rejected | suspended
        "createdAt": datetime.utcnow(),
        "approvedAt": None,
        "approvedBy": None,
        "lastLogin": None
    }