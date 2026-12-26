import uuid
from flask import Blueprint, flash, redirect, render_template, request, url_for
from flask_jwt_extended import get_jwt_identity, jwt_required, verify_jwt_in_request

import models.auth_model as user_db
import models.mentor_model as mentor_db
import models.startup_model as startup_db

mentor = Blueprint('mentor', __name__, template_folder="templates")


@mentor.route('/')
def mentor_home():
    q = (request.args.get('q') or '').strip().lower()
    domain = (request.args.get('domain') or '').strip().lower()

    mentors = user_db.get_users_by_role('mentor', registered_only=True)
    posts = mentor_db.get_post()

    if q:
        mentors = [
            m for m in mentors
            if q in (m.get('name') or '').lower() or q in (m.get('domain') or '').lower()
        ]
        posts = [
            p for p in posts
            if q in (p.get('title') or '').lower()
            or q in (p.get('content') or '').lower()
            or q in (p.get('creator') or '').lower()
        ]
    if domain and domain != 'all':
        mentors = [m for m in mentors if (m.get('domain') or '').lower() == domain]

    connected_partners = set()
    try:
        verify_jwt_in_request(optional=True, locations='cookies')
        ident = get_jwt_identity()
        if ident and isinstance(ident, dict) and ident.get('role') == 'startup':
            my_startup = startup_db.get_startup(founder=ident.get('sub'))
            if my_startup:
                connected_partners = set(my_startup.get('mentors') or [])
    except Exception:
        connected_partners = set()

    return render_template(
        'mentor.html',
        posts=posts,
        mentors=mentors,
        connected_partners=connected_partners,
        search_query=request.args.get('q', ''),
        selected_domain=domain,
    )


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


@mentor.route('/post/<post_id>/toggle', methods=['POST'])
@jwt_required(locations='cookies')
def toggle_post(post_id):
    user = get_jwt_identity()
    ok, is_private = mentor_db.toggle_post_visibility(post_id, user['sub'])
    if ok:
        flash(f"Post is now {'private' if is_private else 'public'}.", "info")
    else:
        flash("Could not update post visibility.", "warning")
    return redirect(url_for('profile'))


@mentor.route('/post/<post_id>/delete', methods=['POST'])
@jwt_required(locations='cookies')
def delete_post(post_id):
    user = get_jwt_identity()
    if mentor_db.delete_post(post_id, user['sub']):
        flash("Mentor post deleted.", "info")
    else:
        flash("Could not delete mentor post.", "warning")
    return redirect(url_for('profile'))
