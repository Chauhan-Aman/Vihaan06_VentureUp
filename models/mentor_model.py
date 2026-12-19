from models import user_dbs

post_collection = user_dbs['post']


def add_post(post_data):
    """Insert a mentor post."""
    try:
        post_collection.insert_one(post_data)
        return True
    except Exception as e:
        print(f"Error/add_post: {e}")
        return False


def get_post(mentors=None):
    """Return all public mentor posts."""
    try:
        return list(post_collection.find({"private": False}))
    except Exception as e:
        print(f"Error/get_post: {e}")
        return []
