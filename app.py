from flask import Flask, render_template, request, redirect, url_for, jsonify, send_file
from flask_sqlalchemy import SQLAlchemy
from flask_bcrypt import Bcrypt
from functools import wraps
from datetime import datetime, timedelta
import jwt
import re
import random
import string
import os
from werkzeug.utils import secure_filename

app = Flask(__name__)
app.config['SECRET_KEY'] = 'rehan-super-secret-key-2026'
app.config['SQLALCHEMY_DATABASE_URI'] = 'sqlite:///rehan_panel.db'
app.config['SQLALCHEMY_TRACK_MODIFICATIONS'] = False
app.config['JWT_EXPIRATION_HOURS'] = 24
app.config['UPLOAD_FOLDER'] = os.path.join(app.root_path, 'static', 'uploads')
app.config['MAX_CONTENT_LENGTH'] = 8 * 1024 * 1024
ALLOWED_SCREENSHOT_EXTENSIONS = {'png', 'jpg', 'jpeg', 'webp'}
UPI_ID = '9304931883@fam'
UPI_NAME = 'GOD GLORY BOT'
REFERRAL_REWARD_BASIC = 1
REFERRAL_REWARD_PREMIUM = 0

db = SQLAlchemy(app)
bcrypt = Bcrypt(app)

# ============================================
# Database Models
# ============================================


class SiteSetting(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    maintenance_mode = db.Column(db.Boolean, default=False)
    notice_text = db.Column(db.String(500), default='')
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    def to_dict(self):
        return {
            'maintenance_mode': self.maintenance_mode,
            'notice_text': self.notice_text or '',
            'updated_at': self.updated_at.isoformat() if self.updated_at else None
        }

class User(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(80), unique=True, nullable=False)
    email = db.Column(db.String(120), unique=True, nullable=False)
    password_hash = db.Column(db.String(200), nullable=False)
    basic_credits = db.Column(db.Integer, default=0)
    premium_credits = db.Column(db.Integer, default=0)
    role = db.Column(db.String(20), default='user')
    max_groups = db.Column(db.Integer, default=13)
    referral_code = db.Column(db.String(30), unique=True)
    referred_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    referral_rewarded = db.Column(db.Boolean, default=False)
    referral_earnings_basic = db.Column(db.Integer, default=0)
    referral_earnings_premium = db.Column(db.Integer, default=0)
    is_banned = db.Column(db.Boolean, default=False)
    ban_reason = db.Column(db.String(500))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def set_password(self, password):
        self.password_hash = bcrypt.generate_password_hash(password).decode('utf-8')
    
    def check_password(self, password):
        return bcrypt.check_password_hash(self.password_hash, password)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'basic_credits': self.basic_credits,
            'premium_credits': self.premium_credits,
            'role': self.role,
            'max_groups': self.max_groups,
            'referral_code': self.referral_code,
            'referred_by': self.referred_by,
            'referral_earnings_basic': self.referral_earnings_basic,
            'referral_earnings_premium': self.referral_earnings_premium,
            'is_banned': self.is_banned,
            'ban_reason': self.ban_reason
        }

class PendingOrder(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    clan_id = db.Column(db.String(50), nullable=False)
    region = db.Column(db.String(20), nullable=False)
    region_tier = db.Column(db.String(20), default='basic')
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref=db.backref('pending_orders', lazy=True))
    
    def to_dict(self):
        return {
            'id': self.id,
            'clan_id': self.clan_id,
            'region': self.region,
            'region_tier': self.region_tier,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'username': self.user.username if self.user else 'Unknown'
        }

class Group(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    clan_id = db.Column(db.String(50), nullable=False)
    region = db.Column(db.String(20), nullable=False)
    region_tier = db.Column(db.String(20), default='basic')
    status = db.Column(db.String(20), default='running')
    glory_earned = db.Column(db.Integer, default=0)
    guild_name = db.Column(db.String(100), default='')
    leader_name = db.Column(db.String(100), default='')
    bot_count = db.Column(db.Integer, default=6)
    members = db.Column(db.String(20), default='0/20')
    level = db.Column(db.Integer, default=1)
    target_glory = db.Column(db.Integer, default=100000)
    started_at = db.Column(db.DateTime, default=datetime.utcnow)
    updated_at = db.Column(db.DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    
    # Auto glory settings per group
    auto_glory_enabled = db.Column(db.Boolean, default=False)
    auto_glory_interval = db.Column(db.Integer, default=5)
    auto_glory_amount = db.Column(db.Integer, default=100)
    auto_glory_last_run = db.Column(db.DateTime, nullable=True)
    
    user = db.relationship('User', backref=db.backref('groups', lazy=True))
    
    def to_dict(self):
        return {
            'id': self.id,
            'clan_id': self.clan_id,
            'region': self.region,
            'region_tier': self.region_tier,
            'status': self.status,
            'glory_earned': self.glory_earned,
            'guild_name': self.guild_name,
            'leader_name': self.leader_name,
            'bot_count': self.bot_count,
            'members': self.members,
            'level': self.level,
            'target_glory': self.target_glory,
            'auto_glory_enabled': self.auto_glory_enabled,
            'auto_glory_interval': self.auto_glory_interval,
            'auto_glory_amount': self.auto_glory_amount,
            'started_at': self.started_at.isoformat() if self.started_at else None
        }

class Transaction(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    amount = db.Column(db.Float, nullable=False)
    basic_credits = db.Column(db.Integer, default=0)
    premium_credits = db.Column(db.Integer, default=0)
    order_id = db.Column(db.String(100))
    screenshot_path = db.Column(db.String(300))
    reject_reason = db.Column(db.String(500))
    processed_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    processed_at = db.Column(db.DateTime, nullable=True)
    status = db.Column(db.String(20), default='pending')
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', foreign_keys=[user_id], backref=db.backref('transactions', lazy=True))
    processor = db.relationship('User', foreign_keys=[processed_by])
    
    def to_dict(self):
        return {
            'id': self.id,
            'amount': self.amount,
            'basic_credits': self.basic_credits,
            'premium_credits': self.premium_credits,
            'order_id': self.order_id,
            'screenshot_path': self.screenshot_path,
            'reject_reason': self.reject_reason,
            'processed_by': self.processed_by,
            'processed_by_username': self.processor.username if self.processor else None,
            'processed_at': self.processed_at.isoformat() if self.processed_at else None,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }

class Coupon(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    code = db.Column(db.String(50), unique=True, nullable=False)
    created_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    basic_credits = db.Column(db.Integer, default=0)
    premium_credits = db.Column(db.Integer, default=0)
    status = db.Column(db.String(20), default='active')
    used_by = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=True)
    used_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    creator = db.relationship('User', foreign_keys=[created_by])
    redeemer = db.relationship('User', foreign_keys=[used_by])
    
    def to_dict(self):
        return {
            'id': self.id,
            'code': self.code,
            'basic_credits': self.basic_credits,
            'premium_credits': self.premium_credits,
            'status': self.status,
            'created_at': self.created_at.isoformat() if self.created_at else None
        }


class Referral(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    referrer_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    referred_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    status = db.Column(db.String(20), default='pending')
    reward_basic = db.Column(db.Integer, default=0)
    reward_premium = db.Column(db.Integer, default=0)
    rewarded_at = db.Column(db.DateTime, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)

    referrer = db.relationship('User', foreign_keys=[referrer_id])
    referred = db.relationship('User', foreign_keys=[referred_id])

    def to_dict(self):
        return {
            'id': self.id,
            'referrer_id': self.referrer_id,
            'referred_id': self.referred_id,
            'referrer_username': self.referrer.username if self.referrer else 'Unknown',
            'referred_username': self.referred.username if self.referred else 'Unknown',
            'status': self.status,
            'reward_basic': self.reward_basic,
            'reward_premium': self.reward_premium,
            'created_at': self.created_at.isoformat() if self.created_at else None,
            'rewarded_at': self.rewarded_at.isoformat() if self.rewarded_at else None
        }

class ActivityLog(db.Model):
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('user.id'), nullable=False)
    action = db.Column(db.String(50), nullable=False)
    clan_id = db.Column(db.String(50))
    details = db.Column(db.String(500))
    timestamp = db.Column(db.DateTime, default=datetime.utcnow)
    
    user = db.relationship('User', backref=db.backref('activities', lazy=True))
    
    def to_dict(self):
        return {
            'id': self.id,
            'action': self.action,
            'clan_id': self.clan_id,
            'details': self.details,
            'timestamp': self.timestamp.isoformat() if self.timestamp else None
        }

# ============================================
# Background Thread for Auto Glory (Per Group)
# ============================================

def auto_glory_worker():
    """Background thread to add glory automatically per group settings"""
    import threading
    import time
    while True:
        try:
            with app.app_context():
                groups = Group.query.filter_by(status='running', auto_glory_enabled=True).all()
                now = datetime.utcnow()
                
                for group in groups:
                    if group.auto_glory_last_run:
                        next_run = group.auto_glory_last_run + timedelta(minutes=group.auto_glory_interval)
                        if now < next_run:
                            continue
                    
                    group.glory_earned += group.auto_glory_amount
                    group.auto_glory_last_run = now
                    
                    log = ActivityLog(
                        user_id=group.user_id,
                        action='auto_glory',
                        clan_id=group.clan_id,
                        details=f'Auto added {group.auto_glory_amount} glory'
                    )
                    db.session.add(log)
                
                db.session.commit()
            time.sleep(30)
        except Exception as e:
            print(f"Auto glory error: {e}")
            time.sleep(60)

# Start background thread
import threading
thread = threading.Thread(target=auto_glory_worker, daemon=True)
thread.start()

# ============================================
# JWT Helper Functions
# ============================================

def generate_token(user_id):
    payload = {
        'user_id': user_id,
        'exp': datetime.utcnow() + timedelta(hours=app.config['JWT_EXPIRATION_HOURS']),
        'iat': datetime.utcnow()
    }
    return jwt.encode(payload, app.config['SECRET_KEY'], algorithm='HS256')

def verify_token(token):
    try:
        payload = jwt.decode(token, app.config['SECRET_KEY'], algorithms=['HS256'])
        return payload['user_id']
    except:
        return None

def login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.cookies.get('auth_token')
        if not token:
            resp = redirect(url_for('login_page'))
            return resp
        user_id = verify_token(token)
        if not user_id:
            resp = redirect(url_for('login_page'))
            resp.set_cookie('auth_token', '', expires=0, path='/')
            return resp
        user = db.session.get(User, user_id)
        if not user:
            resp = redirect(url_for('login_page'))
            resp.set_cookie('auth_token', '', expires=0, path='/')
            return resp
        if user.is_banned:
            resp = redirect(url_for('login_page'))
            resp.set_cookie('auth_token', '', expires=0, path='/')
            return resp
        if get_site_settings().maintenance_mode and user.role != 'admin':
            return render_template('maintenance.html') if os.path.exists(os.path.join(app.root_path, 'templates', 'maintenance.html')) else 'Maintenance Mode', 503
        return f(user, *args, **kwargs)
    return decorated_function

def api_login_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.cookies.get('auth_token')
        if not token:
            return jsonify({'error': 'Unauthorized'}), 401
        user_id = verify_token(token)
        if not user_id:
            return jsonify({'error': 'Session expired'}), 401
        user = db.session.get(User, user_id)
        if not user:
            return jsonify({'error': 'User not found'}), 401
        if user.is_banned:
            return jsonify({'error': user.ban_reason or 'Account banned'}), 403
        if get_site_settings().maintenance_mode and user.role != 'admin':
            return jsonify({'error': 'Maintenance mode is active'}), 503
        return f(user, *args, **kwargs)
    return decorated_function

def admin_required(f):
    @wraps(f)
    def decorated_function(*args, **kwargs):
        token = request.cookies.get('auth_token')
        if not token:
            return jsonify({'error': 'Unauthorized'}), 401
        user_id = verify_token(token)
        if not user_id:
            return jsonify({'error': 'Session expired'}), 401
        user = db.session.get(User, user_id)
        if not user or user.role != 'admin':
            return jsonify({'error': 'Admin access required'}), 403
        return f(user, *args, **kwargs)
    return decorated_function


def get_site_settings():
    settings = SiteSetting.query.first()
    if not settings:
        settings = SiteSetting(maintenance_mode=False, notice_text='')
        db.session.add(settings)
        db.session.commit()
    return settings

def generate_coupon_code():
    characters = string.ascii_uppercase + string.digits
    return ''.join(random.choices(characters, k=16))

def allowed_screenshot(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_SCREENSHOT_EXTENSIONS


def generate_referral_code_for_user(username):
    base = re.sub(r'[^A-Z0-9]', '', (username or 'USER').upper())[:8] or 'USER'
    code = f"{base}{random.randint(1000, 9999)}"
    while User.query.filter_by(referral_code=code).first():
        code = f"{base}{random.randint(1000, 9999)}"
    return code

def reward_referrer_if_needed(user):
    if not user or not user.referred_by or user.referral_rewarded:
        return False
    referrer = db.session.get(User, user.referred_by)
    if not referrer:
        return False
    referrer.basic_credits += REFERRAL_REWARD_BASIC
    referrer.premium_credits += REFERRAL_REWARD_PREMIUM
    referrer.referral_earnings_basic = (referrer.referral_earnings_basic or 0) + REFERRAL_REWARD_BASIC
    referrer.referral_earnings_premium = (referrer.referral_earnings_premium or 0) + REFERRAL_REWARD_PREMIUM
    user.referral_rewarded = True
    referral = Referral.query.filter_by(referrer_id=referrer.id, referred_id=user.id).first()
    if referral:
        referral.status = 'rewarded'
        referral.reward_basic = REFERRAL_REWARD_BASIC
        referral.reward_premium = REFERRAL_REWARD_PREMIUM
        referral.rewarded_at = datetime.utcnow()
    db.session.add(ActivityLog(user_id=referrer.id, action='referral_reward', details=f'Rewarded for referral: {user.username}'))
    return True



# ============================================
# Page Routes
# ============================================

@app.route('/')
def index_page():
    token = request.cookies.get('auth_token')
    if token:
        user_id = verify_token(token)
        if user_id:
            user = db.session.get(User, user_id)
            if user:
                if user.role == 'admin':
                    return redirect(url_for('admin_page'))
                return redirect(url_for('home_page'))
    return render_template('index.html')

@app.route('/login')
def login_page():
    token = request.cookies.get('auth_token')
    if token:
        user_id = verify_token(token)
        if user_id:
            user = db.session.get(User, user_id)
            if user:
                if user.role == 'admin':
                    return redirect(url_for('admin_page'))
                return redirect(url_for('home_page'))
        else:
            resp = redirect(url_for('login_page'))
            resp.set_cookie('auth_token', '', expires=0, path='/')
            return resp
    return render_template('login.html')

@app.route('/home')
@login_required
def home_page(user):
    if user.role == 'admin':
        return redirect(url_for('admin_page'))
    return render_template('home.html')

@app.route('/admin')
def admin_page():
    token = request.cookies.get('auth_token')
    if not token:
        return redirect(url_for('login_page'))
    user_id = verify_token(token)
    if not user_id:
        resp = redirect(url_for('login_page'))
        resp.set_cookie('auth_token', '', expires=0, path='/')
        return resp
    user = db.session.get(User, user_id)
    if not user or user.role != 'admin':
        return redirect(url_for('home_page'))
    return render_template('admin.html')

# ============================================
# Auth API Routes
# ============================================

@app.route('/api/auth/me', methods=['GET'])
@api_login_required
def api_get_me(user):
    return jsonify(user.to_dict()), 200

@app.route('/api/auth/register', methods=['POST'])
def api_register():
    data = request.get_json()
    username = data.get('username')
    email = data.get('email')
    password = data.get('password')
    referral_input = (data.get('referral_code') or '').strip().upper()
    
    if not username or not email or not password:
        return jsonify({'error': 'All fields required'}), 400
    
    if len(password) < 6:
        return jsonify({'error': 'Password must be at least 6 characters'}), 400
    
    if not re.match(r'^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$', email):
        return jsonify({'error': 'Invalid email'}), 400
    
    if User.query.filter_by(email=email).first():
        return jsonify({'error': 'Email already registered'}), 400
    
    if User.query.filter_by(username=username).first():
        return jsonify({'error': 'Username taken'}), 400
    
    user = User(username=username, email=email)
    user.set_password(password)
    user.basic_credits = 0
    user.premium_credits = 0
    
    db.session.add(user)
    db.session.commit()
    
    log = ActivityLog(user_id=user.id, action='register', details='User registered')
    db.session.add(log)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Registration successful'}), 200

@app.route('/api/auth/login', methods=['POST'])
def api_login():
    data = request.get_json()
    email = data.get('email')
    password = data.get('password')
    
    if not email or not password:
        return jsonify({'error': 'Email and password required'}), 400
    
    user = User.query.filter_by(email=email).first()
    if not user or not user.check_password(password):
        return jsonify({'error': 'Invalid credentials'}), 401
    
    token = generate_token(user.id)
    
    log = ActivityLog(user_id=user.id, action='login', details='User logged in')
    db.session.add(log)
    db.session.commit()
    
    response = jsonify({'success': True, 'user': user.to_dict()})
    response.set_cookie('auth_token', token, httponly=True, samesite='Lax', max_age=86400)
    return response, 200

@app.route('/api/auth/logout', methods=['POST'])
def api_logout():
    response = jsonify({'success': True})
    response.set_cookie('auth_token', '', expires=0, path='/')
    return response, 200

@app.route('/api/auth/change-password', methods=['POST'])
@api_login_required
def api_change_password(user):
    data = request.get_json()
    current = data.get('current_password')
    new_pw = data.get('new_password')
    
    if not current or not new_pw:
        return jsonify({'error': 'All fields required'}), 400
    
    if len(new_pw) < 6:
        return jsonify({'error': 'Password must be 6+ characters'}), 400
    
    if not user.check_password(current):
        return jsonify({'error': 'Current password incorrect'}), 401
    
    user.set_password(new_pw)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Password changed'}), 200

# ============================================
# Admin API Routes
# ============================================

@app.route('/api/admin/stats', methods=['GET'])
@admin_required
def admin_get_stats(admin):
    total_users = User.query.count()
    active_groups = Group.query.filter_by(status='running').count()
    total_glory = db.session.query(db.func.sum(Group.glory_earned)).scalar() or 0
    pending_tx = Transaction.query.filter_by(status='pending').count()
    pending_orders = PendingOrder.query.filter_by(status='pending').count()
    
    approved_tx = Transaction.query.filter_by(status='completed').count()
    rejected_tx = Transaction.query.filter_by(status='failed').count()
    banned_users = User.query.filter_by(is_banned=True).count()

    return jsonify({
        'total_users': total_users,
        'active_groups': active_groups,
        'total_glory': total_glory,
        'pending_transactions': pending_tx,
        'approved_transactions': approved_tx,
        'rejected_transactions': rejected_tx,
        'banned_users': banned_users,
        'pending_orders': pending_orders
    }), 200

@app.route('/api/admin/active-groups', methods=['GET'])
@admin_required
def admin_get_active_groups(admin):
    groups = Group.query.filter_by(status='running').order_by(Group.id.desc()).all()
    result = []
    for group in groups:
        user = db.session.get(User, group.user_id)
        result.append({
            'id': group.id,
            'guild_name': group.guild_name,
            'clan_id': group.clan_id,
            'region': group.region,
            'region_tier': group.region_tier,
            'glory_earned': group.glory_earned,
            'target_glory': group.target_glory,
            'level': group.level,
            'auto_glory_enabled': group.auto_glory_enabled,
            'auto_glory_interval': group.auto_glory_interval,
            'auto_glory_amount': group.auto_glory_amount,
            'username': user.username if user else 'Unknown',
            'email': user.email if user else 'Unknown',
            'started_at': group.started_at.isoformat() if group.started_at else None
        })
    return jsonify(result), 200

@app.route('/api/admin/update-group-glory', methods=['POST'])
@admin_required
def admin_update_group_glory(admin):
    data = request.get_json()
    group_id = data.get('group_id')
    new_glory = data.get('new_glory', 0)
    
    group = db.session.get(Group, group_id)
    if not group:
        return jsonify({'error': 'Group not found'}), 404
    
    old_glory = group.glory_earned
    group.glory_earned = new_glory
    db.session.commit()
    
    log = ActivityLog(
        user_id=group.user_id,
        action='glory_updated',
        clan_id=group.clan_id,
        details=f'Glory updated from {old_glory} to {new_glory} by admin'
    )
    db.session.add(log)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Glory updated successfully'}), 200

@app.route('/api/admin/update-group-auto-glory', methods=['POST'])
@admin_required
def admin_update_group_auto_glory(admin):
    data = request.get_json()
    group_id = data.get('group_id')
    enabled = data.get('enabled', False)
    interval = data.get('interval', 5)
    amount = data.get('amount', 100)
    
    group = db.session.get(Group, group_id)
    if not group:
        return jsonify({'error': 'Group not found'}), 404
    
    group.auto_glory_enabled = enabled
    group.auto_glory_interval = interval
    group.auto_glory_amount = amount
    if enabled:
        group.auto_glory_last_run = datetime.utcnow()
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Auto glory settings updated'}), 200

@app.route('/api/admin/users', methods=['GET'])
@admin_required
def admin_get_users(admin):
    users = User.query.order_by(User.id.desc()).all()
    result = []
    for user in users:
        group_count = Group.query.filter_by(user_id=user.id).count()
        result.append({
            'id': user.id,
            'username': user.username,
            'email': user.email,
            'basic_credits': user.basic_credits,
            'premium_credits': user.premium_credits,
            'role': user.role,
            'is_banned': user.is_banned,
            'ban_reason': user.ban_reason,
            'group_count': group_count,
            'created_at': user.created_at.isoformat() if user.created_at else None
        })
    return jsonify(result), 200

@app.route('/api/admin/groups', methods=['GET'])
@admin_required
def admin_get_groups(admin):
    groups = Group.query.order_by(Group.id.desc()).all()
    result = []
    for group in groups:
        user = db.session.get(User, group.user_id)
        result.append({
            'id': group.id,
            'clan_id': group.clan_id,
            'region': group.region,
            'region_tier': group.region_tier,
            'status': group.status,
            'glory_earned': group.glory_earned,
            'guild_name': group.guild_name,
            'leader_name': group.leader_name,
            'bot_count': group.bot_count,
            'members': group.members,
            'level': group.level,
            'target_glory': group.target_glory,
            'username': user.username if user else 'Unknown',
            'started_at': group.started_at.isoformat() if group.started_at else None
        })
    return jsonify(result), 200

@app.route('/api/admin/transactions', methods=['GET'])
@admin_required
def admin_get_transactions(admin):
    txs = Transaction.query.order_by(Transaction.id.desc()).all()
    result = []
    for tx in txs:
        user = db.session.get(User, tx.user_id)
        result.append({
            'id': tx.id,
            'user_id': tx.user_id,
            'username': user.username if user else 'Unknown',
            'amount': tx.amount,
            'basic_credits': tx.basic_credits,
            'premium_credits': tx.premium_credits,
            'order_id': tx.order_id,
            'screenshot_path': tx.screenshot_path,
            'reject_reason': tx.reject_reason,
            'processed_by': tx.processed_by,
            'processed_by_username': tx.processor.username if tx.processor else None,
            'processed_at': tx.processed_at.isoformat() if tx.processed_at else None,
            'status': tx.status,
            'created_at': tx.created_at.isoformat() if tx.created_at else None
        })
    return jsonify(result), 200

@app.route('/api/admin/transaction/approve', methods=['POST'])
@admin_required
def admin_approve_transaction(admin):
    data = request.get_json()
    tx_id = data.get('transaction_id')
    
    tx = db.session.get(Transaction, tx_id)
    if not tx:
        return jsonify({'error': 'Transaction not found'}), 404
    
    if tx.status != 'pending':
        return jsonify({'error': 'Transaction already processed'}), 400
    
    user = db.session.get(User, tx.user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    user.basic_credits += tx.basic_credits
    user.premium_credits += tx.premium_credits
    tx.status = 'completed'
    
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Transaction approved'}), 200

@app.route('/api/admin/transaction/reject', methods=['POST'])
@admin_required
def admin_reject_transaction(admin):
    data = request.get_json()
    tx_id = data.get('transaction_id')
    reason = (data.get('reason') or '').strip()

    tx = db.session.get(Transaction, tx_id)
    if not tx:
        return jsonify({'error': 'Transaction not found'}), 404

    if tx.status != 'pending':
        return jsonify({'error': 'Transaction already processed'}), 400

    tx.status = 'failed'
    tx.reject_reason = reason or 'Rejected by admin'
    tx.processed_by = admin.id
    tx.processed_at = datetime.utcnow()
    db.session.add(ActivityLog(user_id=admin.id, action='transaction_rejected', details=f'Rejected transaction #{tx.id}: {tx.reject_reason}'))
    db.session.commit()

    return jsonify({'success': True, 'message': 'Transaction rejected'}), 200

@app.route('/api/admin/update-credits', methods=['POST'])
@admin_required
def admin_update_credits(admin):
    data = request.get_json()
    user_id = data.get('user_id')
    basic_credits = data.get('basic_credits', 0)
    premium_credits = data.get('premium_credits', 0)
    
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    
    user.basic_credits = basic_credits
    user.premium_credits = premium_credits
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Credits updated'}), 200

@app.route('/api/admin/create-coupon', methods=['POST'])
@admin_required
def admin_create_coupon(admin):
    data = request.get_json()
    basic = data.get('basic_credits', 0)
    premium = data.get('premium_credits', 0)
    
    if basic == 0 and premium == 0:
        return jsonify({'error': 'Select at least 1 credit'}), 400
    
    code = generate_coupon_code()
    while Coupon.query.filter_by(code=code).first():
        code = generate_coupon_code()
    
    coupon = Coupon(
        code=code,
        created_by=admin.id,
        basic_credits=basic,
        premium_credits=premium,
        status='active'
    )
    db.session.add(coupon)
    db.session.commit()
    
    return jsonify({'success': True, 'coupon': coupon.to_dict()}), 200

@app.route('/api/admin/pending-orders', methods=['GET'])
@admin_required
def admin_get_pending_orders(admin):
    orders = PendingOrder.query.filter_by(status='pending').order_by(PendingOrder.id.desc()).all()
    result = []
    for order in orders:
        user = db.session.get(User, order.user_id)
        result.append({
            'id': order.id,
            'clan_id': order.clan_id,
            'region': order.region,
            'region_tier': order.region_tier,
            'created_at': order.created_at.isoformat() if order.created_at else None,
            'username': user.username if user else 'Unknown',
            'email': user.email if user else 'Unknown'
        })
    return jsonify(result), 200

@app.route('/api/admin/approve-order', methods=['POST'])
@admin_required
def admin_approve_order(admin):
    data = request.get_json()
    order_id = data.get('order_id')
    guild_name = data.get('guild_name', '')
    leader_name = data.get('leader_name', '')
    bot_count = data.get('bot_count', 6)
    members = data.get('members', '0/20')
    glory = data.get('glory', 0)
    level = data.get('level', 1)
    target_glory = data.get('target_glory', 100000)
    
    order = db.session.get(PendingOrder, order_id)
    if not order:
        return jsonify({'error': 'Order not found'}), 404
    
    if order.status != 'pending':
        return jsonify({'error': 'Order already processed'}), 400
    
    group = Group(
        user_id=order.user_id,
        clan_id=order.clan_id,
        region=order.region,
        region_tier=order.region_tier,
        status='running',
        glory_earned=glory,
        guild_name=guild_name,
        leader_name=leader_name,
        bot_count=bot_count,
        members=members,
        level=level,
        target_glory=target_glory,
        started_at=datetime.utcnow()
    )
    db.session.add(group)
    
    order.status = 'approved'
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Order approved! Group created.'}), 200

@app.route('/api/admin/reject-order', methods=['POST'])
@admin_required
def admin_reject_order(admin):
    data = request.get_json()
    order_id = data.get('order_id')
    
    order = db.session.get(PendingOrder, order_id)
    if not order:
        return jsonify({'error': 'Order not found'}), 404
    
    if order.status != 'pending':
        return jsonify({'error': 'Order already processed'}), 400
    
    user = db.session.get(User, order.user_id)
    if user:
        if order.region_tier == 'premium':
            user.premium_credits += 1
        else:
            user.basic_credits += 1
    
    order.status = 'rejected'
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Order rejected. Credits refunded.'}), 200


@app.route('/api/admin/settings', methods=['GET'])
@admin_required
def admin_get_settings(admin):
    return jsonify(get_site_settings().to_dict()), 200

@app.route('/api/admin/settings', methods=['POST'])
@admin_required
def admin_update_settings(admin):
    data = request.get_json() or {}
    settings = get_site_settings()
    if 'maintenance_mode' in data:
        settings.maintenance_mode = bool(data.get('maintenance_mode'))
    if 'notice_text' in data:
        settings.notice_text = (data.get('notice_text') or '')[:500]
    db.session.add(ActivityLog(user_id=admin.id, action='settings_updated', details='Updated site settings'))
    db.session.commit()
    return jsonify({'success': True, 'settings': settings.to_dict()}), 200

@app.route('/api/public/settings', methods=['GET'])
def public_get_settings():
    settings = get_site_settings()
    return jsonify(settings.to_dict()), 200

@app.route('/api/admin/user/ban', methods=['POST'])
@admin_required
def admin_ban_user(admin):
    data = request.get_json() or {}
    user_id = data.get('user_id')
    reason = (data.get('reason') or 'Banned by admin').strip()
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    if user.role == 'admin':
        return jsonify({'error': 'Admin cannot be banned'}), 400
    user.is_banned = True
    user.ban_reason = reason
    db.session.add(ActivityLog(user_id=admin.id, action='user_banned', details=f'Banned {user.username}: {reason}'))
    db.session.commit()
    return jsonify({'success': True}), 200

@app.route('/api/admin/user/unban', methods=['POST'])
@admin_required
def admin_unban_user(admin):
    data = request.get_json() or {}
    user_id = data.get('user_id')
    user = db.session.get(User, user_id)
    if not user:
        return jsonify({'error': 'User not found'}), 404
    user.is_banned = False
    user.ban_reason = None
    db.session.add(ActivityLog(user_id=admin.id, action='user_unbanned', details=f'Unbanned {user.username}'))
    db.session.commit()
    return jsonify({'success': True}), 200

@app.route('/api/admin/activity-logs', methods=['GET'])
@admin_required
def admin_activity_logs(admin):
    logs = ActivityLog.query.order_by(ActivityLog.id.desc()).limit(150).all()
    return jsonify([{
        'id': l.id,
        'user_id': l.user_id,
        'username': l.user.username if l.user else 'Unknown',
        'action': l.action,
        'clan_id': l.clan_id,
        'details': l.details,
        'timestamp': l.timestamp.isoformat() if l.timestamp else None
    } for l in logs]), 200

@app.route('/api/admin/backup-db', methods=['GET'])
@admin_required
def admin_backup_db(admin):
    db_path = os.path.join(app.instance_path, 'rehan_panel.db')
    if not os.path.exists(db_path):
        db_path = os.path.join(app.root_path, 'rehan_panel.db')
    if not os.path.exists(db_path):
        return jsonify({'error': 'Database file not found'}), 404
    db.session.add(ActivityLog(user_id=admin.id, action='database_backup', details='Downloaded database backup'))
    db.session.commit()
    return send_file(db_path, as_attachment=True, download_name=f'rehan_panel_backup_{datetime.utcnow().strftime("%Y%m%d_%H%M%S")}.db')


# ============================================
# User API Routes
# ============================================

@app.route('/api/client/pending-orders', methods=['GET'])
@api_login_required
def api_get_pending_orders(user):
    orders = PendingOrder.query.filter_by(user_id=user.id, status='pending').order_by(PendingOrder.id.desc()).all()
    return jsonify([o.to_dict() for o in orders]), 200

@app.route('/api/client/launch', methods=['POST'])
@api_login_required
def api_launch_group(user):
    data = request.get_json()
    region = data.get('region')
    clan_id = data.get('clan_id')
    
    if not region or not clan_id:
        return jsonify({'error': 'Region and Clan ID required'}), 400
    
    region_pricing = {
        'br': {'tier': 'premium', 'price': 20, 'name': 'Brazil'},
        'me': {'tier': 'premium', 'price': 20, 'name': 'Middle East'},
        'ghrab': {'tier': 'premium', 'price': 20, 'name': 'MENA'},
        'bd': {'tier': 'basic', 'price': 1.7, 'name': 'Bangladesh'},
        'in': {'tier': 'basic', 'price': 1.7, 'name': 'India'},
        'indo': {'tier': 'basic', 'price': 1.7, 'name': 'Indonesia'}
    }
    
    pricing = region_pricing.get(region, {'tier': 'basic', 'price': 1.7, 'name': region.upper()})
    
    if pricing['tier'] == 'premium':
        if user.premium_credits < 1:
            return jsonify({'error': 'Need 1 premium credit'}), 400
        user.premium_credits -= 1
    else:
        if user.basic_credits < 1:
            return jsonify({'error': 'Need 1 basic credit'}), 400
        user.basic_credits -= 1
    
    order = PendingOrder(
        user_id=user.id,
        clan_id=clan_id,
        region=region,
        region_tier=pricing['tier'],
        status='pending'
    )
    db.session.add(order)
    db.session.commit()
    
    return jsonify({'success': True, 'message': 'Order placed! Waiting for admin approval.', 'order': order.to_dict()}), 200

@app.route('/api/client/groups', methods=['GET'])
@api_login_required
def api_get_groups(user):
    groups = Group.query.filter_by(user_id=user.id).order_by(Group.id.desc()).all()
    return jsonify([g.to_dict() for g in groups]), 200

@app.route('/api/client/group-action', methods=['POST'])
@api_login_required
def api_group_action(user):
    data = request.get_json()
    group_id = data.get('group_id')
    action = data.get('action')
    
    group = Group.query.filter_by(id=group_id, user_id=user.id).first()
    if not group:
        return jsonify({'error': 'Group not found'}), 404
    
    if action == 'stop':
        group.status = 'stopped'
        db.session.commit()
        return jsonify({'success': True, 'message': 'Bot stopped'}), 200
    
    elif action == 'start':
        group.status = 'running'
        db.session.commit()
        return jsonify({'success': True, 'message': 'Bot started'}), 200
    
    elif action == 'restart':
        group.status = 'running'
        group.glory_earned = 0
        group.started_at = datetime.utcnow()
        db.session.commit()
        return jsonify({'success': True, 'message': 'Bot restarted'}), 200
    
    elif action == 'delete':
        db.session.delete(group)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Bot deleted'}), 200
    
    elif action == 'refund':
        if group.region_tier == 'premium':
            user.premium_credits += 1
        else:
            user.basic_credits += 1
        db.session.delete(group)
        db.session.commit()
        return jsonify({'success': True, 'message': 'Refund processed'}), 200
    
    return jsonify({'error': 'Invalid action'}), 400

@app.route('/api/client/glory-progression', methods=['GET'])
@api_login_required
def api_glory_progression(user):
    group_id = request.args.get('group_id')
    group = Group.query.filter_by(id=group_id, user_id=user.id).first()
    if not group:
        return jsonify({'error': 'Group not found'}), 404
    
    snapshots = []
    total_glory = group.glory_earned or 0
    
    for i in range(5):
        snapshots.append({
            'captured_at': (datetime.utcnow() - timedelta(minutes=i*15)).isoformat(),
            'total_glory': max(0, total_glory - random.randint(0, 1000)),
            'change': random.randint(100, 500)
        })
    
    return jsonify({
        'snapshots': snapshots[::-1],
        'final_glory': {'total_glory': total_glory},
        'glory_farmed': total_glory
    }), 200

@app.route('/api/client/transactions', methods=['GET'])
@api_login_required
def api_get_transactions(user):
    txs = Transaction.query.filter_by(user_id=user.id).order_by(Transaction.id.desc()).all()
    return jsonify([t.to_dict() for t in txs]), 200

@app.route('/api/client/buy-credits', methods=['POST'])
@api_login_required
def api_buy_credits(user):
    if request.content_type and request.content_type.startswith('multipart/form-data'):
        basic = int(request.form.get('basic_credits', 0) or 0)
        premium = int(request.form.get('premium_credits', 0) or 0)
        order_id = request.form.get('order_id', '').strip()
        screenshot = request.files.get('screenshot')
    else:
        data = request.get_json() or {}
        basic = int(data.get('basic_credits', 0) or 0)
        premium = int(data.get('premium_credits', 0) or 0)
        order_id = data.get('order_id', '').strip()
        screenshot = None

    if basic == 0 and premium == 0:
        return jsonify({'error': 'Select at least 1 credit'}), 400

    if not order_id:
        return jsonify({'error': 'Transaction ID required'}), 400

    amount = round((basic * 1.7) + (premium * 20), 2)
    screenshot_path = None

    if screenshot and screenshot.filename:
        if not allowed_screenshot(screenshot.filename):
            return jsonify({'error': 'Invalid screenshot file'}), 400

        os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)
        filename = secure_filename(screenshot.filename)
        unique_name = f"{datetime.utcnow().strftime('%Y%m%d%H%M%S')}_{user.id}_{filename}"
        save_path = os.path.join(app.config['UPLOAD_FOLDER'], unique_name)
        screenshot.save(save_path)
        screenshot_path = f"/static/uploads/{unique_name}"

    tx = Transaction(
        user_id=user.id,
        amount=amount,
        basic_credits=basic,
        premium_credits=premium,
        order_id=order_id,
        screenshot_path=screenshot_path,
        status='pending'
    )
    db.session.add(tx)
    db.session.commit()

    return jsonify({'success': True, 'transaction_id': tx.id, 'verified': False}), 200

@app.route('/api/client/coupons/create', methods=['POST'])
@api_login_required
def api_create_coupon(user):
    data = request.get_json()
    basic = data.get('basic_credits', 0)
    premium = data.get('premium_credits', 0)
    
    if basic == 0 and premium == 0:
        return jsonify({'error': 'Select credits'}), 400
    
    if basic > user.basic_credits:
        return jsonify({'error': f'Need {basic} basic credits'}), 400
    if premium > user.premium_credits:
        return jsonify({'error': f'Need {premium} premium credits'}), 400
    
    user.basic_credits -= basic
    user.premium_credits -= premium
    
    code = generate_coupon_code()
    while Coupon.query.filter_by(code=code).first():
        code = generate_coupon_code()
    
    coupon = Coupon(
        code=code,
        created_by=user.id,
        basic_credits=basic,
        premium_credits=premium,
        status='active'
    )
    db.session.add(coupon)
    db.session.commit()
    
    return jsonify({'success': True, 'coupon': coupon.to_dict()}), 200

@app.route('/api/client/coupons/redeem', methods=['POST'])
@api_login_required
def api_redeem_coupon(user):
    data = request.get_json()
    code = data.get('code', '').upper().strip()
    
    coupon = Coupon.query.filter_by(code=code, status='active').first()
    if not coupon:
        return jsonify({'error': 'Invalid code'}), 400
    
    user.basic_credits += coupon.basic_credits
    user.premium_credits += coupon.premium_credits
    
    coupon.status = 'used'
    coupon.used_by = user.id
    coupon.used_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({
        'success': True,
        'message': 'Coupon redeemed',
        'basic_credits': coupon.basic_credits,
        'premium_credits': coupon.premium_credits
    }), 200

@app.route('/api/client/coupons/my', methods=['GET'])
@api_login_required
def api_my_coupons(user):
    coupons = Coupon.query.filter_by(created_by=user.id).order_by(Coupon.id.desc()).all()
    return jsonify([c.to_dict() for c in coupons]), 200


@app.route('/api/client/referral', methods=['GET'])
@api_login_required
def api_client_referral(user):
    if not user.referral_code:
        user.referral_code = generate_referral_code_for_user(user.username)
        db.session.commit()
    referrals = Referral.query.filter_by(referrer_id=user.id).order_by(Referral.id.desc()).all()
    return jsonify({
        'referral_code': user.referral_code,
        'reward_basic': REFERRAL_REWARD_BASIC,
        'reward_premium': REFERRAL_REWARD_PREMIUM,
        'referral_earnings_basic': user.referral_earnings_basic or 0,
        'referral_earnings_premium': user.referral_earnings_premium or 0,
        'total_referrals': len(referrals),
        'rewarded_referrals': len([r for r in referrals if r.status == 'rewarded']),
        'referrals': [r.to_dict() for r in referrals]
    }), 200

@app.route('/api/admin/referrals', methods=['GET'])
@admin_required
def api_admin_referrals(admin):
    referrals = Referral.query.order_by(Referral.id.desc()).all()
    return jsonify([r.to_dict() for r in referrals]), 200

# ============================================
# Public API
# ============================================


@app.route('/api/public/payment-config', methods=['GET'])
def api_payment_config():
    return jsonify({
        'upi_id': UPI_ID,
        'upi_name': UPI_NAME,
        'basic_price': 1.7,
        'premium_price': 20
    }), 200


@app.route('/api/public/regions', methods=['GET'])
def api_get_regions():
    regions = [
        {'id': 'bd', 'region_name': 'Bangladesh', 'tier': 'basic', 'price': 1.7, 'enabled': True},
        {'id': 'in', 'region_name': 'India', 'tier': 'basic', 'price': 1.7, 'enabled': True},
        {'id': 'indo', 'region_name': 'Indonesia', 'tier': 'basic', 'price': 1.7, 'enabled': True},
        {'id': 'br', 'region_name': 'Brazil', 'tier': 'premium', 'price': 20, 'enabled': True},
        {'id': 'me', 'region_name': 'Middle East', 'tier': 'premium', 'price': 20, 'enabled': True},
        {'id': 'ghrab', 'region_name': 'MENA', 'tier': 'premium', 'price': 20, 'enabled': True}
    ]
    return jsonify({'regions': regions}), 200

# ============================================
# Create Admin User if not exists
# ============================================
def create_admin_user():
    admin_email = 'godff9439@gmail.com'
    admin_username = 'God'
    admin_password = 'Rehanhasan786'

    # Username ya email se existing admin dhoondo
    admin = User.query.filter(
        (User.username == admin_username) |
        (User.email == admin_email)
    ).first()

    if admin:
        # Existing admin update karo
        admin.email = admin_email
        admin.username = admin_username
        admin.role = 'admin'
        admin.basic_credits = 9999
        admin.premium_credits = 9999
        admin.max_groups = 999
        admin.set_password(admin_password)

        db.session.commit()
        print(f"✅ Admin user updated! Email: {admin_email}, Password: {admin_password}")
    else:
        # Naya admin create karo
        admin = User(
            username=admin_username,
            email=admin_email,
            role='admin',
            basic_credits=9999,
            premium_credits=9999,
            max_groups=999
        )
        admin.set_password(admin_password)

        db.session.add(admin)
        db.session.commit()
        print(f"✅ Admin user created! Email: {admin_email}, Password: {admin_password}")

# ============================================
# Create Tables and Run
# ============================================

with app.app_context():
    db.create_all()
    try:
        inspector = db.inspect(db.engine)
        user_columns = [col['name'] for col in inspector.get_columns('user')]
        if 'referral_code' not in user_columns:
            db.session.execute(db.text('ALTER TABLE user ADD COLUMN referral_code VARCHAR(30)'))
        if 'referred_by' not in user_columns:
            db.session.execute(db.text('ALTER TABLE user ADD COLUMN referred_by INTEGER'))
        if 'referral_rewarded' not in user_columns:
            db.session.execute(db.text('ALTER TABLE user ADD COLUMN referral_rewarded BOOLEAN DEFAULT 0'))
        if 'referral_earnings_basic' not in user_columns:
            db.session.execute(db.text('ALTER TABLE user ADD COLUMN referral_earnings_basic INTEGER DEFAULT 0'))
        if 'referral_earnings_premium' not in user_columns:
            db.session.execute(db.text('ALTER TABLE user ADD COLUMN referral_earnings_premium INTEGER DEFAULT 0'))
        if 'is_banned' not in user_columns:
            db.session.execute(db.text('ALTER TABLE user ADD COLUMN is_banned BOOLEAN DEFAULT 0'))
        if 'ban_reason' not in user_columns:
            db.session.execute(db.text('ALTER TABLE user ADD COLUMN ban_reason VARCHAR(500)'))
        tx_columns = [col['name'] for col in inspector.get_columns('transaction')]
        if 'reject_reason' not in tx_columns:
            db.session.execute(db.text('ALTER TABLE "transaction" ADD COLUMN reject_reason VARCHAR(500)'))
        db.session.commit()
    except Exception as e:
        print(f"Migration check skipped: {e}")

    try:
        inspector = db.inspect(db.engine)
        columns = [col['name'] for col in inspector.get_columns('transaction')]
        if 'screenshot_path' not in columns:
            db.session.execute(db.text('ALTER TABLE "transaction" ADD COLUMN screenshot_path VARCHAR(300)'))
            db.session.commit()
            print("✅ screenshot_path column added!")
    except Exception as e:
        print(f"Migration check skipped: {e}")
    for u in User.query.filter((User.referral_code == None) | (User.referral_code == '')).all():
        u.referral_code = generate_referral_code_for_user(u.username)
    db.session.commit()
    print("✅ Generated missing referral codes!")
    create_admin_user()
    print("✅ Database created successfully!")

if __name__ == '__main__':
    app.run(debug=True, host='0.0.0.0', port=5000)