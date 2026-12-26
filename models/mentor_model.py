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
    """Return all public mentor posts ordered newest first."""
    try:
        posts = list(post_collection.find({"private": False}))
        posts.reverse()
        return posts
    except Exception as e:
        print(f"Error/get_post: {e}")
        return []


def get_posts_by_creator(creator):
    """Return all posts (public and private) created by a specific mentor."""
    try:
        posts = list(post_collection.find({"creator": creator}))
        posts.reverse()
        return posts
    except Exception as e:
        print(f"Error/get_posts_by_creator: {e}")
        return []


def toggle_post_visibility(post_id, creator):
    """Toggle private flag on a mentor post owned by creator."""
    try:
        post = post_collection.find_one({"_id": post_id, "creator": creator})
        if not post:
            return False, None
        new_private = not bool(post.get("private"))
        post_collection.update_one(
            {"_id": post_id, "creator": creator},
            {"$set": {"private": new_private}}
        )
        return True, new_private
    except Exception as e:
        print(f"Error/toggle_post_visibility: {e}")
        return False, None


def delete_post(post_id, creator):
    """Delete a mentor post owned by creator."""
    try:
        res = post_collection.delete_one({"_id": post_id, "creator": creator})
        return res.deleted_count > 0
    except Exception as e:
        print(f"Error/delete_post: {e}")
        return False
