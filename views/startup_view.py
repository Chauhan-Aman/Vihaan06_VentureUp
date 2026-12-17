from datetime import datetime
import uuid
from flask import Blueprint, abort, redirect, render_template, request, url_for
from flask_jwt_extended import get_jwt_identity, jwt_required

import models.auth_model as user_db
import models.startup_model as startup_db

startup = Blueprint('startup', __name__, template_folder="templates")


@startup.route('/')
def startup_home():
    startups = startup_db.get_startups()
    return render_template('startups.html', startups=startups)


@startup.route('/feed')
def feed():
    return render_template('feed.html')


@startup.route('/<startupid>')
def startup_info(startupid):
    startup_data = startup_db.get_startup(name=startupid)
    if not startup_data:
        abort(404)

    founder = user_db.get_info(startup_data.get('founder')) or {
        "name": startup_data.get('founder', 'Unknown')
    }
    blogs = startup_db.get_blogs(startupid)
    return render_template('startup.html', startup=startup_data, founder=founder, blogs=blogs)


@startup.route('/addblog', methods=['GET', 'POST'])
@jwt_required(locations='cookies')
def add_blog():
    user = get_jwt_identity()
    company_doc = startup_db.get_startup(founder=user['sub'])
    if not company_doc:
        if user.get('role') == 'startup':
            return redirect(url_for('auth.register'))
        return redirect(url_for('startup.startup_home'))

    company = company_doc['_id']

    if request.method == 'GET':
        return render_template('create_blog.html', company=company)

    title = (request.form.get('title') or '').strip()
    content = (request.form.get('content') or '').strip()
    if not title or not content:
        return render_template('create_blog.html', company=company, err="Title and content are required.")

    base_id = ''.join(title.split()) or 'blog'
    blog_id = base_id if not startup_db.get_blog(base_id) else f"{base_id}-{uuid.uuid4().hex[:6]}"

    blog_data = {
        "_id": blog_id,
        "title": title,
        "date": datetime.today().strftime('%Y-%m-%d'),
        "content": content,
        "company": company
    }

    if not startup_db.add_blog(blog_data):
        return render_template('create_blog.html', company=company, err="Could not publish blog.")

    return redirect(url_for('startup.blog', blogid=blog_id))


@startup.route('/blog/<blogid>')
def blog(blogid):
    blog_data = startup_db.get_blog(blogid)
    if not blog_data:
        abort(404)

    company_data = startup_db.get_startup(name=blog_data.get('company')) or {
        "name": blog_data.get('company', 'Unknown'),
        "logo": url_for('static', filename='img/Company-logo.png'),
    }
    return render_template('blog.html', blog=blog_data, company=company_data)
