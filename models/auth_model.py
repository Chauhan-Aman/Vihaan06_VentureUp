from models import user_dbs

user_collection = user_dbs['users']


def get_info(username):
    """Return user document by username, or None if missing/error."""
    if not username:
        return None
    try:
        return user_collection.find_one({"_id": username})
    except Exception as e:
        print(f"Error/get_info: {e}")
        return None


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
