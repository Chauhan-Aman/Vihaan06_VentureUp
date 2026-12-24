import uuid
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_jwt_extended import get_jwt_identity, jwt_required

import models.auth_model as user_db
import models.mentor_model as mentor_db

mentor = Blueprint('mentor', __name__, template_folder="templates")


@mentor.route('/')
def mentor_home():
    posts = mentor_db.get_post()
    mentors = user_db.get_users_by_role('mentor', registered_only=True)
    return render_template('mentor.html', posts=posts, mentors=mentors)


@mentor.route('/addpost', methods=['GET', 'POST'])
@jwt_required(locations='cookies')
def add_blog():
    user = get_jwt_identity()
    if user.get('role') != 'mentor':
        flash("Only mentor accounts can publish mentor posts.", "warning")
        return redirect('/')

    if request.method == 'GET':
        return render_template('add_blog.html', user=user)

    title = (request.form.get('title') or '').strip()
    content = (request.form.get('content') or '').strip()
    if not title or not content:
        return render_template('add_blog.html', user=user, err="Title and content are required.")

    post_id = f"{''.join(title.split())}-{uuid.uuid4().hex[:6]}"
    post_data = {
        "_id": post_id,
        "title": title,
        "content": content,
        "creator": user['sub'],
        "private": request.form.get('private') == 'yes'
    }

    if not mentor_db.add_post(post_data):
        return render_template('add_blog.html', user=user, err="Could not save post.")

    flash("Mentor post published!", "success")
    return redirect(url_for('mentor.mentor_home'))
