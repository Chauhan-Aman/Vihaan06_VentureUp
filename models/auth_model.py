from models import user_dbs

user_collection = user_dbs['users']
subscriber_collection = user_dbs['subscribers']
contact_collection = user_dbs['contacts']


def get_info(username):
    """Return user document by username, or None if missing/error."""
    if not username:
        return None
    try:
        return user_collection.find_one({"_id": username})
    except Exception as e:
        print(f"Error/get_info: {e}")
        return None


def get_users_by_role(role, registered_only=True):
    """Return users matching a role (optionally only completed profiles)."""
    filt = {"role": role}
    if registered_only:
        filt["registration"] = True
    try:
        return list(user_collection.find(filt))
    except Exception as e:
        print(f"Error/get_users_by_role: {e}")
        return []


def register(data):
    """Insert a new user document."""
    try:
        user_collection.insert_one(data)
        return True
    except Exception as e:
        print(f"Error/register: {e}")
        return False


def _update_user(user_id, fields):
    try:
        user_collection.update_one(
            {"_id": user_id},
            {"$set": fields}
        )
        return True
    except Exception as e:
        print(f"Error/update_user: {e}")
        return False


def update_profile(user_id, fields):
    """Update editable user profile fields."""
    return _update_user(user_id, fields)


def mark_registered(user_id):
    return _update_user(user_id, {"registration": True})


def register_mentor(mentor_id, mentor_data):
    """Update mentor profile fields and mark registration complete."""
    data = {**mentor_data, "registration": True}
    return _update_user(mentor_id, data)


def register_investor(investor_id, investor_data):
    """Update investor profile fields and mark registration complete."""
    data = {**investor_data, "registration": True}
    return _update_user(investor_id, data)


def add_client(user_id, startup_id):
    """Attach a connected startup ID to a mentor or investor."""
    try:
        user_collection.update_one(
            {"_id": user_id},
            {"$addToSet": {"clients": startup_id}}
        )
        return True
    except Exception as e:
        print(f"Error/add_client: {e}")
        return False


def add_subscriber(email):
    """Subscribe an email to the mailing list; returns (ok, already_subscribed)."""
    try:
        if subscriber_collection.find_one({"_id": email}):
            return True, True
        subscriber_collection.insert_one({"_id": email, "email": email})
        return True, False
    except Exception as e:
        print(f"Error/add_subscriber: {e}")
        return False, False


def save_contact_message(name, email, subject, message):
    """Persist an inquiry submitted from the Contact page."""
    try:
        contact_collection.insert_one({
            "name": name,
            "email": email,
            "subject": subject,
            "message": message,
        })
        return True
    except Exception as e:
        print(f"Error/save_contact_message: {e}")
        return False
