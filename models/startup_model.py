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


def get_blogs(company_id):
    """Return blogs written by a startup."""
    try:
        return list(blog_collection.find({"company": company_id}))
    except Exception as e:
        print(f"Error/get_blogs: {e}")
        return []


def add_blog(blog_data):
    """Insert a startup blog post."""
    try:
        blog_collection.insert_one(blog_data)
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


def get_startups():
    """Return all registered startups."""
    try:
        return list(startup_collection.find({}))
    except Exception as e:
        print(f"Error/get_startups: {e}")
        return []
