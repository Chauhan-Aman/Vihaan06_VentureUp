from urllib.parse import quote_plus
from flask import Blueprint, abort, flash, redirect, render_template, request, url_for
from flask_jwt_extended import get_jwt_identity, jwt_required, verify_jwt_in_request

import models.auth_model as user_db
import models.connection_model as conn_db
import models.startup_model as startup_db

network = Blueprint('network', __name__, template_folder="templates")


def _safe_next_url(candidate: str | None, fallback: str) -> str:
    if candidate and candidate.startswith('/') and not candidate.startswith('//'):
        return candidate
    return fallback


@network.route('/investors')
def investors_directory():
    q = (request.args.get('q') or '').strip().lower()
    domain = (request.args.get('domain') or '').strip().lower()
    investors = user_db.get_users_by_role('investor', registered_only=True)
    if q:
        investors = [
            inv for inv in investors
            if q in (inv.get('name') or '').lower() or q in (inv.get('domain') or '').lower()
        ]
    if domain and domain != 'all':
        investors = [inv for inv in investors if (inv.get('domain') or '').lower() == domain]

    connected_partners = set()
    try:
        verify_jwt_in_request(optional=True, locations='cookies')
        ident = get_jwt_identity()
        if ident and isinstance(ident, dict) and ident.get('role') == 'startup':
            my_startup = startup_db.get_startup(founder=ident.get('sub'))
            if my_startup:
                connected_partners = set(my_startup.get('investors') or [])
    except Exception:
        connected_partners = set()

    return render_template(
        'investors.html',
        investors=investors,
        connected_partners=connected_partners,
        search_query=request.args.get('q', ''),
        selected_domain=domain,
    )


@network.route('/requests')
@jwt_required(locations='cookies')
def requests_inbox():
    user = get_jwt_identity()
    user_data = user_db.get_info(user['sub'])
    if not user_data:
        return redirect(url_for('auth.login'))
    if not user_data.get('registration'):
        return redirect(url_for('auth.register'))

    incoming = conn_db.get_incoming_requests(user['sub'])
    outgoing = conn_db.get_outgoing_requests(user['sub'])
    startup_logos = {s['_id']: s.get('logo') for s in startup_db.get_startups()}
    for req_list in (incoming, outgoing):
        for r in req_list:
            r['startup_logo'] = startup_logos.get(r.get('startup_id'))
    req_stats = {
        "pending": sum(1 for r in incoming if r.get('status') == 'pending'),
        "accepted": sum(1 for r in incoming + outgoing if r.get('status') == 'accepted'),
        "sent": len(outgoing),
    }
    status_msg = request.args.get('msg')
    return render_template(
        'requests.html',
        user=user_data,
        incoming=incoming,
        outgoing=outgoing,
        req_stats=req_stats,
        status_msg=status_msg,
    )


@network.route('/request', methods=['POST'])
@jwt_required(locations='cookies')
def send_request():
    user = get_jwt_identity()
    sender = user_db.get_info(user['sub'])
    if not sender or not sender.get('registration'):
        return redirect(url_for('auth.register'))

    sender_role = sender.get('role')
    message = (request.form.get('message') or '').strip()
    next_url = _safe_next_url(request.form.get('next'), url_for('network.requests_inbox'))

    if sender_role == 'startup':
        startup_doc = startup_db.get_startup(founder=user['sub'])
        target_username = (request.form.get('target_user') or '').strip()
        target_user = user_db.get_info(target_username)
        if not startup_doc or not target_user or target_user.get('role') not in {'mentor', 'investor'}:
            return redirect(url_for('network.requests_inbox', msg='Invalid connection target.'))

        existing_list = startup_doc.get('mentors' if target_user['role'] == 'mentor' else 'investors') or []
        if target_username in existing_list:
            return redirect(url_for('network.requests_inbox', msg='Already connected.'))

        ok, info = conn_db.create_request(
            from_user=user['sub'],
            from_role='startup',
            to_user=target_username,
            to_role=target_user['role'],
            startup_id=startup_doc['_id'],
            startup_name=startup_doc['name'],
            message=message,
        )
        msg = 'Request sent!' if ok else info
        flash(msg, 'success' if ok else 'warning')
        sep = '&' if '?' in next_url else '?'
        return redirect(f"{next_url}{sep}msg={quote_plus(msg)}")

    if sender_role in {'mentor', 'investor'}:
        startup_id = (request.form.get('startup_id') or '').strip()
        startup_doc = startup_db.get_startup(name=startup_id)
        if not startup_doc:
            abort(404)

        founder_username = startup_doc.get('founder')
        if not founder_username or founder_username == user['sub']:
            return redirect(url_for('startup.startup_info', startupid=startup_id))

        existing_list = startup_doc.get('mentors' if sender_role == 'mentor' else 'investors') or []
        if user['sub'] in existing_list:
            return redirect(url_for('network.requests_inbox', msg='Already connected.'))

        ok, info = conn_db.create_request(
            from_user=user['sub'],
            from_role=sender_role,
            to_user=founder_username,
            to_role='startup',
            startup_id=startup_doc['_id'],
            startup_name=startup_doc['name'],
            message=message,
        )
        msg = 'Connection request sent!' if ok else info
        flash(msg, 'success' if ok else 'warning')
        return redirect(url_for('network.requests_inbox', msg=msg))

    return redirect(next_url)


@network.route('/respond/<req_id>', methods=['POST'])
@jwt_required(locations='cookies')
def respond_request(req_id):
    user = get_jwt_identity()
    req_doc = conn_db.get_request(req_id)
    if not req_doc:
        abort(404)

    if req_doc.get('to_user') != user['sub'] or req_doc.get('status') != 'pending':
        return redirect(url_for('network.requests_inbox', msg='Unauthorized or already processed.'))

    action = (request.form.get('action') or '').strip().lower()
    if action == 'accept':
        if req_doc.get('from_role') == 'startup':
            partner_user = req_doc['to_user']
            partner_role = req_doc['to_role']
        else:
            partner_user = req_doc['from_user']
            partner_role = req_doc['from_role']

        startup_db.add_connection(req_doc['startup_id'], partner_role, partner_user)
        user_db.add_client(partner_user, req_doc['startup_id'])
        conn_db.update_request_status(req_id, 'accepted')
        flash('Connection accepted!', 'success')
        return redirect(url_for('network.requests_inbox', msg='Connection accepted.'))

    if action == 'decline':
        conn_db.update_request_status(req_id, 'declined')
        flash('Request declined.', 'info')
        return redirect(url_for('network.requests_inbox', msg='Request declined.'))

    return redirect(url_for('network.requests_inbox'))
