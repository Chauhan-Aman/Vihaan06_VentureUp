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
    featured_startups = startup_db.get_startups()[:3]
    subscribed_status = request.args.get('subscribed')
    return render_template(
        'home.html',
        featured_startups=featured_startups,
        subscribed_status=subscribed_status,
    )


@app.route('/subscribe', methods=['POST'])
def subscribe():
    email = (request.form.get('email') or '').strip().lower()
    if not email or '@' not in email or '.' not in email.split('@')[-1]:
        flash('Please enter a valid email address.', 'danger')
        return redirect(url_for('home', subscribed='invalid') + '#Contact')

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
    return redirect(url_for('home', subscribed=status) + '#Contact')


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

    if user_data.get('role') == 'startup':
        my_startup = startup_db.get_startup(founder=user['sub'])
        if my_startup:
            feed_blogs = _enrich_blogs(startup_db.get_blogs(my_startup['_id']))
    else:
        for sid in user_data.get('clients') or []:
            s_doc = startup_db.get_startup(name=sid)
            if s_doc:
                connected_startups.append(s_doc)
        if user_data.get('role') == 'mentor':
            mentor_posts = [
                p for p in mentor_db.get_post() if p.get('creator') == user['sub']
            ]
        feed_blogs = _enrich_blogs(startup_db.get_all_blogs())[:5]

    incoming = conn_db.get_incoming_requests(user['sub'])
    return render_template(
        'feed.html',
        profile_user=user_data,
        my_startup=my_startup,
        feed_blogs=feed_blogs,
        mentor_posts=mentor_posts,
        sidebar_startups=connected_startups,
        incoming_requests=incoming,
        is_profile_view=True,
    )


# Register blueprints
app.register_blueprint(auth, url_prefix='/auth')
app.register_blueprint(startup, url_prefix='/startup')
app.register_blueprint(mentor, url_prefix='/mentor')
app.register_blueprint(network, url_prefix='/network')


if __name__ == "__main__":
    app.run(debug=True)
