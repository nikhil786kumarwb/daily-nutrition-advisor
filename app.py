"""Daily Nutrition Advisor and Health Analytics System - Flask + SQLite backend.

Database tables follow the project proposal's ER diagram:
  admins, users (+ profiles), meal_plans, meal_items, nutrition_logs, ai_recommendations
plus weight_logs for the weight-progress chart and foods (the dish database with pictures).

Calculations (BMI, BMR, TDEE, calories, macros, water, meal selection) live in nutrition_logic.py and are
served by POST /api/calculate, so the browser only displays results.
"""
from flask import Flask, render_template, request, jsonify, session, g, Response
from werkzeug.security import generate_password_hash, check_password_hash
from functools import wraps
from pathlib import Path
from xml.sax.saxutils import escape as xml_escape
import sqlite3, os, re, io, csv, json, urllib.request
import datetime as dt
import time
import nutrition_logic as nl
import ai_assistant as ai
import grocery
import achievements
from foods_data import FOODS, HI_NAMES

BASE = Path(__file__).resolve().parent
app = Flask(__name__)
app.config.update(SECRET_KEY=os.environ.get('SECRET_KEY', 'change-this-secret-before-deployment'),
                  SESSION_COOKIE_HTTPONLY=True, SESSION_COOKIE_SAMESITE='Lax')
DB_PATH = Path(os.environ.get('NUTRITION_DB') or BASE / 'nutrition.db')
IS_DEBUG = os.environ.get('FLASK_DEBUG') == '1'
app.config['MAX_CONTENT_LENGTH'] = 9 * 1024 * 1024
if os.environ.get('HTTPS') == '1':                    # set on a real website that uses https
    app.config['SESSION_COOKIE_SECURE'] = True
if os.environ.get('BEHIND_PROXY') == '1':             # hosts such as Render put a proxy in front: use the visitor's real address
    from werkzeug.middleware.proxy_fix import ProxyFix
    app.wsgi_app = ProxyFix(app.wsgi_app, x_for=1, x_proto=1)
if app.config['SECRET_KEY'] == 'change-this-secret-before-deployment' and not IS_DEBUG:
    print('WARNING: set SECRET_KEY before real use (see .env.example).')

# Optional external AI model for the daily tip. Without ANTHROPIC_API_KEY the rule-based engine is used.
AI_MODEL = os.environ.get('AI_MODEL', 'claude-sonnet-5-5')
RULE_MODEL = 'rule-based-v1'

SCHEMA = '''
CREATE TABLE IF NOT EXISTS admins (
 admin_id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
 password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS users (
 id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL, email TEXT NOT NULL UNIQUE,
 password_hash TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS profiles (
 user_id INTEGER PRIMARY KEY REFERENCES users(id) ON DELETE CASCADE,
 age INTEGER NOT NULL, gender TEXT NOT NULL, height REAL NOT NULL, weight REAL NOT NULL,
 activity REAL NOT NULL, goal TEXT NOT NULL, diet TEXT NOT NULL, updated_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
CREATE TABLE IF NOT EXISTS meal_plans (
 plan_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 created_date TEXT NOT NULL, target_calories INTEGER NOT NULL, protein_g REAL NOT NULL, carbs_g REAL NOT NULL,
 fats_g REAL NOT NULL, water_litres REAL NOT NULL, bmi REAL NOT NULL,
 UNIQUE(user_id, created_date)
);
CREATE TABLE IF NOT EXISTS meal_items (
 item_id INTEGER PRIMARY KEY AUTOINCREMENT, plan_id INTEGER NOT NULL REFERENCES meal_plans(plan_id) ON DELETE CASCADE,
 meal_type TEXT NOT NULL, dish_name TEXT NOT NULL, calories INTEGER NOT NULL
);
CREATE TABLE IF NOT EXISTS nutrition_logs (
 log_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 log_date TEXT NOT NULL, water_glasses INTEGER NOT NULL DEFAULT 0, calories_consumed INTEGER NOT NULL DEFAULT 0,
 meals_eaten TEXT NOT NULL DEFAULT '',
 UNIQUE(user_id, log_date)
);
CREATE TABLE IF NOT EXISTS weight_logs (
 id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 log_date TEXT NOT NULL, weight REAL NOT NULL, UNIQUE(user_id, log_date)
);
CREATE TABLE IF NOT EXISTS foods (
 food_id INTEGER PRIMARY KEY AUTOINCREMENT, slug TEXT NOT NULL UNIQUE, name TEXT NOT NULL, diet TEXT NOT NULL, meals TEXT NOT NULL,
 calories INTEGER NOT NULL, protein_g REAL NOT NULL, carbs_g REAL NOT NULL, fats_g REAL NOT NULL, builtin INTEGER NOT NULL DEFAULT 1
);
CREATE TABLE IF NOT EXISTS ai_recommendations (
 rec_id INTEGER PRIMARY KEY AUTOINCREMENT, user_id INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
 generated_tip TEXT NOT NULL, model_used TEXT NOT NULL, created_at TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);
'''

MEAL_TYPES = [('breakfast', 0.25), ('lunch', 0.35), ('snack', 0.10), ('dinner', 0.30)]
MEAL_LETTER = {'b': 'breakfast', 'l': 'lunch', 's': 'snack', 'd': 'dinner'}


# ---------------------------------------------------------------- database
def db():
    if 'db' not in g:
        g.db = sqlite3.connect(DB_PATH)
        g.db.row_factory = sqlite3.Row
        g.db.execute('PRAGMA foreign_keys = ON')
    return g.db


@app.teardown_appcontext
def close_db(_=None):
    conn = g.pop('db', None)
    if conn is not None:
        conn.close()


def table_cols(conn, table):
    return [r[1] for r in conn.execute(f'PRAGMA table_info({table})')]


def table_names(conn):
    return {r[0] for r in conn.execute("SELECT name FROM sqlite_master WHERE type='table'")}


def insert_meal_items(conn, plan_id, meal_plan, calories):
    conn.execute('DELETE FROM meal_items WHERE plan_id=?', (plan_id,))
    for meal_type, share in MEAL_TYPES:
        entry = meal_plan.get(meal_type, '')
        kcal = int(calories * share / 10 + 0.5) * 10
        if isinstance(entry, dict):                      # new format: {'name': ..., 'calories': ...}
            dish = str(entry.get('name', '')).strip()[:200]
            try:
                kcal = max(0, min(5000, int(entry.get('calories', kcal))))
            except (TypeError, ValueError):
                pass
        else:
            dish = str(entry).strip()[:200]
        if dish:
            conn.execute('INSERT INTO meal_items(plan_id,meal_type,dish_name,calories) VALUES(?,?,?,?)',
                         (plan_id, meal_type, dish, kcal))


def init_schema():
    """Create the tables. An older nutrition.db (first full-stack version) is upgraded in place."""
    conn = db()
    names = table_names(conn)
    if 'nutrition_logs' in names and 'protein' in table_cols(conn, 'nutrition_logs'):
        conn.execute('ALTER TABLE nutrition_logs RENAME TO legacy_nutrition_logs')
    if 'water_logs' in names:
        conn.execute('ALTER TABLE water_logs RENAME TO legacy_water_logs')
    conn.commit()
    conn.executescript(SCHEMA)
    names = table_names(conn)

    if 'legacy_nutrition_logs' in names:
        for r in conn.execute('SELECT * FROM legacy_nutrition_logs').fetchall():
            conn.execute('INSERT OR IGNORE INTO meal_plans(user_id,created_date,target_calories,protein_g,carbs_g,fats_g,water_litres,bmi) VALUES(?,?,?,?,?,?,?,?)',
                         (r['user_id'], r['log_date'], r['calories'], r['protein'], r['carbs'], r['fats'], r['water_litres'], r['bmi']))
            plan = conn.execute('SELECT plan_id FROM meal_plans WHERE user_id=? AND created_date=?', (r['user_id'], r['log_date'])).fetchone()
            try:
                mp = json.loads(r['meal_plan'])
            except (TypeError, ValueError):
                mp = {}
            if plan and isinstance(mp, dict):
                insert_meal_items(conn, plan['plan_id'], mp, r['calories'])
        conn.execute('DROP TABLE legacy_nutrition_logs')
    if 'legacy_water_logs' in names:
        conn.execute('INSERT OR IGNORE INTO nutrition_logs(user_id,log_date,water_glasses) SELECT user_id,log_date,glasses FROM legacy_water_logs')
        conn.execute('DROP TABLE legacy_water_logs')
    # Administrators used to be users with role='admin'; they now live in their own table.
    if 'role' in table_cols(conn, 'users'):
        for r in conn.execute("SELECT id,name,email,password_hash FROM users WHERE role='admin'").fetchall():
            conn.execute('INSERT OR IGNORE INTO admins(name,email,password_hash) VALUES(?,?,?)', (r['name'], r['email'], r['password_hash']))
            conn.execute('DELETE FROM users WHERE id=?', (r['id'],))
    seed_foods(conn)
    conn.commit()


def seed_foods(conn):
    """Insert the built-in dishes (idempotent). Dishes added by the administrator are never touched."""
    for f in FOODS:
        conn.execute('INSERT OR IGNORE INTO foods(slug,name,diet,meals,calories,protein_g,carbs_g,fats_g,builtin) VALUES(?,?,?,?,?,?,?,?,1)',
                     (f['slug'], f['name'], f['diet'], f['meals'], f['kcal'], f['protein'], f['carbs'], f['fats']))


def load_foods(conn=None):
    conn = conn or db()
    rows = [dict(r) for r in conn.execute('SELECT food_id,slug,name,diet,meals,calories,protein_g,carbs_g,fats_g,builtin FROM foods ORDER BY food_id')]
    for r in rows:
        r['name_hi'] = HI_NAMES.get(r['slug'])
    return rows


@app.cli.command('init-db')
def init_db_command():
    init_schema()
    print('Database initialized.')


with app.app_context():
    init_schema()
    # Create the first administrator by setting ADMIN_EMAIL and ADMIN_PASSWORD before starting.
    admin_email = os.environ.get('ADMIN_EMAIL', '').strip().lower()
    admin_password = os.environ.get('ADMIN_PASSWORD', '')
    if admin_email and admin_password:
        conn = db()
        if not conn.execute('SELECT 1 FROM admins WHERE email=?', (admin_email,)).fetchone() and \
           not conn.execute('SELECT 1 FROM users WHERE email=?', (admin_email,)).fetchone():
            conn.execute('INSERT INTO admins(name,email,password_hash) VALUES(?,?,?)',
                         ('Administrator', admin_email, generate_password_hash(admin_password)))
            conn.commit()


# ---------------------------------------------------------------- helpers
def login_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get('uid'):
            return jsonify(error='Please log in first.'), 401
        if session.get('role') != 'user':
            return jsonify(error='This feature is for user accounts, not administrators.'), 403
        return fn(*args, **kwargs)
    return wrapped


def admin_required(fn):
    @wraps(fn)
    def wrapped(*args, **kwargs):
        if not session.get('uid'):
            return jsonify(error='Please log in first.'), 401
        if session.get('role') != 'admin':
            return jsonify(error='Administrator access required.'), 403
        return fn(*args, **kwargs)
    return wrapped


def clean_email(value):
    return value.strip().lower() if isinstance(value, str) else ''


def parse_date(value):
    try:
        return dt.date.fromisoformat(str(value)).isoformat()
    except ValueError:
        return None


def bmi_category(bmi):
    if bmi < 18.5: return 'Underweight'
    if bmi < 25: return 'Normal weight'
    if bmi < 30: return 'Overweight'
    return 'Obese'


_attempts = {}


def too_many_attempts(limit=10, window=60, bucket='auth'):
    """Very small in-memory limiter (per IP address and bucket) for login/register and the AI routes."""
    now, key = time.time(), (bucket, request.remote_addr or '?')
    hits = [t for t in _attempts.get(key, []) if now - t < window]
    hits.append(now)
    _attempts[key] = hits
    return len(hits) > limit


@app.after_request
def security_headers(resp):
    resp.headers.setdefault('X-Content-Type-Options', 'nosniff')
    resp.headers.setdefault('X-Frame-Options', 'DENY')
    resp.headers.setdefault('Referrer-Policy', 'same-origin')
    resp.headers.setdefault('Content-Security-Policy',
                            "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline' https://fonts.googleapis.com; "
                            "font-src https://fonts.gstatic.com; script-src 'self'; connect-src 'self'; frame-ancestors 'none'")
    return resp


def no_store(resp):
    resp.headers['Cache-Control'] = 'no-store'
    return resp


# ---------------------------------------------------------------- pages and accounts
@app.get('/')
def home():
    return render_template('index.html')


@app.post('/api/register')
def register():
    if too_many_attempts():
        return jsonify(error='Too many attempts. Wait a minute and try again.'), 429
    data = request.get_json(silent=True) or {}
    name = str(data.get('name', '')).strip()
    email = clean_email(data.get('email'))
    password = str(data.get('password', ''))
    if len(name) < 2 or not re.fullmatch(r'[^@\s]+@[^@\s]+\.[^@\s]+', email):
        return jsonify(error='Enter a valid name and email address.'), 400
    if len(password) < 8:
        return jsonify(error='Password must contain at least 8 characters.'), 400
    conn = db()
    if conn.execute('SELECT 1 FROM admins WHERE email=?', (email,)).fetchone():
        return jsonify(error='An account with this email already exists.'), 409
    try:
        cur = conn.execute('INSERT INTO users(name,email,password_hash) VALUES(?,?,?)', (name, email, generate_password_hash(password)))
        conn.commit()
    except sqlite3.IntegrityError:
        return jsonify(error='An account with this email already exists.'), 409
    session.clear(); session['uid'] = cur.lastrowid; session['role'] = 'user'
    return jsonify(ok=True, user={'id': cur.lastrowid, 'name': name, 'email': email, 'role': 'user'})


@app.post('/api/login')
def login():
    if too_many_attempts():
        return jsonify(error='Too many attempts. Wait a minute and try again.'), 429
    data = request.get_json(silent=True) or {}
    email = clean_email(data.get('email')); password = str(data.get('password', ''))
    conn = db()
    row = conn.execute('SELECT admin_id AS id,name,email,password_hash FROM admins WHERE email=?', (email,)).fetchone()
    role = 'admin'
    if not row:
        row = conn.execute('SELECT id,name,email,password_hash FROM users WHERE email=?', (email,)).fetchone()
        role = 'user'
    if not row or not check_password_hash(row['password_hash'], password):
        return jsonify(error='Incorrect email or password.'), 401
    session.clear(); session['uid'] = row['id']; session['role'] = role
    return jsonify(ok=True, user={'id': row['id'], 'name': row['name'], 'email': row['email'], 'role': role})


@app.post('/api/logout')
def logout():
    session.clear()
    return jsonify(ok=True)


@app.get('/api/me')
def me():
    uid, role = session.get('uid'), session.get('role')
    if not uid:
        return no_store(jsonify(user=None))
    if role == 'admin':
        row = db().execute('SELECT admin_id AS id,name,email FROM admins WHERE admin_id=?', (uid,)).fetchone()
    else:
        row = db().execute('SELECT id,name,email FROM users WHERE id=?', (uid,)).fetchone()
    if not row:
        session.clear()
        return no_store(jsonify(user=None))
    return no_store(jsonify(user={**dict(row), 'role': role}))


# ---------------------------------------------------------------- profile, plan, logs
@app.post('/api/profile')
@login_required
def save_profile():
    d = request.get_json(silent=True) or {}
    try:
        age = int(d['age']); height = float(d['height']); weight = float(d['weight']); activity = float(d['activity'])
        gender = d['gender']; goal = d['goal']; diet = d['diet']
    except (KeyError, TypeError, ValueError):
        return jsonify(error='Complete all profile fields with valid numbers.'), 400
    if not 10 <= age <= 120 or not 100 <= height <= 250 or not 30 <= weight <= 300:
        return jsonify(error='Please check age, height and weight values.'), 400
    if gender not in ('male', 'female') or goal not in ('loss', 'maintain', 'gain') or diet not in ('veg', 'nonveg', 'vegan') or activity not in (1.2, 1.375, 1.55, 1.725):
        return jsonify(error='Invalid profile selection.'), 400
    db().execute('INSERT INTO profiles(user_id,age,gender,height,weight,activity,goal,diet,updated_at) VALUES(?,?,?,?,?,?,?,?,CURRENT_TIMESTAMP) '
                 'ON CONFLICT(user_id) DO UPDATE SET age=excluded.age,gender=excluded.gender,height=excluded.height,weight=excluded.weight,'
                 'activity=excluded.activity,goal=excluded.goal,diet=excluded.diet,updated_at=CURRENT_TIMESTAMP',
                 (session['uid'], age, gender, height, weight, activity, goal, diet))
    db().commit()
    return jsonify(ok=True)


@app.get('/api/profile')
@login_required
def get_profile():
    row = db().execute('SELECT age,gender,height,weight,activity,goal,diet FROM profiles WHERE user_id=?', (session['uid'],)).fetchone()
    return no_store(jsonify(profile=dict(row) if row else None))


@app.post('/api/plan')
@login_required
def save_plan():
    """Save today's Meal_Plan and its Meal_Items (breakfast, lunch, snack, dinner)."""
    d = request.get_json(silent=True) or {}
    try:
        date = parse_date(d['date']); calories = int(d['calories']); protein = float(d['protein']); carbs = float(d['carbs'])
        fats = float(d['fats']); bmi = float(d['bmi']); water = float(d['water']); meal_plan = d['meal_plan']
        if not date or not isinstance(meal_plan, dict) or not 500 <= calories <= 10000:
            raise ValueError()
    except (KeyError, TypeError, ValueError):
        return jsonify(error='Invalid plan data.'), 400
    conn = db()
    conn.execute('INSERT INTO meal_plans(user_id,created_date,target_calories,protein_g,carbs_g,fats_g,water_litres,bmi) VALUES(?,?,?,?,?,?,?,?) '
                 'ON CONFLICT(user_id,created_date) DO UPDATE SET target_calories=excluded.target_calories,protein_g=excluded.protein_g,'
                 'carbs_g=excluded.carbs_g,fats_g=excluded.fats_g,water_litres=excluded.water_litres,bmi=excluded.bmi',
                 (session['uid'], date, calories, protein, carbs, fats, water, bmi))
    plan_id = conn.execute('SELECT plan_id FROM meal_plans WHERE user_id=? AND created_date=?', (session['uid'], date)).fetchone()['plan_id']
    insert_meal_items(conn, plan_id, meal_plan, calories)
    conn.commit()
    return jsonify(ok=True, plan_id=plan_id)


@app.post('/api/weight')
@login_required
def add_weight():
    d = request.get_json(silent=True) or {}
    try:
        weight = float(d['weight']); date = parse_date(d['date'])
        if not date: raise ValueError()
    except (KeyError, TypeError, ValueError):
        return jsonify(error='Enter a valid weight.'), 400
    if not 20 <= weight <= 300:
        return jsonify(error='Weight must be between 20 and 300 kg.'), 400
    db().execute('INSERT INTO weight_logs(user_id,log_date,weight) VALUES(?,?,?) ON CONFLICT(user_id,log_date) DO UPDATE SET weight=excluded.weight',
                 (session['uid'], date, weight))
    db().commit()
    return jsonify(ok=True)


@app.post('/api/log')
@login_required
def save_log():
    """Daily Nutrition_Log: water glasses and calories consumed (any subset can be sent)."""
    d = request.get_json(silent=True) or {}
    date = parse_date(d.get('date'))
    if not date:
        return jsonify(error='Invalid date.'), 400
    fields = {}
    try:
        if 'glasses' in d:
            fields['water_glasses'] = int(d['glasses'])
            if not 0 <= fields['water_glasses'] <= 30: raise ValueError()
        if 'calories_consumed' in d:
            fields['calories_consumed'] = int(d['calories_consumed'])
            if not 0 <= fields['calories_consumed'] <= 20000: raise ValueError()
        if 'meals_eaten' in d:
            eaten = str(d['meals_eaten'])
            if len(set(eaten)) != len(eaten) or any(c not in MEAL_LETTER for c in eaten): raise ValueError()
            fields['meals_eaten'] = eaten
    except (TypeError, ValueError):
        return jsonify(error='Invalid log entry.'), 400
    conn = db()
    conn.execute('INSERT OR IGNORE INTO nutrition_logs(user_id,log_date) VALUES(?,?)', (session['uid'], date))
    if fields:
        sets = ','.join(f'{k}=?' for k in fields)
        conn.execute(f'UPDATE nutrition_logs SET {sets} WHERE user_id=? AND log_date=?', (*fields.values(), session['uid'], date))
    conn.commit()
    return jsonify(ok=True)


@app.post('/api/water')
@login_required
def save_water():
    """Water-glass tracker; stored in nutrition_logs."""
    return _save_water(request.get_json(silent=True) or {})


def _save_water(d):
    try:
        glasses = int(d['glasses']); date = parse_date(d['date'])
        if not date: raise ValueError()
    except (KeyError, TypeError, ValueError):
        return jsonify(error='Invalid water entry.'), 400
    if not 0 <= glasses <= 30:
        return jsonify(error='Invalid glass count.'), 400
    conn = db()
    conn.execute('INSERT INTO nutrition_logs(user_id,log_date,water_glasses) VALUES(?,?,?) ON CONFLICT(user_id,log_date) DO UPDATE SET water_glasses=excluded.water_glasses',
                 (session['uid'], date, glasses))
    conn.commit()
    return jsonify(ok=True)


@app.get('/api/today')
@login_required
def today():
    date = parse_date(request.args.get('date'))
    if not date:
        return jsonify(error='Invalid date.'), 400
    conn = db()
    log = conn.execute('SELECT water_glasses AS glasses,calories_consumed,meals_eaten FROM nutrition_logs WHERE user_id=? AND log_date=?', (session['uid'], date)).fetchone()
    return no_store(jsonify(log=dict(log) if log else {'glasses': 0, 'calories_consumed': 0, 'meals_eaten': ''}))


@app.get('/api/history')
@login_required
def history():
    uid = session['uid']; conn = db()
    weights = [dict(r) for r in conn.execute('SELECT log_date,weight FROM weight_logs WHERE user_id=? ORDER BY log_date', (uid,))]
    plans = [dict(r) for r in conn.execute('SELECT created_date AS log_date,target_calories AS calories,protein_g AS protein,carbs_g AS carbs,fats_g AS fats,bmi,water_litres FROM meal_plans WHERE user_id=? ORDER BY created_date DESC LIMIT 30', (uid,))]
    logs = [dict(r) for r in conn.execute('SELECT log_date,water_glasses AS glasses,calories_consumed FROM nutrition_logs WHERE user_id=? ORDER BY log_date DESC LIMIT 30', (uid,))]
    return no_store(jsonify(weights=weights, plans=plans, water=logs, logs=logs))


# ---------------------------------------------------------------- analytics
def build_report(uid, days=30):
    conn = db()
    user = conn.execute('SELECT id,name,email FROM users WHERE id=?', (uid,)).fetchone()
    profile = conn.execute('SELECT age,gender,height,weight,activity,goal,diet FROM profiles WHERE user_id=?', (uid,)).fetchone()
    since = (dt.date.today() - dt.timedelta(days=days)).isoformat()
    plans = {r['created_date']: dict(r) for r in conn.execute('SELECT * FROM meal_plans WHERE user_id=? AND created_date>=? ORDER BY created_date', (uid, since))}
    logs = {r['log_date']: dict(r) for r in conn.execute('SELECT * FROM nutrition_logs WHERE user_id=? AND log_date>=? ORDER BY log_date', (uid, since))}
    weights = {r['log_date']: r['weight'] for r in conn.execute('SELECT log_date,weight FROM weight_logs WHERE user_id=? AND log_date>=? ORDER BY log_date', (uid, since))}

    daily = []
    for date in sorted(set(plans) | set(logs) | set(weights)):
        p, l = plans.get(date), logs.get(date)
        daily.append({
            'date': date, 'weight': weights.get(date),
            'target_calories': p['target_calories'] if p else None,
            'calories_consumed': l['calories_consumed'] if l else None,
            'glasses': l['water_glasses'] if l else None,
            'water_target_glasses': round(p['water_litres'] * 1000 / 250) if p else None,
            'bmi': p['bmi'] if p else None,
        })

    def avg(values):
        values = [v for v in values if v is not None]
        return round(sum(values) / len(values), 1) if values else None

    both = [d for d in daily if d['target_calories'] and d['calories_consumed']]
    water_days = [d for d in daily if d['water_target_glasses'] and d['glasses'] is not None]
    w = [(d['date'], d['weight']) for d in daily if d['weight'] is not None]
    latest_plan = plans[max(plans)] if plans else None
    meals = []
    if latest_plan:
        meals = [dict(r) for r in conn.execute('SELECT mi.meal_type,mi.dish_name,mi.calories,(SELECT slug FROM foods WHERE name=mi.dish_name) AS slug FROM meal_items mi WHERE mi.plan_id=? ORDER BY mi.item_id', (latest_plan['plan_id'],))]
    summary = {
        'days': days,
        'plans_saved': len(plans),
        'avg_target_calories': avg([d['target_calories'] for d in daily]),
        'avg_calories_consumed': avg([d['calories_consumed'] for d in daily if d['calories_consumed']]),
        'calorie_adherence_pct': round(sum(d['calories_consumed'] / d['target_calories'] for d in both) / len(both) * 100) if both else None,
        'avg_glasses': avg([d['glasses'] for d in water_days]),
        'water_goal_days': sum(1 for d in water_days if d['glasses'] >= d['water_target_glasses']),
        'water_days_tracked': len(water_days),
        'weight_first': w[0][1] if w else None,
        'weight_last': w[-1][1] if w else None,
        'weight_change': round(w[-1][1] - w[0][1], 1) if len(w) >= 2 else None,
        'weight_entries': len(w),
        'latest_bmi': round(latest_plan['bmi'], 1) if latest_plan else None,
        'bmi_category': bmi_category(latest_plan['bmi']) if latest_plan else None,
        'avg_water_target': avg([d['water_target_glasses'] for d in water_days]),
    }
    tip = conn.execute('SELECT generated_tip,model_used,created_at FROM ai_recommendations WHERE user_id=? ORDER BY rec_id DESC LIMIT 1', (uid,)).fetchone()
    return {'user': dict(user) if user else None, 'profile': dict(profile) if profile else None, 'summary': summary, 'daily': daily,
            'latest_plan': latest_plan, 'meals': meals, 'tip': dict(tip) if tip else None}


@app.get('/api/analytics')
@login_required
def analytics():
    return no_store(jsonify(build_report(session['uid'])))


# ---------------------------------------------------------------- AI recommendation
GOAL_WORDS = {'loss': 'weight loss', 'maintain': 'weight maintenance', 'gain': 'weight gain'}


def rule_based_tip(report):
    s, profile = report['summary'], report['profile']
    parts = []
    cat = s['bmi_category']
    if cat == 'Underweight':
        parts.append('Your BMI is in the underweight range, so focus on calorie-dense whole foods such as nuts, dairy or legumes and add some strength training.')
    elif cat == 'Normal weight':
        parts.append('Your BMI is in the normal range, so keep your meals balanced and stay active to hold it there.')
    elif cat == 'Overweight':
        parts.append('Your BMI is in the overweight range, so keep portions moderate and add about 30 minutes of walking or cardio on most days.')
    elif cat == 'Obese':
        parts.append('Your BMI is in the obese range, so consider a structured, high-fibre meal plan and speak to a qualified nutritionist or doctor.')
    if s['avg_glasses'] is not None and s['avg_water_target']:
        if s['avg_glasses'] < 0.7 * s['avg_water_target']:
            parts.append(f"You are averaging {s['avg_glasses']:g} of about {s['avg_water_target']:g} glasses of water a day, so keep a bottle nearby and drink a glass with each meal.")
        else:
            parts.append(f"Your water habit is good at about {s['avg_glasses']:g} glasses a day. Keep it up.")
    if s['calorie_adherence_pct'] is not None:
        pct = s['calorie_adherence_pct']
        if pct > 110:
            parts.append(f'You are eating about {pct}% of your calorie target, so try smaller portions of the heaviest meal.')
        elif pct < 80:
            parts.append(f'You are logging only about {pct}% of your calorie target, so make sure you tick every meal you eat or add a healthy snack.')
        else:
            parts.append(f'Your logged food is close to your calorie target ({pct}%), which is a good rhythm.')
    if profile and s['weight_change'] is not None:
        goal, ch = profile['goal'], s['weight_change']
        if goal == 'loss' and ch > 0.3:
            parts.append(f'Your weight is up {ch:g} kg over this period while your goal is weight loss, so review snacks and portion sizes.')
        elif goal == 'gain' and ch < -0.3:
            parts.append(f'Your weight is down {abs(ch):g} kg while your goal is weight gain, so add an extra snack or a larger dinner.')
        elif goal == 'maintain' and abs(ch) > 1.5:
            parts.append(f'Your weight has moved {ch:+g} kg while your goal is maintenance, so adjust your portions slightly.')
    if not parts:
        return 'Generate your plan, then tick your meals and water glasses for a few days to get tips tailored to your habits.'
    return ' '.join(parts[:3])


def external_tip(report):
    """Optional: ask the AI for the tip. Returns None when no AI key is set or the call fails."""
    if not ai.is_configured():
        return None
    s, p = report['summary'], report['profile'] or {}
    facts = {**{k: p.get(k) for k in ('age', 'gender', 'goal', 'diet')}, **{k: s.get(k) for k in (
        'latest_bmi', 'bmi_category', 'avg_target_calories', 'avg_calories_consumed', 'calorie_adherence_pct', 'avg_glasses', 'avg_water_target', 'weight_change')}}
    prompt = ('You are a friendly nutrition coach inside a student project. Using only these aggregate facts, write a practical daily tip of at most '
              '3 short sentences. Do not give medical advice or diagnose anything.\n' + json.dumps(facts))
    try:
        return ai.call_model([{'role': 'user', 'content': prompt}], 'You write short, safe nutrition tips.', max_tokens=200, timeout=12)[:600]
    except ai.AIUnavailable:
        return None


@app.post('/api/tip')
@login_required
def new_tip():
    report = build_report(session['uid'])
    tip = external_tip(report)
    model = ai.model_name() if tip else RULE_MODEL
    if not tip:
        tip = rule_based_tip(report)
    db().execute('INSERT INTO ai_recommendations(user_id,generated_tip,model_used) VALUES(?,?,?)', (session['uid'], tip, model))
    db().commit()
    return jsonify(ok=True, tip={'generated_tip': tip, 'model_used': model})


# ---------------------------------------------------------------- exports (CSV and PDF)
@app.get('/api/report.csv')
@login_required
def report_csv():
    report = build_report(session['uid'], days=365)
    out = io.StringIO()
    wr = csv.writer(out)
    wr.writerow(['date', 'weight_kg', 'target_calories', 'calories_consumed', 'bmi', 'water_target_glasses', 'water_glasses'])
    for d in report['daily']:
        wr.writerow([d['date'], d['weight'] if d['weight'] is not None else '', d['target_calories'] or '', d['calories_consumed'] if d['calories_consumed'] is not None else '',
                     round(d['bmi'], 1) if d['bmi'] else '', d['water_target_glasses'] or '', d['glasses'] if d['glasses'] is not None else ''])
    resp = Response('\ufeff' + out.getvalue(), mimetype='text/csv')
    resp.headers['Content-Disposition'] = f'attachment; filename=nutrition_report_{dt.date.today().isoformat()}.csv'
    return no_store(resp)


def pdf_text(value):
    """Keep text inside the characters the built-in PDF fonts can draw."""
    return xml_escape(str(value).encode('cp1252', 'replace').decode('cp1252'))


def build_pdf(report):
    from reportlab.lib.pagesizes import A4
    from reportlab.lib import colors
    from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
    from reportlab.lib.units import mm
    from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, KeepTogether
    from reportlab.graphics.shapes import Drawing, String, Rect
    from reportlab.graphics.charts.barcharts import VerticalBarChart
    from reportlab.graphics.charts.linecharts import HorizontalLineChart

    green, gold, blue = colors.HexColor('#2f7d46'), colors.HexColor('#f2a81d'), colors.HexColor('#2a7fb8')
    ink, line = colors.HexColor('#15321f'), colors.HexColor('#dce3d2')
    styles = getSampleStyleSheet()
    h1 = ParagraphStyle('h1', parent=styles['Title'], textColor=ink, fontSize=20, spaceAfter=2)
    h2 = ParagraphStyle('h2', parent=styles['Heading2'], textColor=green, fontSize=13, spaceBefore=12, spaceAfter=6)
    body = ParagraphStyle('body', parent=styles['BodyText'], fontSize=10, leading=14, textColor=ink)
    small = ParagraphStyle('small', parent=body, fontSize=8, leading=11, textColor=colors.HexColor('#5b6e60'))

    def table(rows, widths, header=True):
        t = Table(rows, colWidths=widths, hAlign='LEFT')
        style = [('FONTSIZE', (0, 0), (-1, -1), 9), ('TEXTCOLOR', (0, 0), (-1, -1), ink), ('GRID', (0, 0), (-1, -1), 0.5, line),
                 ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'), ('TOPPADDING', (0, 0), (-1, -1), 4), ('BOTTOMPADDING', (0, 0), (-1, -1), 4)]
        if header:
            style += [('BACKGROUND', (0, 0), (-1, 0), green), ('TEXTCOLOR', (0, 0), (-1, 0), colors.white), ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold')]
        else:
            style += [('BACKGROUND', (0, 0), (0, -1), colors.HexColor('#f1f4ea')), ('FONTNAME', (0, 0), (0, -1), 'Helvetica-Bold')]
        t.setStyle(TableStyle(style))
        return t

    def legend(d, items, y):
        x = 40
        for label, col in items:
            d.add(Rect(x, y, 8, 8, fillColor=col, strokeColor=col))
            d.add(String(x + 12, y, label, fontSize=8, fillColor=ink))
            x += 110

    def bar_chart(daily, key_a, key_b, label_a, label_b, col_a, col_b):
        rows = [d for d in daily if d[key_a] or d[key_b]][-14:]
        if not rows:
            return None
        d = Drawing(480, 200)
        c = VerticalBarChart()
        c.x, c.y, c.width, c.height = 40, 40, 420, 130
        c.data = [[r[key_a] or 0 for r in rows], [r[key_b] or 0 for r in rows]]
        c.categoryAxis.categoryNames = [r['date'][5:] for r in rows]
        c.categoryAxis.labels.fontSize = 7
        c.categoryAxis.labels.angle = 45
        c.categoryAxis.labels.boxAnchor = 'ne'
        c.categoryAxis.labels.dy = -2
        c.valueAxis.valueMin = 0
        c.valueAxis.labels.fontSize = 7
        c.bars[0].fillColor, c.bars[1].fillColor = col_a, col_b
        c.barWidth = 5
        c.groupSpacing = 6
        d.add(c)
        legend(d, [(label_a, col_a), (label_b, col_b)], 182)
        return d

    def weight_chart(daily):
        rows = [r for r in daily if r['weight'] is not None][-14:]
        if len(rows) < 2:
            return None
        d = Drawing(480, 190)
        c = HorizontalLineChart()
        c.x, c.y, c.width, c.height = 40, 40, 420, 120
        c.data = [[r['weight'] for r in rows]]
        c.categoryAxis.categoryNames = [r['date'][5:] for r in rows]
        c.categoryAxis.labels.fontSize = 7
        c.categoryAxis.labels.angle = 45
        c.categoryAxis.labels.boxAnchor = 'ne'
        c.categoryAxis.labels.dy = -2
        lo, hi = min(c.data[0]), max(c.data[0])
        c.valueAxis.valueMin, c.valueAxis.valueMax = int(lo) - 1, int(hi) + 2
        c.valueAxis.labels.fontSize = 7
        c.lines[0].strokeColor = green
        c.lines[0].strokeWidth = 2
        d.add(c)
        legend(d, [('Weight (kg)', green)], 172)
        return d

    s, profile, user = report['summary'], report['profile'], report['user']
    goal_names = {'loss': 'Weight loss', 'maintain': 'Maintenance', 'gain': 'Weight gain'}
    diet_names = {'veg': 'Vegetarian', 'nonveg': 'Non-vegetarian', 'vegan': 'Vegan'}
    fmt = lambda v, suffix='': '-' if v is None else f'{v:g}{suffix}'

    story = [Paragraph('Daily Nutrition Advisor - Health Analytics Report', h1),
             Paragraph(pdf_text(f"Prepared for {user['name']} ({user['email']}) on {dt.date.today().strftime('%d %B %Y')}. Covers the last {s['days']} days."), small)]

    if profile:
        story += [Paragraph('Profile', h2), table([
            ['Age', profile['age'], 'Gender', str(profile['gender']).capitalize()],
            ['Height', f"{profile['height']:g} cm", 'Weight', f"{profile['weight']:g} kg"],
            ['Goal', goal_names.get(profile['goal'], profile['goal']), 'Diet', diet_names.get(profile['diet'], profile['diet'])]],
            [30 * mm, 50 * mm, 30 * mm, 50 * mm], header=False)]

    lp = report['latest_plan']
    if lp:
        story += [Paragraph(f"Latest plan ({lp['created_date']})", h2), table([
            ['Calories', 'Protein', 'Carbs', 'Fats', 'Water', 'BMI'],
            [f"{lp['target_calories']} kcal", f"{lp['protein_g']:g} g", f"{lp['carbs_g']:g} g", f"{lp['fats_g']:g} g", f"{lp['water_litres']:.1f} L", f"{lp['bmi']:.1f} ({s['bmi_category']})"]],
            [28 * mm, 24 * mm, 24 * mm, 24 * mm, 24 * mm, 46 * mm])]
        if report['meals']:
            rows = [['Meal', 'Dish', 'Calories']] + [[m['meal_type'].capitalize(), Paragraph(pdf_text(m['dish_name']), body), f"{m['calories']} kcal"] for m in report['meals']]
            story += [Spacer(1, 6), table(rows, [26 * mm, 118 * mm, 26 * mm])]
    else:
        story.append(Paragraph('No nutrition plan has been saved yet. Generate a plan while logged in.', body))

    story += [Paragraph('Summary', h2), table([
        ['Plans saved', s['plans_saved'], 'Average target', fmt(s['avg_target_calories'], ' kcal')],
        ['Average eaten', fmt(s['avg_calories_consumed'], ' kcal'), 'Calorie adherence', fmt(s['calorie_adherence_pct'], '%')],
        ['Average water', fmt(s['avg_glasses'], ' glasses'), 'Water goal met', f"{s['water_goal_days']} of {s['water_days_tracked']} days"],
        ['Weight change', fmt(s['weight_change'], ' kg'), 'Weight entries', s['weight_entries']]],
        [32 * mm, 50 * mm, 36 * mm, 50 * mm], header=False)]

    story.append(Paragraph('Charts', h2))
    c1 = bar_chart(report['daily'], 'target_calories', 'calories_consumed', 'Target kcal', 'Eaten kcal', green, gold)
    c2 = bar_chart(report['daily'], 'water_target_glasses', 'glasses', 'Water target', 'Glasses drunk', colors.HexColor('#9fc9e6'), blue)
    c3 = weight_chart(report['daily'])
    for title, chart in (('Calories: target vs eaten', c1), ('Water glasses: target vs drunk', c2), ('Weight trend', c3)):
        if chart:
            story.append(KeepTogether([Paragraph(title, body), chart]))
    if not (c1 or c2 or c3):
        story.append(Paragraph('Not enough logged data for charts yet. Tick meals, tap water glasses and save your weight for a few days.', body))

    if report['tip']:
        story += [Paragraph('Daily tip', h2), Paragraph(pdf_text(report['tip']['generated_tip']), body), Paragraph(pdf_text(f"Generated by: {report['tip']['model_used']}"), small)]
    story += [Spacer(1, 14), Paragraph('Calorie, BMI and water values are educational estimates and not medical advice. Consult a healthcare professional before changing your diet.', small)]

    buf = io.BytesIO()
    SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm, bottomMargin=16 * mm,
                      title='Nutrition Analytics Report', author='Daily Nutrition Advisor').build(story)
    return buf.getvalue()


@app.get('/api/report.pdf')
@login_required
def report_pdf():
    try:
        pdf = build_pdf(build_report(session['uid']))
    except ImportError:
        return jsonify(error='PDF library missing. Run: pip install -r requirements.txt'), 503
    resp = Response(pdf, mimetype='application/pdf')
    resp.headers['Content-Disposition'] = f'attachment; filename=nutrition_report_{dt.date.today().isoformat()}.pdf'
    return no_store(resp)


# ---------------------------------------------------------------- calculations and food database (no login needed)
@app.post('/api/calculate')
def api_calculate():
    """BMI, BMR, TDEE, calories, macros, water and a matching meal plan (with pictures) for one week."""
    d = request.get_json(silent=True) or {}
    try:
        return no_store(jsonify(nl.calculate(d, load_foods(), d.get('name', ''))))
    except nl.InputError as e:
        return jsonify(error=str(e)), 400


@app.post('/api/swap')
def api_swap():
    """Another dish for one meal. 'exclude' lists the slugs already shown."""
    d = request.get_json(silent=True) or {}
    try:
        profile = nl.clean_profile(d)
        meal = d.get('meal')
        if meal not in [m for m, _, _ in nl.MEAL_SHARE]:
            raise nl.InputError('Unknown meal.')
        calories = nl.calorie_target(nl.bmr_value(profile['weight'], profile['height'], profile['age'], profile['gender']) * profile['activity'],
                                     profile['goal'], profile['gender'])[0]
        exclude = [str(s) for s in (d.get('exclude') or [])][:30]
        item = nl.pick_meal(load_foods(), profile, calories, meal, offset=0, exclude=exclude)
    except nl.InputError as e:
        return jsonify(error=str(e)), 400
    if not item:
        return jsonify(error='No dish found for this meal.'), 404
    return no_store(jsonify(item=item))


# ---------------------------------------------------------------- AI assistant and food photo scan
def ai_error(e):
    status = {'no_key': 503, 'busy': 429}.get(e.code, 502)
    return jsonify(error=e.message, code=e.code), status


@app.get('/api/ai/status')
def ai_status():
    return no_store(jsonify(available=ai.is_configured(), model=ai.model_name() if ai.is_configured() else None))


@app.post('/api/ai/chat')
def ai_chat():
    if too_many_attempts(limit=20, bucket='ai'):
        return jsonify(error='You are asking very quickly. Wait a minute and try again.', code='busy'), 429
    d = request.get_json(silent=True) or {}
    try:
        return no_store(jsonify(reply=ai.chat(d.get('messages'), d.get('context'))))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    except ai.AIUnavailable as e:
        return ai_error(e)


@app.post('/api/ai/food-image')
def ai_food_image():
    if too_many_attempts(limit=10, bucket='ai-image'):
        return jsonify(error='Too many photos in a short time. Wait a minute and try again.', code='busy'), 429
    d = request.get_json(silent=True) or {}
    try:
        return no_store(jsonify(result=ai.analyze_food_photo(d.get('image'), d.get('media_type', 'image/jpeg'))))
    except ValueError as e:
        return jsonify(error=str(e)), 400
    except ai.AIUnavailable as e:
        return ai_error(e)


@app.errorhandler(413)
def too_large(_e):
    return jsonify(error='That file is too large. Use a photo under 5 MB.'), 413


@app.post('/api/grocery')
def api_grocery():
    d = request.get_json(silent=True) or {}
    items = [i for i in (d.get('items') or []) if isinstance(i, dict)]
    if not items:
        return jsonify(error='No meals to shop for.'), 400
    return no_store(jsonify(grocery.build(items)))


@app.get('/api/achievements')
@login_required
def api_achievements():
    uid, conn = session['uid'], db()
    since = (dt.date.today() - dt.timedelta(days=400)).isoformat()
    d = dt.date.fromisoformat
    logs = {d(r['log_date']): {'kcal': r['calories_consumed'], 'glasses': r['water_glasses'], 'meals': r['meals_eaten']}
            for r in conn.execute('SELECT * FROM nutrition_logs WHERE user_id=? AND log_date>=?', (uid, since))}
    plans = {d(r['created_date']): {'target': r['target_calories'], 'glasses': max(1, round(r['water_litres'] * 4))}
             for r in conn.execute('SELECT created_date,target_calories,water_litres FROM meal_plans WHERE user_id=?', (uid,))}
    weights = conn.execute('SELECT COUNT(*) FROM weight_logs WHERE user_id=?', (uid,)).fetchone()[0]
    return no_store(jsonify(achievements.compute(logs, plans, weights, dt.date.today())))


@app.get('/api/photos')
def api_photos():
    """Real photos the user dropped into static/img/food/photos/ (slug -> file extension). Pictures fall back to the drawings."""
    folder = BASE / 'static' / 'img' / 'food' / 'photos'
    found = {f.stem: f.suffix for f in folder.glob('*') if f.suffix.lower() in ('.jpg', '.jpeg', '.png', '.webp')} if folder.is_dir() else {}
    return no_store(jsonify(found))


@app.get('/api/foods')
def api_foods():
    q = request.args.get('q', '').strip().lower()[:40]
    diet = request.args.get('diet', '')
    foods = load_foods()
    if diet in nl.DIET_ALLOWS:
        foods = [f for f in foods if f['diet'] in nl.DIET_ALLOWS[diet]]
    if q:
        foods = [f for f in foods if q in f['name'].lower()]
    return no_store(jsonify(foods=foods[:60]))


# ---------------------------------------------------------------- administrator
@app.get('/api/admin/overview')
@admin_required
def admin_overview():
    conn = db()
    count = lambda sql: conn.execute(sql).fetchone()[0]
    recent = [dict(r) for r in conn.execute('SELECT u.name,u.email,p.created_date AS log_date,p.target_calories AS calories,p.bmi FROM meal_plans p JOIN users u ON u.id=p.user_id ORDER BY p.created_date DESC,p.plan_id DESC LIMIT 20')]
    users = [dict(r) for r in conn.execute('SELECT u.id,u.name,u.email,u.created_at,(SELECT COUNT(*) FROM meal_plans p WHERE p.user_id=u.id) AS plans FROM users u ORDER BY u.id DESC LIMIT 100')]
    return no_store(jsonify(total_users=count('SELECT COUNT(*) FROM users'), total_plans=count('SELECT COUNT(*) FROM meal_plans'),
                            total_weight_entries=count('SELECT COUNT(*) FROM weight_logs'), total_tips=count('SELECT COUNT(*) FROM ai_recommendations'),
                            recent_activity=recent, users=users))


@app.delete('/api/admin/users/<int:user_id>')
@admin_required
def admin_delete_user(user_id):
    cur = db().execute('DELETE FROM users WHERE id=?', (user_id,))
    db().commit()
    if not cur.rowcount:
        return jsonify(error='User not found.'), 404
    return jsonify(ok=True)


@app.post('/api/admin/foods')
@admin_required
def admin_add_food():
    d = request.get_json(silent=True) or {}
    try:
        name = str(d['name']).strip()[:80]
        diet, meals = d['diet'], ''.join(sorted(set(str(d['meals'])) & set('blsd')))
        calories = int(d['calories']); protein = float(d['protein_g']); carbs = float(d['carbs_g']); fats = float(d['fats_g'])
        if len(name) < 3 or diet not in nl.DIET_ALLOWS or not meals or not 20 <= calories <= 2000 or min(protein, carbs, fats) < 0 or max(protein, carbs, fats) > 300:
            raise ValueError()
    except (KeyError, TypeError, ValueError):
        return jsonify(error='Enter a name, diet, at least one meal and sensible nutrition numbers.'), 400
    conn = db()
    base = 'c-' + (re.sub(r'[^a-z0-9]+', '-', name.lower()).strip('-') or 'dish')
    slug, n = base, 1
    while conn.execute('SELECT 1 FROM foods WHERE slug=?', (slug,)).fetchone():
        n += 1; slug = f'{base}-{n}'
    conn.execute('INSERT INTO foods(slug,name,diet,meals,calories,protein_g,carbs_g,fats_g,builtin) VALUES(?,?,?,?,?,?,?,?,0)',
                 (slug, name, diet, meals, calories, protein, carbs, fats))
    conn.commit()
    return jsonify(ok=True, slug=slug)


@app.get('/api/admin/foods')
@admin_required
def admin_foods():
    return no_store(jsonify(foods=load_foods()))


@app.delete('/api/admin/foods/<int:food_id>')
@admin_required
def admin_delete_food(food_id):
    cur = db().execute('DELETE FROM foods WHERE food_id=? AND builtin=0', (food_id,))
    db().commit()
    if not cur.rowcount:
        return jsonify(error='Only dishes you added can be removed.'), 404
    return jsonify(ok=True)


@app.errorhandler(404)
def not_found(_):
    return jsonify(error='Route not found.'), 404


if __name__ == '__main__':
    app.run(host='127.0.0.1', port=5000, debug=IS_DEBUG)
