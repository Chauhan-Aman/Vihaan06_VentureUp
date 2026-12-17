from datetime import timedelta

from flask import Flask, make_response, redirect, render_template, url_for
from flask_jwt_extended import (
    JWTManager,
    get_jwt_identity,
    jwt_required,
    verify_jwt_in_request,
)

import config.secrets as secrets
import models.auth_model as user_db
from views.auth_view import auth
from views.mentor_view import mentor
from views.startup_view import startup

app = Flask(__name__)
app.secret_key = secrets.APP_SECRET
app.config['JWT_SECRET_KEY'] = secrets.JWT_SECRET
app.config['JWT_ACCESS_TOKEN_EXPIRES'] = timedelta(hours=4)
app.config['JWT_COOKIE_CSRF_PROTECT'] = False

jwt = JWTManager(app)


@jwt.unauthorized_loader
def custom_unauthorized_response(_err):
    return redirect(url_for('auth.login'))


@jwt.expired_token_loader
def custom_expired_token_response(jwt_header, jwt_payload):
    resp = make_response(redirect(url_for('auth.login')))
    resp.set_cookie('access_token_cookie', '', expires=0)
    return resp


@jwt.invalid_token_loader
def custom_invalid_token_response(_err):
    resp = make_response(redirect(url_for('auth.login')))
    resp.set_cookie('access_token_cookie', '', expires=0)
    return resp


@app.context_processor
def inject_current_user():
    current_user = None
    registered = False
    try:
        verify_jwt_in_request(optional=True, locations='cookies')
        current_user = get_jwt_identity()
        if current_user and isinstance(current_user, dict):
            user_data = user_db.get_info(current_user.get('sub'))
            registered = bool(user_data and user_data.get('registration'))
    except Exception:
        current_user = None
    return {
        "current_user": current_user,
        "current_user_registered": registered,
    }


@app.route('/')
def home():
    return render_template('home.html')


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
    return render_template('feed.html', profile_user=user_data)


# Register blueprints
app.register_blueprint(auth, url_prefix='/auth')
app.register_blueprint(startup, url_prefix='/startup')
app.register_blueprint(mentor, url_prefix='/mentor')


if __name__ == "__main__":
    app.run(debug=True)
