from datetime import datetime


def create_support_ticket(db, user_id, subject, message):
    ticket = {
        "userId": user_id,
        "subject": subject.strip(),
        "message": message.strip(),
        "status": "open",
        "createdAt": datetime.utcnow().isoformat()
    }

    result = db.support_tickets.insert_one(ticket)

    return {
        "id": str(result.inserted_id),
        "subject": ticket["subject"],
        "message": ticket["message"],
        "status": ticket["status"],
        "createdAt": ticket["createdAt"]
    }