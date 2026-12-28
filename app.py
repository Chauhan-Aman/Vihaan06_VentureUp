from datetime import timedelta

from flask import Flask, flash, make_response, redirect, render_template, request, url_for
from flask_jwt_extended import (
    JWTManager,
    get_jwt_identity,
    jwt_required,
    verify_jwt_in_request,
)

import config.secrets as secrets
import models.auth_model as user_db
import models.connection_model as conn_db
import models.mentor_model as mentor_db
import models.startup_model as startup_db
import tools.image as image
from views.auth_view import auth
from views.mentor_view import mentor
from views.network_view import network
from views.startup_view import startup, _enrich_blogs

app = Flask(__name__)
app.secret_key = secrets.APP_SECRET
app.config['JWT_SECRET_KEY'] = secrets.JWT_SECRET
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=4)
app.config['JWT_COOKIE_CSRF_PROTECT'] = False

jwt = JWTManager(app)


@jwt.unauthorized_loader
def custom_unauthorized_response(_err):
    flash('Please log in to continue.', 'warning')
    return redirect(url_for('auth.login'))


@jwt.expired_token_loader
def custom_expired_token_response(jwt_header, jwt_payload):
    flash('Your session expired. Please log in again.', 'warning')
    resp = make_response(redirect(url_for('auth.login')))
    resp.set_cookie('access_token_cookie', '', expires=0)
    return resp


@jwt.invalid_token_loader
def custom_invalid_token_response(_err):
    flash('Invalid session token. Please log in again.', 'warning')
    resp = make_response(redirect(url_for('auth.login')))
    resp.set_cookie('access_token_cookie', '', expires=0)
    return resp


@app.errorhandler(404)
def page_not_found(_err):
    return render_template('404.html'), 404


@app.errorhandler(500)
def internal_server_error(_err):
    return render_template('500.html'), 500


@app.context_processor
def inject_current_user():
    current_user = None
    registered = False
    pending_count = 0
    try:
        verify_jwt_in_request(optional=True, locations='cookies')
        current_user = get_jwt_identity()
        if current_user and isinstance(current_user, dict):
            user_data = user_db.get_info(current_user.get('sub'))
            registered = bool(user_data and user_data.get('registration'))
            pending_count = conn_db.count_pending_incoming(current_user.get('sub'))
    except Exception:
        current_user = None
    return {
        "current_user": current_user,
        "current_user_registered": registered,
        "pending_requests_count": pending_count,
    }


@app.route('/')
def home():
    all_startups = startup_db.get_startups()
    all_blogs = startup_db.get_all_blogs()
    all_posts = mentor_db.get_post()
    stats = {
        "startups": len(all_startups),
        "mentors": len(user_db.get_users_by_role('mentor')),
        "investors": len(user_db.get_users_by_role('investor')),
        "updates": len(all_blogs) + len(all_posts),
    }
    return render_template(
        'home.html',
        featured_startups=all_startups[:3],
        recent_updates=_enrich_blogs(all_blogs)[:3],
        stats=stats,
        subscribed_status=request.args.get('subscribed'),
    )


@app.route('/about')
def about():
    stats = {
        "startups": len(startup_db.get_startups()),
        "mentors": len(user_db.get_users_by_role('mentor')),
        "investors": len(user_db.get_users_by_role('investor')),
        "updates": len(startup_db.get_all_blogs()) + len(mentor_db.get_post()),
    }
    return render_template('about.html', stats=stats)


@app.route('/contact', methods=['GET', 'POST'])
def contact():
    if request.method == 'POST':
        name = (request.form.get('name') or '').strip()
        email = (request.form.get('email') or '').strip()
        subject = (request.form.get('subject') or '').strip()
        message = (request.form.get('message') or '').strip()
        if not all([name, email, subject, message]) or '@' not in email:
            flash('Please complete all fields with a valid email address.', 'danger')
            return render_template('contact.html', form_data=request.form)

        if user_db.save_contact_message(name, email, subject, message):
            flash('Message received! Our team will get back to you soon.', 'success')
            return redirect(url_for('contact'))
        flash('Could not send your message right now.', 'danger')

    return render_template('contact.html', subscribed_status=request.args.get('subscribed'))


@app.route('/subscribe', methods=['POST'])
def subscribe():
    email = (request.form.get('email') or '').strip().lower()
    next_page = request.form.get('next_page')
    target_endpoint = 'contact' if next_page == 'contact' else 'home'

    if not email or '@' not in email or '.' not in email.split('@')[-1]:
        flash('Please enter a valid email address.', 'danger')
        return redirect(url_for(target_endpoint, subscribed='invalid'))

    ok, already = user_db.add_subscriber(email)
    if ok and already:
        flash('You are already subscribed to the mailing list.', 'info')
        status = 'exists'
    elif ok:
        flash('Subscribed to VentureUp updates!', 'success')
        status = 'ok'
    else:
        flash('Could not subscribe right now.', 'danger')
        status = 'invalid'
    return redirect(url_for(target_endpoint, subscribed=status))


@app.route('/profile')
@jwt_required(locations='cookies')
def profile():
    user = get_jwt_identity()
    user_data = user_db.get_info(user['sub'])
    if not user_data:
        resp = make_response(redirect(url_for('auth.login')))
        resp.set_cookie('access_token_cookie', '', expires=0)
        return resp
    if not user_data.get('registration'):
        return redirect(url_for('auth.register'))

    my_startup = None
    connected_startups = []
    feed_blogs = []
    mentor_posts = []
    recommended_matches = []
    analytics = {}

    if user_data.get('role') == 'startup':
        my_startup = startup_db.get_startup(founder=user['sub'])
        if my_startup:
            raw_blogs = startup_db.get_blogs(my_startup['_id'])
            feed_blogs = _enrich_blogs(raw_blogs)
            connected_ids = set(my_startup.get('mentors') or []) | set(my_startup.get('investors') or [])
            domain = (my_startup.get('domain') or '').strip().lower()
            for role_name in ('mentor', 'investor'):
                for candidate in user_db.get_users_by_role(role_name):
                    if candidate['_id'] in connected_ids:
                        continue
                    if domain and (candidate.get('domain') or '').strip().lower() == domain:
                        recommended_matches.append(candidate)
            analytics = {
                "blogs": len(raw_blogs),
                "views": sum(b.get('views', 0) for b in raw_blogs),
                "likes": sum(len(b.get('liked_by') or []) for b in raw_blogs),
                "comments": sum(len(b.get('comments') or []) for b in raw_blogs),
                "connections": len(connected_ids),
            }
    else:
        client_ids = set(user_data.get('clients') or [])
        for sid in user_data.get('clients') or []:
            s_doc = startup_db.get_startup(name=sid)
            if s_doc:
                connected_startups.append(s_doc)

        domain = (user_data.get('domain') or '').strip().lower()
        for s_doc in startup_db.get_startups():
            if s_doc['_id'] in client_ids:
                continue
            if domain and (s_doc.get('domain') or '').strip().lower() == domain:
                recommended_matches.append(s_doc)

        if user_data.get('role') == 'mentor':
            mentor_posts = mentor_db.get_posts_by_creator(user['sub'])
        feed_blogs = _enrich_blogs(startup_db.get_all_blogs())[:5]
        analytics = {
            "connections": len(connected_startups),
            "posts": len(mentor_posts),
            "matches": len(recommended_matches),
        }

    incoming = conn_db.get_incoming_requests(user['sub'])
    return render_template(
        'feed.html',
        profile_user=user_data,
        my_startup=my_startup,
        feed_blogs=feed_blogs,
        mentor_posts=mentor_posts,
        sidebar_startups=connected_startups,
        incoming_requests=incoming,
        analytics=analytics,
        recommended_matches=recommended_matches[:4],
        is_profile_view=True,
    )


@app.route('/profile/edit', methods=['GET', 'POST'])
@jwt_required(locations='cookies')
def edit_profile():
    user = get_jwt_identity()
    user_data = user_db.get_info(user['sub'])
    if not user_data:
        return redirect(url_for('auth.login'))
    if not user_data.get('registration'):
        return redirect(url_for('auth.register'))

    my_startup = startup_db.get_startup(founder=user['sub']) if user_data.get('role') == 'startup' else None

    if request.method == 'GET':
        return render_template('edit_profile.html', user=user_data, startup=my_startup)

    name = (request.form.get('name') or '').strip()
    email = (request.form.get('email') or '').strip()
    domain = (request.form.get('domain') or '').strip()
    twitter = (request.form.get('twitter') or '').strip()
    linkedin = (request.form.get('linkedin') or '').strip()

    if not name or not email:
        return render_template('edit_profile.html', user=user_data, startup=my_startup, err="Name and email are required.")

    user_updates = {
        "name": name,
        "email": email,
        "domain": domain,
        "twitter": twitter,
        "linkedin": linkedin,
    }
    pfp_file = request.files.get('pfp')
    if pfp_file and pfp_file.filename:
        pfp_upload = image.upload(pfp_file, user['sub'], 'Users')
        if not pfp_upload:
            return render_template('edit_profile.html', user=user_data, startup=my_startup, err="Profile image upload failed.")
        user_updates["pfp"] = pfp_upload['secure_url']
        if my_startup:
            startup_db.update_startup(my_startup['_id'], {"pfp": pfp_upload['secure_url']})

    user_db.update_profile(user['sub'], user_updates)

    if my_startup:
        startup_updates = {
            "short_description": (request.form.get('short_description') or '').strip(),
            "long_description": (request.form.get('long_description') or '').strip(),
            "domain": domain,
            "url": (request.form.get('url') or '').strip(),
            "founded_year": (request.form.get('founded_year') or '').strip(),
            "team_size": (request.form.get('team_size') or '').strip(),
            "location": (request.form.get('location') or '').strip(),
            "twitter": twitter,
            "linkedin": linkedin,
        }
        logo_file = request.files.get('logo')
        if logo_file and logo_file.filename:
            logo_upload = image.upload(logo_file, my_startup['_id'], 'Startups')
            if not logo_upload:
                return render_template('edit_profile.html', user=user_data, startup=my_startup, err="Logo upload failed.")
            startup_updates["logo"] = logo_upload['secure_url']
        startup_db.update_startup(my_startup['_id'], startup_updates)

    flash("Profile updated successfully!", "success")
    return redirect(url_for('profile'))


# Register blueprints
app.register_blueprint(auth, url_prefix='/auth')
app.register_blueprint(startup, url_prefix='/startup')
app.register_blueprint(mentor, url_prefix='/mentor')
app.register_blueprint(network, url_prefix='/network')


if __name__ == "__main__":
    app.run(debug=True)
