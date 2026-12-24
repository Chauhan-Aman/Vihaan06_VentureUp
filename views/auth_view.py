from flask import Blueprint, flash, make_response, redirect, render_template, request, url_for
from flask_jwt_extended import create_access_token, get_jwt_identity, jwt_required
from werkzeug.security import check_password_hash, generate_password_hash

import models.auth_model as user_db
import models.startup_model as startup_db
import tools.image as image

auth = Blueprint("auth", __name__, template_folder="templates")

_VALID_ROLES = {"startup", "mentor", "investor"}


def _verify_password(stored_pass: str, candidate: str) -> bool:
    if not stored_pass or candidate is None:
        return False
    if stored_pass.startswith(("scrypt:", "pbkdf2:")):
        return check_password_hash(stored_pass, candidate)
    return candidate == stored_pass


def _role_form_template(role: str) -> str:
    return {
        "startup": "startup_form.html",
        "mentor": "mentor_form.html",
        "investor": "investor_form.html",
    }[role]


@auth.route("/login", methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        return render_template('login.html')

    username = (request.form.get('username') or '').strip()
    password = request.form.get('password') or ''

    user_data = user_db.get_info(username)
    if user_data and _verify_password(user_data.get('pass', ''), password):
        payload = {
            "sub": username,
            "role": user_data['role']
        }
        access_token = create_access_token(identity=payload)
        flash(f"Welcome back, {username}!", "success")
        resp = make_response(redirect('/'))
        resp.set_cookie('access_token_cookie', access_token)
        print(f"{username} successfully logged-in")
        return resp

    print(f"{username} failed to login")
    return render_template('login.html', err="Invalid username or password")


@auth.route('/logout')
@jwt_required(locations='cookies')
def logout():
    user = get_jwt_identity()

    flash("You have been logged out.", "info")
    resp = make_response(redirect('/'))
    resp.set_cookie('access_token_cookie', '', expires=0)

    print(f"{user['sub']} has successfully logged out!")
    return resp


@auth.route('/signup', methods=['GET', 'POST'])
def signup():
    if request.method == 'GET':
        return render_template('signup.html')

    name = (request.form.get('name') or '').strip()
    username = (request.form.get('username') or '').strip()
    password = request.form.get('password') or ''
    email = (request.form.get('email') or '').strip()
    role = (request.form.get('role') or '').strip()

    if not all([name, username, password, email]) or role not in _VALID_ROLES:
        return render_template('signup.html', err="Please fill in all fields with a valid role.")

    if user_db.get_info(username):
        return render_template('signup.html', err="Username already exists!")

    data = {
        "_id": username,
        "name": name,
        "pass": generate_password_hash(password),
        "email": email,
        "role": role,
        "registration": False
    }

    if not user_db.register(data):
        return render_template('signup.html', err="Unable to create account. Please try again.")

    print(f"New account created: {username}")

    payload = {
        "sub": username,
        "role": role
    }
    access_token = create_access_token(identity=payload)
    flash("Account created! Complete your profile below.", "success")
    resp = make_response(redirect(url_for('auth.register')))
    resp.set_cookie('access_token_cookie', access_token)
    return resp


@auth.route('/register', methods=['GET', 'POST'])
@jwt_required(locations='cookies')
def register():
    user = get_jwt_identity()
    user_data = user_db.get_info(user['sub'])
    if not user_data:
        resp = make_response(redirect(url_for('auth.login')))
        resp.set_cookie('access_token_cookie', '', expires=0)
        return resp

    if user_data.get('registration'):
        return redirect('/')

    role = user.get('role')
    if role not in _VALID_ROLES:
        return redirect('/')

    if request.method == 'GET':
        return render_template(_role_form_template(role), user=user_data)

    if role == 'startup':
        company_logo = request.files.get('logo')
        founder_pfp = request.files.get('founder_pfp')
        name = (request.form.get('name') or '').strip()
        startup_id = ''.join(name.split())

        if not startup_id:
            return render_template('startup_form.html', user=user_data, err="Startup name is required.")
        if startup_db.get_startup(name=startup_id):
            return render_template('startup_form.html', user=user_data, err="A startup with this name already exists.")
        if not company_logo or not company_logo.filename or not founder_pfp or not founder_pfp.filename:
            return render_template('startup_form.html', user=user_data, err="Please upload both company logo and founder photo.")

        logo_upload = image.upload(company_logo, startup_id, 'Startups')
        pfp_upload = image.upload(founder_pfp, user['sub'], 'Users')
        if not logo_upload or not pfp_upload:
            return render_template('startup_form.html', user=user_data, err="Image upload failed. Check Cloudinary config or file format.")

        startup_data = {
            "_id": startup_id,
            "name": name,
            "logo": logo_upload['secure_url'],
            "short_description": request.form.get('short_description'),
            "long_description": request.form.get('long_description'),
            "domain": request.form.get('domain'),
            "url": request.form.get('url'),
            "founded_year": request.form.get('founded_year'),
            "team_size": request.form.get('team_size'),
            "location": request.form.get('location'),
            "pfp": pfp_upload['secure_url'],
            "founder": user['sub'],
            "twitter": request.form.get('twitter'),
            "linkedin": request.form.get('linkedin'),
            "investors": [],
            "mentors": [],
            "requests": []
        }

        if not startup_db.register_startup(startup_data):
            return render_template('startup_form.html', user=user_data, err="Could not save startup profile.")

        user_db.mark_registered(user['sub'])
        flash(f"{name} is now registered!", "success")
        return redirect(url_for('startup.startup_info', startupid=startup_id))

    if role == 'mentor':
        mentor_pfp = request.files.get('mentor_pfp')
        if not mentor_pfp or not mentor_pfp.filename:
            return render_template('mentor_form.html', user=user_data, err="Please upload a profile picture.")

        pfp_upload = image.upload(mentor_pfp, user['sub'], 'Users')
        if not pfp_upload:
            return render_template('mentor_form.html', user=user_data, err="Image upload failed.")

        mentor_data = {
            "domain": request.form.get('domain'),
            "pfp": pfp_upload['secure_url'],
            "twitter": request.form.get('twitter'),
            "linkedin": request.form.get('linkedin'),
            "clients": [],
            "requests": [],
            "posts": [],
            "registration": True
        }

        if not user_db.register_mentor(user['sub'], mentor_data):
            return render_template('mentor_form.html', user=user_data, err="Could not save mentor profile.")
        flash("Mentor profile registered!", "success")
        return redirect(url_for('mentor.mentor_home'))

    investor_pfp = request.files.get('investor_pfp')
    if not investor_pfp or not investor_pfp.filename:
        return render_template('investor_form.html', user=user_data, err="Please upload a profile picture.")

    pfp_upload = image.upload(investor_pfp, user['sub'], 'Users')
    if not pfp_upload:
        return render_template('investor_form.html', user=user_data, err="Image upload failed.")

    investor_data = {
        "domain": request.form.get('domain'),
        "pfp": pfp_upload['secure_url'],
        "twitter": request.form.get('twitter'),
        "linkedin": request.form.get('linkedin'),
        "clients": [],
        "requests": [],
        "registration": True
    }

    if not user_db.register_investor(user['sub'], investor_data):
        return render_template('investor_form.html', user=user_data, err="Could not save investor profile.")
    flash("Investor profile registered!", "success")
    return redirect('/')
