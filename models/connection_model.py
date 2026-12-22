from datetime import datetime
import uuid

from models import user_dbs

request_collection = user_dbs['requests']


def create_request(from_user, from_role, to_user, to_role, startup_id, startup_name, message=""):
    """Create a pending connection request if one does not already exist."""
    try:
        existing = request_collection.find_one({
            "from_user": from_user,
            "to_user": to_user,
            "startup_id": startup_id,
            "status": "pending",
        })
        if existing:
            return False, "A pending request already exists."

        req = {
            "_id": uuid.uuid4().hex[:12],
            "from_user": from_user,
            "from_role": from_role,
            "to_user": to_user,
            "to_role": to_role,
            "startup_id": startup_id,
            "startup_name": startup_name,
            "message": message,
            "status": "pending",
            "created_at": datetime.today().strftime("%Y-%m-%d %H:%M"),
        }
        request_collection.insert_one(req)
        return True, req["_id"]
    except Exception as e:
        print(f"Error/create_request: {e}")
        return False, "Failed to create request."


def get_request(req_id):
    try:
        return request_collection.find_one({"_id": req_id})
    except Exception as e:
        print(f"Error/get_request: {e}")
        return None


def get_incoming_requests(username):
    try:
        reqs = list(request_collection.find({"to_user": username}))
        reqs.reverse()
        return reqs
    except Exception as e:
        print(f"Error/get_incoming_requests: {e}")
        return []


def get_outgoing_requests(username):
    try:
        reqs = list(request_collection.find({"from_user": username}))
        reqs.reverse()
        return reqs
    except Exception as e:
        print(f"Error/get_outgoing_requests: {e}")
        return []


def count_pending_incoming(username):
    try:
        return len(list(request_collection.find({"to_user": username, "status": "pending"})))
    except Exception as e:
        print(f"Error/count_pending_incoming: {e}")
        return 0


def update_request_status(req_id, status):
    try:
        request_collection.update_one({"_id": req_id}, {"$set": {"status": status}})
        return True
    except Exception as e:
        print(f"Error/update_request_status: {e}")
        return False

