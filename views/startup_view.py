from datetime import datetime
import uuid
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_jwt_extended import get_jwt_identity, jwt_required, verify_jwt_in_request

import models.auth_model as user_db
import models.mentor_model as mentor_db
import models.startup_model as startup_db

startup = Blueprint('startup', __name__, template_folder="templates")


def _enrich_blogs(blogs):
    startup_map = {s['_id']: s for s in startup_db.get_startups()}
    enriched = []
    for b in blogs:
        comp = startup_map.get(b.get('company')) or {}
        enriched.append({
            **b,
            "company_name": comp.get('name', b.get('company', 'Unknown')),
            "company_logo": comp.get('logo', url_for('static', filename='img/Company-logo.png')),
        })
    return enriched


@startup.route('/')
def startup_home():
    startups = startup_db.get_startups()
    return render_template('startups.html', startups=startups)


@startup.route('/feed')
def feed():
    q = (request.args.get('q') or '').strip().lower()
    all_blogs = _enrich_blogs(startup_db.get_all_blogs())
    if q:
        all_blogs = [
            b for b in all_blogs
            if q in (b.get('title') or '').lower()
            or q in (b.get('content') or '').lower()
            or q in (b.get('company_name') or '').lower()
        ]

    mentor_posts = mentor_db.get_post()
    if q:
        mentor_posts = [
            p for p in mentor_posts
            if q in (p.get('title') or '').lower() or q in (p.get('content') or '').lower()
        ]

    startups = startup_db.get_startups()

    profile_user = None
    try:
        verify_jwt_in_request(optional=True, locations='cookies')
        ident = get_jwt_identity()
        if ident and isinstance(ident, dict):
            profile_user = user_db.get_info(ident.get('sub'))
    except Exception:
        profile_user = None

    return render_template(
        'feed.html',
        profile_user=profile_user,
        feed_blogs=all_blogs,
        mentor_posts=mentor_posts,
        sidebar_startups=startups[:6],
        search_query=request.args.get('q', ''),
        is_profile_view=False,
    )


@startup.route('/<startupid>')
def startup_info(startupid):
    startup_data = startup_db.get_startup(name=startupid)
    if not startup_data:
        abort(404)

    founder = user_db.get_info(startup_data.get('founder')) or {
        "name": startup_data.get('founder', 'Unknown')
    }
    blogs = startup_db.get_blogs(startupid)
    mentors = [
        m for m in (user_db.get_info(uid) for uid in (startup_data.get('mentors') or [])) if m
    ]
    investors = [
        inv for inv in (user_db.get_info(uid) for uid in (startup_data.get('investors') or [])) if inv
    ]
    return render_template(
        'startup.html',
        startup=startup_data,
        founder=founder,
        blogs=blogs,
        connected_mentors=mentors,
        connected_investors=investors,
    )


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

    flash("Blog post published!", "success")
    return redirect(url_for('startup.blog', blogid=blog_id))


@startup.route('/blog/<blogid>')
def blog(blogid):
    blog_data = startup_db.get_blog(blogid)
    if not blog_data:
        abort(404)

    startup_db.increment_blog_views(blogid)
    blog_data = startup_db.get_blog(blogid) or blog_data

    company_data = startup_db.get_startup(name=blog_data.get('company')) or {
        "name": blog_data.get('company', 'Unknown'),
        "logo": url_for('static', filename='img/Company-logo.png'),
    }

    q = (request.args.get('q') or '').strip().lower()
    other_blogs = [b for b in _enrich_blogs(startup_db.get_all_blogs()) if b.get('_id') != blogid]
    if q:
        other_blogs = [
            b for b in other_blogs
            if q in (b.get('title') or '').lower() or q in (b.get('content') or '').lower()
        ]

    return render_template(
        'blog.html',
        blog=blog_data,
        company=company_data,
        more_blogs=other_blogs[:6],
        search_query=request.args.get('q', ''),
    )


@startup.route('/blog/<blogid>/like', methods=['POST'])
@jwt_required(locations='cookies')
def toggle_like(blogid):
    if not startup_db.get_blog(blogid):
        abort(404)
    user = get_jwt_identity()
    startup_db.toggle_blog_like(blogid, user['sub'])
    return redirect(url_for('startup.blog', blogid=blogid))


@startup.route('/blog/<blogid>/comment', methods=['POST'])
@jwt_required(locations='cookies')
def add_comment(blogid):
    if not startup_db.get_blog(blogid):
        abort(404)
    user = get_jwt_identity()
    text = (request.form.get('comment') or '').strip()
    if text:
        startup_db.add_blog_comment(blogid, user['sub'], text)
        flash("Comment added.", "success")
    return redirect(url_for('startup.blog', blogid=blogid) + '#Comments')
