from datetime import datetime
import uuid
from flask import Blueprint, abort, flash, jsonify, redirect, render_template, request, url_for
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
    all_startups = startup_db.get_startups()
    all_blogs = startup_db.get_all_blogs()
    blog_counts = {}
    for b in all_blogs:
        cid = b.get('company')
        if cid:
            blog_counts[cid] = blog_counts.get(cid, 0) + 1

    enriched = []
    for s in all_startups:
        partners = len(s.get('mentors') or []) + len(s.get('investors') or [])
        enriched.append({
            **s,
            "blog_count": blog_counts.get(s['_id'], 0),
            "partner_count": partners,
        })

    q = (request.args.get('q') or '').strip().lower()
    selected_domain = (request.args.get('domain') or '').strip().lower()
    sort_by = (request.args.get('sort') or 'newest').strip().lower()

    filtered = enriched
    if q:
        filtered = [
            s for s in filtered
            if q in (s.get('name') or '').lower()
            or q in (s.get('short_description') or '').lower()
            or q in (s.get('domain') or '').lower()
            or q in (s.get('location') or '').lower()
        ]
    if selected_domain and selected_domain != 'all':
        filtered = [s for s in filtered if (s.get('domain') or '').lower() == selected_domain]

    if sort_by == 'az':
        filtered.sort(key=lambda s: (s.get('name') or '').lower())
    elif sort_by == 'connected':
        filtered.sort(key=lambda s: (s['partner_count'], s['blog_count']), reverse=True)

    return render_template(
        'startups.html',
        startups=filtered,
        total_startups=len(enriched),
        search_query=request.args.get('q', ''),
        selected_domain=selected_domain,
        sort_by=sort_by,
    )


@startup.route('/feed')
def feed():
    q = (request.args.get('q') or '').strip().lower()
    feed_type = (request.args.get('type') or 'all').strip().lower()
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

    if feed_type == 'startups':
        mentor_posts = []
    elif feed_type == 'mentors':
        all_blogs = []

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
        feed_type=feed_type,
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
    startup_stats = {
        "blogs": len(blogs),
        "views": sum(b.get('views', 0) for b in blogs),
        "likes": sum(len(b.get('liked_by') or []) for b in blogs),
        "partners": len(mentors) + len(investors),
    }

    is_owner = False
    try:
        verify_jwt_in_request(optional=True, locations='cookies')
        ident = get_jwt_identity()
        is_owner = bool(ident and isinstance(ident, dict) and ident.get('sub') == startup_data.get('founder'))
    except Exception:
        is_owner = False

    return render_template(
        'startup.html',
        startup=startup_data,
        founder=founder,
        blogs=blogs,
        connected_mentors=mentors,
        connected_investors=investors,
        startup_stats=startup_stats,
        is_owner=is_owner,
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
    liked = startup_db.toggle_blog_like(blogid, user['sub'])
    if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        updated = startup_db.get_blog(blogid) or {}
        return jsonify({
            "liked": liked,
            "likes_count": len(updated.get('liked_by') or []),
        })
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
        if request.headers.get('X-Requested-With') == 'XMLHttpRequest':
            updated = startup_db.get_blog(blogid) or {}
            comments = updated.get('comments') or []
            return jsonify({
                "comment": comments[-1] if comments else None,
                "comments_count": len(comments),
            })
        flash("Comment added.", "success")
    elif request.headers.get('X-Requested-With') == 'XMLHttpRequest':
        return jsonify({"error": "Comment cannot be empty."}), 400
    return redirect(url_for('startup.blog', blogid=blogid) + '#Comments')


@startup.route('/blog/<blogid>/delete', methods=['POST'])
@jwt_required(locations='cookies')
def delete_blog(blogid):
    user = get_jwt_identity()
    company_doc = startup_db.get_startup(founder=user['sub'])
    if not company_doc:
        return redirect(url_for('profile'))

    if startup_db.delete_blog(blogid, company_doc['_id']):
        flash("Blog post deleted.", "info")
    else:
        flash("Could not delete blog post.", "warning")
    return redirect(url_for('profile'))
