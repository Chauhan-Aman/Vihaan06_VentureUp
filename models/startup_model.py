from datetime import datetime
from models import startup_dbs

startup_collection = startup_dbs['startup']
blog_collection = startup_dbs['blogs']


def register_startup(startup_data):
    """Insert a startup document."""
    try:
        startup_collection.insert_one(startup_data)
        return True
    except Exception as e:
        print(f"Error/register_startup: {e}")
        return False


def get_startup(name=False, founder=False):
    """Fetch a single startup by _id or founder username."""
    if name:
        try:
            return startup_collection.find_one({"_id": name})
        except Exception as e:
            print(f"Error/get_startup/name: {e}")
            return None

    if founder:
        try:
            return startup_collection.find_one({"founder": founder})
        except Exception as e:
            print(f"Error/get_startup/founder: {e}")
            return None

    return None


def update_startup(startup_id, fields):
    """Update editable startup fields."""
    try:
        startup_collection.update_one({"_id": startup_id}, {"$set": fields})
        return True
    except Exception as e:
        print(f"Error/update_startup: {e}")
        return False


def add_connection(startup_id, role, username):
    """Add an accepted mentor or investor username to a startup document."""
    field = "mentors" if role == "mentor" else "investors"
    try:
        startup_collection.update_one(
            {"_id": startup_id},
            {"$addToSet": {field: username}}
        )
        return True
    except Exception as e:
        print(f"Error/add_connection: {e}")
        return False


def get_blogs(company_id):
    """Return blogs written by a startup ordered newest first."""
    try:
        blogs = list(blog_collection.find({"company": company_id}))
        blogs.reverse()
        return blogs
    except Exception as e:
        print(f"Error/get_blogs: {e}")
        return []


def get_all_blogs():
    """Return all startup blogs ordered newest first."""
    try:
        blogs = list(blog_collection.find({}))
        blogs.reverse()
        return blogs
    except Exception as e:
        print(f"Error/get_all_blogs: {e}")
        return []


def add_blog(blog_data):
    """Insert a startup blog post."""
    data = {
        "views": 0,
        "liked_by": [],
        "comments": [],
        **blog_data,
    }
    try:
        blog_collection.insert_one(data)
        return True
    except Exception as e:
        print(f"Error/add_blog: {e}")
        return False


def get_blog(blogid):
    """Fetch a single blog post by _id."""
    try:
        return blog_collection.find_one({"_id": blogid})
    except Exception as e:
        print(f"Error/get_blog: {e}")
        return None


def delete_blog(blogid, company_id):
    """Delete a blog post owned by company_id."""
    try:
        res = blog_collection.delete_one({"_id": blogid, "company": company_id})
        return res.deleted_count > 0
    except Exception as e:
        print(f"Error/delete_blog: {e}")
        return False


def increment_blog_views(blogid):
    """Increment view count for a blog post."""
    try:
        blog_collection.update_one({"_id": blogid}, {"$inc": {"views": 1}})
    except Exception as e:
        print(f"Error/increment_blog_views: {e}")


def toggle_blog_like(blogid, username):
    """Toggle like for username on a blog post; returns updated liked state."""
    try:
        blog_doc = blog_collection.find_one({"_id": blogid})
        if not blog_doc:
            return False
        liked_by = blog_doc.get("liked_by") or []
        if username in liked_by:
            blog_collection.update_one({"_id": blogid}, {"$pull": {"liked_by": username}})
            return False
        blog_collection.update_one({"_id": blogid}, {"$addToSet": {"liked_by": username}})
        return True
    except Exception as e:
        print(f"Error/toggle_blog_like: {e}")
        return False


def add_blog_comment(blogid, author, text):
    """Append a comment to a blog post."""
    comment = {
        "author": author,
        "text": text,
        "date": datetime.today().strftime("%Y-%m-%d %H:%M"),
    }
    try:
        blog_collection.update_one({"_id": blogid}, {"$push": {"comments": comment}})
        return True
    except Exception as e:
        print(f"Error/add_blog_comment: {e}")
        return False


def get_startups():
    """Return all registered startups ordered newest first."""
    try:
        startups = list(startup_collection.find({}))
        startups.reverse()
        return startups
    except Exception as e:
        print(f"Error/get_startups: {e}")
        return []
