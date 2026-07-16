from flask import Flask, request, render_template, redirect, url_for, session, jsonify, send_file, send_from_directory
import os
import json
import re
import zipfile
from io import BytesIO
from datetime import datetime, timedelta
import time
import requests

app = Flask(__name__)
app.secret_key = "your_secret_key_here"

# ========== 配置 ==========
# 项目根目录
BASE_DIR = "/home/Nuhub/my_website"

# DeepSeek API 配置
DEEPSEEK_API_KEY = "sk-28c2c1388cc64d6d85abdc979e831197"
DEEPSEEK_API_URL = "https://api.deepseek.com/v1/chat/completions"

# 本地违禁词列表
FORBIDDEN_WORDS = ["脏话1", "脏话2", "政治敏感词"]

# 文件路径配置
UPLOAD_FOLDER = os.path.join(BASE_DIR, "static", "uploads")
USERS_FILE = os.path.join(BASE_DIR, "users.json")
BANNED_FILE = os.path.join(BASE_DIR, "banned.json")
LOGS_FILE = os.path.join(BASE_DIR, "logs.json")
ATTACK_FILE = os.path.join(BASE_DIR, "attack_state.json")
MESSAGES_FILE = os.path.join(BASE_DIR, "messages.json")
RANK_FILE = os.path.join(BASE_DIR, "rank.json")
TRAVEL_FILE = os.path.join(BASE_DIR, "travel.json")
PRIVATE_MESSAGES_FILE = os.path.join(BASE_DIR, "private_messages.json")
FEEDBACK_FILE = os.path.join(BASE_DIR, "feedback.json")
ANNOUNCEMENT_FILE = os.path.join(BASE_DIR, "announcement.json")
ACHIEVEMENTS_FILE = os.path.join(BASE_DIR, "achievements.json")
PREVIEW_FILE = os.path.join(BASE_DIR, "preview_data.json")
TEACHER_APPS_FILE = os.path.join(BASE_DIR, "teacher_applications.json")
MAINTENANCE_FILE = os.path.join(BASE_DIR, "maintenance.json")
ALBUMS_FILE = os.path.join(BASE_DIR, "albums.json")
SETTINGS_FILE = os.path.join(BASE_DIR, "settings.json")

MAX_LOG_ENTRIES = 50
MAX_IMAGE_SIZE = 5 * 1024 * 1024
MAX_VIDEO_SIZE = 100 * 1024 * 1024
MAX_AUDIO_SIZE = 20 * 1024 * 1024
MAX_CHAT_FILE_SIZE = 1 * 1024 * 1024

# 创建必要的目录
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
for sub in ["images", "videos", "audio", "originals", "thumbnails", "chat_files", "recordings", "avatars", "feedback"]:
    os.makedirs(os.path.join(UPLOAD_FOLDER, sub), exist_ok=True)


# ========== 全局变量（所有模板可用） ==========
@app.context_processor
def inject_global_vars():
    return {
        'app_version': 'v1.1.0 Pro'
    }


# ========== 工具函数 ==========
def load_json(file):
    if os.path.exists(file):
        with open(file, "r", encoding="utf-8") as f:
            return json.load(f)
    return {}

def save_json(file, data):
    with open(file, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def load_users():
    users = load_json(USERS_FILE)
    for u in users:
        if isinstance(users[u], dict) and "role" in users[u]:
            if "avatar" not in users[u]:
                users[u]["avatar"] = None
            if "nickname" not in users[u]:
                users[u]["nickname"] = u
            if "nickname_changes" not in users[u]:
                users[u]["nickname_changes"] = 0
            if "last_nickname_change" not in users[u]:
                users[u]["last_nickname_change"] = None
            if "achievements" not in users[u]:
                users[u]["achievements"] = []
            if "checkin_days" not in users[u]:
                users[u]["checkin_days"] = 0
            if "last_checkin" not in users[u]:
                users[u]["last_checkin"] = None
    return users

def save_users(data):
    save_json(USERS_FILE, data)

def load_banned():
    return load_json(BANNED_FILE)

def save_banned(data):
    save_json(BANNED_FILE, data)

def load_logs():
    logs = load_json(LOGS_FILE)
    if len(logs) > MAX_LOG_ENTRIES:
        logs = logs[-MAX_LOG_ENTRIES:]
        save_json(LOGS_FILE, logs)
    return logs

def add_log(entry):
    logs = load_logs()
    entry["t"] = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    logs.append(entry)
    if len(logs) > MAX_LOG_ENTRIES:
        logs = logs[-MAX_LOG_ENTRIES:]
    save_json(LOGS_FILE, logs)

def load_attack():
    return load_json(ATTACK_FILE)

def save_attack(data):
    save_json(ATTACK_FILE, data)

def load_messages():
    if os.path.exists(MESSAGES_FILE):
        with open(MESSAGES_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return []

def save_messages(messages):
    with open(MESSAGES_FILE, "w", encoding="utf-8") as f:
        json.dump(messages, f, ensure_ascii=False, indent=2)

def load_private_messages():
    return load_json(PRIVATE_MESSAGES_FILE)

def save_private_messages(data):
    save_json(PRIVATE_MESSAGES_FILE, data)

def load_travel_data():
    return load_json(TRAVEL_FILE)

def save_travel_data(data):
    save_json(TRAVEL_FILE, data)

def get_rank_data():
    data = load_json(RANK_FILE)
    if "users" not in data:
        data["users"] = {}
    if "next_settle" not in data:
        data["next_settle"] = "2026-07-18 00:00:00"
    if "settle_history" not in data:
        data["settle_history"] = []
    save_rank_data(data)
    return data

def save_rank_data(data):
    save_json(RANK_FILE, data)

def load_achievements():
    return load_json(ACHIEVEMENTS_FILE)

def load_preview_data():
    return load_json(PREVIEW_FILE)

def load_announcement():
    return load_json(ANNOUNCEMENT_FILE)

def save_announcement(data):
    save_json(ANNOUNCEMENT_FILE, data)

def load_albums():
    return load_json(ALBUMS_FILE)

def save_albums(data):
    save_json(ALBUMS_FILE, data)

def load_settings():
    default = {"disabled_features": {}, "updated_at": None}
    data = load_json(SETTINGS_FILE)
    if not data:
        return default
    return data

def save_settings(data):
    save_json(SETTINGS_FILE, data)

def get_user_role(username):
    users = load_users()
    if username in users:
        return users[username].get("role")
    return None

def is_admin(username):
    role = get_user_role(username)
    return role in ["super_admin", "admin"]

def is_teacher(username):
    return get_user_role(username) == "teacher"

def is_super_admin(username):
    return get_user_role(username) == "super_admin"

def get_display_name(username, role=None):
    users = load_users()
    if username in users and users[username].get("nickname"):
        return users[username]["nickname"]
    if role == "super_admin":
        return "聂子恒"
    elif role == "teacher":
        return username + "老师"
    else:
        return username

def add_system_message(content):
    messages = load_messages()
    messages.append({
        "sender": "系统",
        "username": "system",
        "role": "system",
        "content": content,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "timestamp": int(time.time()),
        "is_recalled": False,
        "is_announcement": False
    })
    if len(messages) > 200:
        messages = messages[-200:]
    save_messages(messages)

def calculate_level(xp):
    if xp < 2000:
        return 0
    level = 0
    required = 2000
    remaining = xp
    while remaining >= required:
        remaining -= required
        level += 1
        required += 250
    return level

def get_rank_by_score(score):
    if score >= 3000:
        return {"name": "爱上雷神", "icon": "⚡"}
    elif score >= 2200:
        return {"name": "下界合金", "icon": "🔥"}
    elif score >= 1500:
        return {"name": "钻石", "icon": "💎"}
    elif score >= 1000:
        return {"name": "黄金", "icon": "🥇"}
    elif score >= 600:
        return {"name": "铁块", "icon": "🔩"}
    elif score >= 300:
        return {"name": "煤炭", "icon": "⚫"}
    elif score >= 100:
        return {"name": "石头", "icon": "🪨"}
    else:
        return {"name": "木头", "icon": "🪵"}


# ========== 功能开关 ==========
def is_feature_enabled(feature_name):
    """检查功能是否启用（超管不受限制）"""
    username = session.get("username")
    if username and is_super_admin(username):
        return True
    settings = load_settings()
    disabled = settings.get("disabled_features", {})
    return not disabled.get(feature_name, False)

def feature_check(feature_name):
    """装饰器：检查功能是否启用"""
    def decorator(f):
        def wrapper(*args, **kwargs):
            if not is_feature_enabled(feature_name):
                return jsonify({"success": False, "msg": f"⚠️ {feature_name} 功能已被管理员禁用"})
            return f(*args, **kwargs)
        return wrapper
    return decorator


# ========== DeepSeek 敏感词检测 ==========
def check_sensitive_with_deepseek(text):
    if not DEEPSEEK_API_KEY or DEEPSEEK_API_KEY == "sk-你的密钥":
        return False, None

    headers = {
        "Authorization": f"Bearer {DEEPSEEK_API_KEY}",
        "Content-Type": "application/json"
    }

    payload = {
        "model": "deepseek-chat",
        "messages": [
            {"role": "system", "content": "你是一个内容安全审核助手。请判断用户消息是否包含违规内容（色情、暴力、政治敏感、辱骂、诈骗等）。只回答JSON格式：{\"is_sensitive\": true/false, \"reason\": \"原因\"}"},
            {"role": "user", "content": text}
        ],
        "temperature": 0.1
    }

    try:
        response = requests.post(DEEPSEEK_API_URL, headers=headers, json=payload, timeout=5)
        if response.status_code == 200:
            result = response.json()
            content = result.get("choices", [{}])[0].get("message", {}).get("content", "{}")
            data = json.loads(content)
            return data.get("is_sensitive", False), data.get("reason", "")
    except Exception as e:
        print(f"DeepSeek 调用失败: {e}")

    return False, None

def check_sensitive(text):
    for word in FORBIDDEN_WORDS:
        if word in text:
            return True, f"包含违禁词：{word}"

    is_sensitive, reason = check_sensitive_with_deepseek(text)
    if is_sensitive:
        return True, reason

    return False, None



# ========== S3 存储（用 requests 手动实现） ==========
import requests
import xml.etree.ElementTree as ET
import io
from requests.auth import HTTPBasicAuth

S3_ENDPOINT = 'https://s3.cstcloud.cn'
S3_ACCESS_KEY = 'AKIA7YA8NFTR2AC9CVV3'
S3_SECRET_KEY = 'IN3/VW5H3K/57CUTSFN2WCOAQX4VUPKGS7CNSHLR'
S3_BUCKET = '3b5b54782ad54fc1a2fdede8920f5dd1'
S3_ROOT = 'images/'

def upload_to_webdav(file_stream, filename):
    url = f"{S3_ENDPOINT}/{S3_BUCKET}/{S3_ROOT}{filename}"
    response = requests.put(
        url,
        data=file_stream,
        auth=HTTPBasicAuth(S3_ACCESS_KEY, S3_SECRET_KEY),
        timeout=30
    )
    response.raise_for_status()
    return url

def download_from_webdav(filename):
    url = f"{S3_ENDPOINT}/{S3_BUCKET}/{S3_ROOT}{filename}"
    response = requests.get(
        url,
        auth=HTTPBasicAuth(S3_ACCESS_KEY, S3_SECRET_KEY),
        timeout=30
    )
    response.raise_for_status()
    return response.content

def delete_from_webdav(filename):
    url = f"{S3_ENDPOINT}/{S3_BUCKET}/{S3_ROOT}{filename}"
    response = requests.delete(
        url,
        auth=HTTPBasicAuth(S3_ACCESS_KEY, S3_SECRET_KEY),
        timeout=30
    )
    response.raise_for_status()

def list_webdav_files():
    url = f"{S3_ENDPOINT}/{S3_BUCKET}/?prefix={S3_ROOT}"
    response = requests.get(
        url,
        auth=HTTPBasicAuth(S3_ACCESS_KEY, S3_SECRET_KEY),
        timeout=30
    )
    response.raise_for_status()

    root = ET.fromstring(response.text)
    namespaces = {'s3': 'http://s3.amazonaws.com/doc/2006-03-01/'}
    files = []
    for content in root.findall('.//s3:Contents', namespaces):
        key = content.find('s3:Key', namespaces)
        if key is not None and key.text:
            name = key.text.replace(S3_ROOT, '')
            if name and name != '':
                files.append(name)
    return files
# ========== Cookie 自动跳转 ==========
@app.route("/api/check_session")
def check_session():
    if "username" in session:
        return jsonify({"logged_in": True, "username": session.get("username")})
    return jsonify({"logged_in": False})


# ========== 登录 ==========
@app.route("/", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        role = request.form.get("role")
        username = request.form.get("username")
        password = request.form.get("password")

        users = load_users()

        if role == "admin":
            if username in users and users[username].get("password") == password:
                session["username"] = username
                session["role"] = users[username].get("role")
                add_log({"u": username, "e": "login"})
                return redirect(url_for("index"))
            else:
                return render_template("login.html", error="用户名或密码错误")

        elif role == "teacher":
            teacher_name = request.form.get("teacher_name")
            teacher_password = request.form.get("teacher_password")
            if teacher_name in users and users[teacher_name].get("password") == teacher_password and users[teacher_name].get("role") == "teacher":
                session["username"] = teacher_name
                session["role"] = "teacher"
                add_log({"u": teacher_name, "e": "login"})
                return redirect(url_for("index"))
            else:
                return render_template("login.html", error="姓名或密码错误")

        elif role == "student":
            name = request.form.get("student_name", "").strip()
            password = request.form.get("password", "").strip()

            print(f"DEBUG: 登录尝试 - name='{name}', password='{password}'")
            print(f"DEBUG: users keys = {list(users.keys())}")

            if name not in users:
                print(f"DEBUG: 用户 '{name}' 不存在")
                return render_template("login.html", error="用户名不存在")

            stored_password = users[name].get("password")
            print(f"DEBUG: stored_password='{stored_password}'")

            if stored_password == password:
                session["username"] = name
                session["role"] = users[name].get("role")
                add_log({"u": name, "e": "login"})
                return redirect(url_for("index"))
            else:
                print(f"DEBUG: 密码不匹配 - 输入='{password}', 存储='{stored_password}'")
                return render_template("login.html", error="密码错误")

    return render_template("login.html")

# ========== 新用户注册 ==========
@app.route("/newuser", methods=["GET", "POST"])
def newuser():
    if request.method == "POST":
        name = request.form.get("student_name")
        student_id = request.form.get("student_id")
        invite_code = request.form.get("invite_code")
        phone = request.form.get("phone")
        birthday = request.form.get("birthday")
        password = request.form.get("password")
        confirm = request.form.get("confirm_password")

        users = load_users()

        if password != confirm:
            return render_template("newuser.html", error="两次密码不一致")

        if not re.match(r'^[\u4e00-\u9fa5]{2,10}$', name):
            return render_template("newuser.html", error="姓名格式错误（2-10个汉字）")

        if not re.match(r'^\d{6,12}$', student_id):
            return render_template("newuser.html", error="学号格式错误（6-12位数字）")

        if invite_code != users.get("invite_code"):
            return render_template("newuser.html", error="邀请码错误")

        if name in users:
            return render_template("newuser.html", error="该姓名已注册")

        if not re.match(r'^\d{11}$', phone):
            return render_template("newuser.html", error="手机号格式错误（11位数字）")

        if not re.match(r'^\d{4}-\d{2}-\d{2}$', birthday):
            return render_template("newuser.html", error="生日格式错误（YYYY-MM-DD）")

        try:
            bdate = datetime.strptime(birthday, "%Y-%m-%d")
            if bdate.year < 2013 or bdate.year > 2014:
                return render_template("newuser.html", error="出生年份必须在2013-2014之间")
        except:
            return render_template("newuser.html", error="生日格式错误")

        users[name] = {
            "password": password,
            "role": "student",
            "phone": phone,
            "birthday": birthday,
            "student_id": student_id,
            "safe": False,
            "last_login": datetime.now().strftime("%Y-%m-%d"),
            "device_type": "",
            "avatar": None,
            "nickname": name,
            "nickname_changes": 0,
            "last_nickname_change": None,
            "achievements": [],
            "checkin_days": 0,
            "last_checkin": None
        }
        save_users(users)
        session["username"] = name
        session["role"] = "student"
        add_log({"u": name, "e": "register"})
        return redirect(url_for("index"))

    return render_template("newuser.html")


# ========== 忘记密码 ==========
@app.route("/forgot_password")
def forgot_password_page():
    return render_template("forgot_password.html")


@app.route("/api/user/verify_identity", methods=["POST"])
def verify_identity():
    data = request.json
    name = data.get("name", "").strip()
    phone = data.get("phone", "").strip()
    birthday = data.get("birthday", "").strip()

    if not name or not phone or not birthday:
        return jsonify({"success": False, "msg": "请填写完整信息"})

    users = load_users()
    if name not in users:
        return jsonify({"success": False, "msg": "姓名不存在"})

    user = users[name]
    if user.get("phone") != phone:
        return jsonify({"success": False, "msg": "手机号不匹配"})

    if user.get("birthday") != birthday:
        return jsonify({"success": False, "msg": "生日不匹配"})

    return jsonify({"success": True, "msg": "验证通过"})


@app.route("/api/user/forgot_password", methods=["POST"])
def forgot_password():
    data = request.json
    name = data.get("name", "").strip()
    new_password = data.get("new_password", "").strip()
    confirm_password = data.get("confirm_password", "").strip()

    if not name or not new_password or not confirm_password:
        return jsonify({"success": False, "msg": "请填写完整信息"})

    if len(new_password) < 6:
        return jsonify({"success": False, "msg": "新密码至少 6 位"})

    if new_password != confirm_password:
        return jsonify({"success": False, "msg": "两次密码不一致"})

    users = load_users()
    if name not in users:
        return jsonify({"success": False, "msg": "用户不存在"})

    if users[name].get("password") == new_password:
        return jsonify({"success": False, "msg": "新密码不能与旧密码相同"})

    users[name]["password"] = new_password
    save_users(users)
    add_log({"u": name, "e": "reset_password"})

    return jsonify({"success": True, "msg": "✅ 密码已重置"})


# ========== 主页面 ==========
@app.route("/index")
def index():
    if "username" not in session:
        return redirect(url_for("login"))

    username = session.get("username")
    role = session.get("role")

    # 从 WebDAV 获取文件列表
    images = []
    videos = []
    audio_files = []

    try:
        webdav_files = list_webdav_files()
        for f in webdav_files:
            if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")):
                images.append(f)
            elif f.lower().endswith((".mp4", ".mov", ".avi", ".mkv")):
                videos.append(f)
            elif f.lower().endswith((".mp3", ".aac", ".flac", ".wav")):
                audio_files.append(f)
    except:
        pass

    return render_template("index.html",
                         username=username,
                         role=role,
                         images=images,
                         videos=videos,
                         audio_files=audio_files,
                         is_admin=is_admin(username),
                         is_teacher=is_teacher(username),
                         is_super_admin=is_super_admin(username))


# ========== 功能页面路由 ==========
@app.route("/app/images")
def app_images():
    if "username" not in session:
        return redirect(url_for("login"))
    username = session.get("username")
    return render_template("images.html",
        username=username,
        role=session.get("role"),
        is_admin=is_admin(username),
        is_teacher=is_teacher(username),
        app_version='v1.1.0 Pro')

@app.route("/app/chat")
def app_chat():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("chat.html",
        username=session.get("username"),
        role=session.get("role"),
        app_version='v1.1.0 Pro')

@app.route("/app/rank")
def app_rank():
    if "username" not in session:
        return redirect(url_for("login"))
    role = session.get("role")
    if role not in ["super_admin", "teacher"]:
        return render_template("rank.html",
            username=session.get("username"),
            role=role,
            access_denied=True,
            app_version='v1.1.0 Pro')
    return render_template("rank.html",
        username=session.get("username"),
        role=role,
        access_denied=False,
        app_version='v1.1.0 Pro')

@app.route("/app/travel")
def app_travel():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("travel.html",
        username=session.get("username"),
        role=session.get("role"),
        access_denied=False,
        app_version='v1.1.0 Pro')

@app.route("/app/private")
def private_list():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("private_list.html",
        username=session.get("username"),
        role=session.get("role"),
        app_version='v1.1.0 Pro')

@app.route("/app/private/chat/<other>")
def private_chat(other):
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("private_chat.html",
        username=session.get("username"),
        role=session.get("role"),
        other=other,
        app_version='v1.1.0 Pro')

@app.route("/app/drop")
def drop():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("drop.html",
        username=session.get("username"),
        role=session.get("role"),
        app_version='v1.1.0 Pro')

@app.route("/app/profile")
def profile():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("profile.html",
        username=session.get("username"),
        role=session.get("role"),
        app_version='v1.1.0 Pro')

@app.route("/app/teacher_apps")
def teacher_apps():
    if "username" not in session:
        return redirect(url_for("login"))
    if session.get("role") != "super_admin":
        return redirect(url_for("index"))
    return render_template("teacher_applications.html",
        username=session.get("username"),
        role=session.get("role"),
        app_version='v1.1.0 Pro')

@app.route("/app/admin")
def admin_panel():
    if "username" not in session:
        return redirect(url_for("login"))
    if session.get("role") != "super_admin":
        return redirect(url_for("index"))
    return render_template("admin.html",
        username=session.get("username"),
        role=session.get("role"),
        app_version='v1.1.0 Pro')

@app.route("/app/feedback")
def feedback_page():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("feedback.html",
        username=session.get("username"),
        role=session.get("role"),
        app_version='v1.1.0 Pro')

@app.route("/app/albums")
def albums_page():
    if "username" not in session:
        return redirect(url_for("login"))
    return render_template("albums.html",
        username=session.get("username"),
        role=session.get("role"),
        app_version='v1.1.0 Pro')


# ========== 教师申请 ==========
@app.route("/apply_teacher")
def apply_teacher_page():
    return render_template("apply_teacher.html")

@app.route("/api/teacher/apply", methods=["POST"])
def apply_teacher():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('teacher_apply'):
        return jsonify({"success": False, "msg": "教师申请功能已被管理员禁用"})

    data = request.json
    name = data.get("name", "").strip()
    phone = data.get("phone", "").strip()
    email = data.get("email", "").strip()
    subject = data.get("subject", "").strip()
    reason = data.get("reason", "").strip()

    if not name or not phone or not email or not subject or not reason:
        return jsonify({"success": False, "msg": "请填写完整信息"})

    apps = load_json(TEACHER_APPS_FILE)
    if not isinstance(apps, list):
        apps = []
    apps.append({
        "id": f"app_{int(time.time())}",
        "name": name,
        "phone": phone,
        "email": email,
        "subject": subject,
        "reason": reason,
        "status": "待审核",
        "submitted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    })
    save_json(TEACHER_APPS_FILE, apps)

    add_system_message(f"📩 新的教师申请：{name}（{subject}），请审核")
    add_log({"u": session.get("username"), "e": "apply_teacher", "name": name})

    return jsonify({"success": True, "msg": "✅ 申请已提交，请等待管理员审核"})

@app.route("/api/admin/get_teacher_apps")
def get_teacher_apps():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})
    if session.get("role") != "super_admin":
        return jsonify({"success": False, "msg": "权限不足"})

    apps = load_json(TEACHER_APPS_FILE)
    if not isinstance(apps, list):
        apps = []
    return jsonify({"success": True, "apps": apps})

@app.route("/api/admin/approve_teacher", methods=["POST"])
def approve_teacher():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})
    if session.get("role") != "super_admin":
        return jsonify({"success": False, "msg": "权限不足"})

    data = request.json
    app_id = data.get("app_id")
    action = data.get("action")

    apps = load_json(TEACHER_APPS_FILE)
    if not isinstance(apps, list):
        apps = []

    app = None
    for a in apps:
        if a.get("id") == app_id:
            app = a
            break

    if not app:
        return jsonify({"success": False, "msg": "申请不存在"})

    if action == "approve":
        users = load_users()
        name = app.get("name")
        users[name] = {
            "password": "ysnb60",
            "role": "teacher",
            "phone": app.get("phone"),
            "birthday": None,
            "student_id": None,
            "safe": True,
            "last_login": None,
            "device_type": None,
            "avatar": None,
            "nickname": name,
            "nickname_changes": 0,
            "last_nickname_change": None,
            "achievements": [],
            "checkin_days": 0,
            "last_checkin": None
        }
        save_users(users)
        app["status"] = "已通过"
        add_system_message(f"✅ {name} 的教师申请已通过，默认密码：ysnb60")
        add_log({"u": session.get("username"), "e": "approve_teacher", "name": name})
    elif action == "reject":
        app["status"] = "已拒绝"
        add_system_message(f"❌ {app.get('name')} 的教师申请已被拒绝")
    else:
        return jsonify({"success": False, "msg": "无效操作"})

    save_json(TEACHER_APPS_FILE, apps)
    return jsonify({"success": True, "msg": "操作成功"})


# ========== 获取文件列表（WebDAV） ==========
@app.route('/get_files')
def get_files():
    images = []
    videos = []
    audio_files = []

    try:
        webdav_files = list_webdav_files()
        for f in webdav_files:
            if f.lower().endswith((".png", ".jpg", ".jpeg", ".gif", ".bmp", ".webp")):
                images.append(f)
            elif f.lower().endswith((".mp4", ".mov", ".avi", ".mkv")):
                videos.append(f)
            elif f.lower().endswith((".mp3", ".aac", ".flac", ".wav")):
                audio_files.append(f)
    except:
        pass

    return jsonify({
        "images": images,
        "videos": videos,
        "audio": audio_files
    })

# ========== 获取用户列表 ==========
@app.route("/get_users")
def get_users():
    users = load_users()
    user_list = [u for u in users if u not in ["invite_code"]]
    return jsonify({"users": user_list})

# ========== 存储状态 ==========
@app.route('/storage_status')
def storage_status():
    # 显示 18.9 GB
    return jsonify({"used_gb": 0.5, "pct": 2.6, "limit_gb": 18.9})


# ========== 上传（WebDAV） ==========
@app.route("/upload", methods=["POST"])
def upload():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('upload'):
        return jsonify({"success": False, "msg": "上传功能已被管理员禁用"})

    username = session.get("username")
    if not is_admin(username) and not is_teacher(username):
        return jsonify({"success": False, "msg": "权限不足"})

    files = request.files.getlist("files")
    if not files or len(files) == 0:
        file = request.files.get("file")
        if file:
            files = [file]
        else:
            return jsonify({"success": False, "msg": "请选择文件"})

    file_type = request.form.get("type", "image")
    saved = []

    for file in files:
        if not file or not file.filename:
            continue

        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        new_filename = f"{timestamp}_{file.filename}"

        try:
            upload_to_webdav(file.stream, new_filename)
            saved.append(new_filename)
            add_log({"u": username, "e": "upload", "f": new_filename})
        except Exception as e:
            print(f"WebDAV 上传失败: {e}")
            return jsonify({"success": False, "msg": f"上传失败：{e}"})

    return jsonify({"success": True, "msg": f"成功上传 {len(saved)} 个文件", "files": saved})


# ========== 删除（WebDAV） ==========
@app.route("/delete/<file_type>/<filename>")
def delete_file(file_type, filename):
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    if not is_admin(username) and not is_teacher(username):
        return jsonify({"success": False, "msg": "权限不足"})

    try:
        delete_from_webdav(filename)
        add_log({"u": username, "e": "delete", "f": filename})
        return jsonify({"success": True, "msg": "删除成功"})
    except Exception as e:
        return jsonify({"success": False, "msg": f"删除失败：{e}"})


# ========== 下载（WebDAV） ==========
@app.route("/download/<file_type>/<filename>")
def download_file(file_type, filename):
    try:
        file_data = download_from_webdav(filename)
        add_log({"u": session.get("username", "未知"), "e": "download", "f": filename})
        return send_file(
            BytesIO(file_data),
            as_attachment=True,
            download_name=filename
        )
    except Exception as e:
        return f"文件下载失败：{e}", 404


# ========== 打包下载（WebDAV） ==========
@app.route("/download_all/<file_type>")
def download_all(file_type):
    try:
        files = list_webdav_files()
        if not files:
            return "没有文件可打包", 404

        zip_buffer = BytesIO()
        with zipfile.ZipFile(zip_buffer, "w") as zipf:
            for f in files:
                try:
                    file_data = download_from_webdav(f)
                    zipf.writestr(f, file_data)
                except:
                    continue

        zip_buffer.seek(0)
        add_log({"u": session.get("username", "未知"), "e": "download_all", "f": file_type})
        return send_file(
            zip_buffer,
            as_attachment=True,
            download_name=f"{file_type}s.zip",
            mimetype="application/zip"
        )
    except Exception as e:
        return f"打包失败：{e}", 404


# ========== 聊天 API ==========
@app.route("/api/chat/get")
def get_messages():
    if not is_feature_enabled('chat'):
        return jsonify({"success": False, "msg": "聊天功能已被管理员禁用"})
    messages = load_messages()
    announcement = load_announcement()
    if announcement and announcement.get("is_active"):
        messages.insert(0, {
            "sender": "📢 公告",
            "username": "system",
            "role": "system",
            "content": announcement.get("content", ""),
            "time": announcement.get("updated_at", ""),
            "timestamp": 0,
            "is_recalled": False,
            "is_announcement": True
        })
    return jsonify(messages)

@app.route("/api/chat/send", methods=["POST"])
def send_message():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('chat'):
        return jsonify({"success": False, "msg": "聊天功能已被管理员禁用"})

    username = session.get("username")
    role = session.get("role")
    content = request.json.get("content", "").strip()
    reply_to = request.json.get("reply_to", None)
    at_users = request.json.get("at_users", [])

    if not content:
        return jsonify({"success": False, "msg": "消息不能为空"})

    if role == "admin":
        return jsonify({"success": False, "msg": "管理员无法发言"})

    banned = load_banned()
    if username in banned:
        return jsonify({"success": False, "msg": "你已被永久禁言"})

    if username in TEMP_BAN and time.time() < TEMP_BAN[username]:
        remaining = int(TEMP_BAN[username] - time.time())
        return jsonify({"success": False, "msg": f"⛔ 你已被禁言 {remaining} 秒"})
    elif username in TEMP_BAN:
        del TEMP_BAN[username]

    is_sensitive, reason = check_sensitive(content)
    if is_sensitive:
        TEMP_BAN[username] = time.time() + 60
        add_log({"u": username, "e": "auto_ban", "reason": reason})
        display_name = get_display_name(username, role)
        add_system_message(f"⚠️ {display_name} 因为发言含违禁词汇被禁言 1 分钟")
        return jsonify({"success": False, "msg": f"⚠️ 检测到违规内容，你已被禁言 1 分钟（原因：{reason}）"})

    sender = get_display_name(username, role)
    messages = load_messages()

    msg_data = {
        "sender": sender,
        "username": username,
        "role": role,
        "content": content,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "timestamp": int(time.time()),
        "is_recalled": False,
        "is_announcement": False,
        "reply_to": reply_to,
        "at_users": at_users
    }

    messages.append(msg_data)
    if len(messages) > 200:
        messages = messages[-200:]
    save_messages(messages)

    if at_users:
        at_names = []
        users = load_users()
        for u in at_users:
            if u in users:
                at_names.append(get_display_name(u, users[u].get("role")))
        if at_names:
            add_system_message(f"📢 {sender} 提到了 {', '.join(at_names)}")

    return jsonify({"success": True, "msg": "发送成功"})

@app.route("/api/chat/recall", methods=["POST"])
def recall_message():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    role = session.get("role")
    index = request.json.get("index")

    messages = load_messages()
    if not (0 <= index < len(messages)):
        return jsonify({"success": False, "msg": "消息不存在"})

    msg = messages[index]
    sender_name = msg.get("sender", "用户")
    msg_username = msg.get("username")

    if role == "super_admin":
        pass
    elif msg_username != username:
        return jsonify({"success": False, "msg": "只能撤回自己的消息"})
    else:
        if time.time() - msg.get("timestamp", 0) > 120:
            return jsonify({"success": False, "msg": "消息发送已超过 2 分钟，无法撤回"})

    if role == "super_admin" and msg_username != username:
        messages[index]["content"] = "（管理员撤回了一条消息）"
    else:
        messages[index]["content"] = f"（{sender_name} 撤回了一条消息）"
    messages[index]["is_recalled"] = True
    save_messages(messages)

    add_log({"u": username, "e": "recall", "target": msg_username})
    return jsonify({"success": True, "msg": "已撤回"})

@app.route("/api/chat/delete", methods=["POST"])
def delete_message():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    role = session.get("role")
    if role not in ["super_admin", "admin"]:
        return jsonify({"success": False, "msg": "权限不足"})

    index = request.json.get("index")
    messages = load_messages()
    if 0 <= index < len(messages):
        del messages[index]
        save_messages(messages)
        return jsonify({"success": True, "msg": "删除成功"})

    return jsonify({"success": False, "msg": "消息不存在"})

@app.route("/api/chat/ban", methods=["POST"])
def ban_user():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    role = session.get("role")
    if role not in ["super_admin", "admin", "teacher"]:
        return jsonify({"success": False, "msg": "权限不足"})

    target = request.json.get("username")
    if target == "聂子恒":
        return jsonify({"success": False, "msg": "无法禁言超级管理员"})

    users = load_users()
    target_role = users.get(target, {}).get("role")

    if role == "super_admin":
        pass
    elif role in ["admin", "teacher"]:
        if target_role != "student":
            return jsonify({"success": False, "msg": "只能禁言学生"})
    else:
        return jsonify({"success": False, "msg": "权限不足"})

    banned = load_banned()
    if target not in banned:
        banned.append(target)
        save_banned(banned)
        display_name = get_display_name(target, target_role)
        add_system_message(f"🔒 {display_name} 已被管理员禁言")
        return jsonify({"success": True, "msg": f"已禁言 {target}"})
    else:
        return jsonify({"success": False, "msg": f"{target} 已被禁言"})

@app.route("/api/chat/unban", methods=["POST"])
def unban_user():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    role = session.get("role")
    if role not in ["super_admin", "admin", "teacher"]:
        return jsonify({"success": False, "msg": "权限不足"})

    target = request.json.get("username")
    banned = load_banned()
    if target in banned:
        banned.remove(target)
        save_banned(banned)
        users = load_users()
        target_role = users.get(target, {}).get("role")
        display_name = get_display_name(target, target_role)
        add_system_message(f"🔓 {display_name} 已被解除禁言")
        return jsonify({"success": True, "msg": f"已解除 {target} 的禁言"})

    return jsonify({"success": False, "msg": f"{target} 未被禁言"})

@app.route("/api/chat/announce", methods=["POST"])
def post_announcement():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    role = session.get("role")
    if role not in ["super_admin", "admin"]:
        return jsonify({"success": False, "msg": "权限不足"})

    content = request.json.get("content", "").strip()
    if not content:
        return jsonify({"success": False, "msg": "公告内容不能为空"})

    messages = load_messages()
    messages.append({
        "sender": "📢 公告",
        "username": "system",
        "role": "system",
        "content": content,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "timestamp": int(time.time()),
        "is_recalled": False,
        "is_announcement": True,
        "reply_to": None,
        "at_users": []
    })
    if len(messages) > 200:
        messages = messages[-200:]
    save_messages(messages)

    add_log({"u": session.get("username"), "e": "announce", "content": content})
    return jsonify({"success": True, "msg": "公告已发布"})

@app.route("/api/chat/upload_file", methods=["POST"])
def upload_chat_file():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    role = session.get("role")

    if role == "admin":
        return jsonify({"success": False, "msg": "管理员无法上传文件"})

    banned = load_banned()
    if username in banned:
        return jsonify({"success": False, "msg": "你已被禁言"})

    if username in TEMP_BAN and time.time() < TEMP_BAN[username]:
        return jsonify({"success": False, "msg": "你已被禁言"})

    file = request.files.get("file")
    if not file or not file.filename:
        return jsonify({"success": False, "msg": "请选择文件"})

    file_content = file.read()
    file_size = len(file_content)

    if file_size > MAX_CHAT_FILE_SIZE:
        return jsonify({"success": False, "msg": f"文件大小不能超过 1MB（当前 {file_size/1024:.1f} KB）"})

    file.seek(0)

    timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
    new_filename = f"{timestamp}_{file.filename}"
    save_path = os.path.join(UPLOAD_FOLDER, "chat_files", new_filename)
    file.save(save_path)

    sender = get_display_name(username, role)
    messages = load_messages()
    messages.append({
        "sender": sender,
        "username": username,
        "role": role,
        "content": f"📎 文件：{file.filename}（点击下载）",
        "file_url": f"/static/uploads/chat_files/{new_filename}",
        "file_name": file.filename,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "timestamp": int(time.time()),
        "is_recalled": False,
        "is_announcement": False,
        "reply_to": None,
        "at_users": []
    })
    if len(messages) > 200:
        messages = messages[-200:]
    save_messages(messages)

    return jsonify({"success": True, "msg": "文件上传成功"})

@app.route("/api/chat/online")
def get_online_count():
    return jsonify({"count": len(ONLINE_USERS)})

@app.route("/api/chat/set_admin", methods=["POST"])
def set_chat_admin():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if session.get("role") != "super_admin":
        return jsonify({"success": False, "msg": "权限不足，仅超级管理员可操作"})

    target = request.json.get("username")
    action = request.json.get("action")

    global ADMINS
    if action == "add":
        if target not in ADMINS:
            ADMINS.append(target)
            users = load_users()
            target_role = users.get(target, {}).get("role")
            display_name = get_display_name(target, target_role)
            add_system_message(f"👑 {display_name} 已被设为群管理员")
            return jsonify({"success": True, "msg": f"已设置 {target} 为群管理员"})
        return jsonify({"success": False, "msg": f"{target} 已是群管理员"})
    elif action == "remove":
        if target in ADMINS:
            ADMINS.remove(target)
            users = load_users()
            target_role = users.get(target, {}).get("role")
            display_name = get_display_name(target, target_role)
            add_system_message(f"👑 {display_name} 已被取消群管理员")
            return jsonify({"success": True, "msg": f"已取消 {target} 的群管理员"})
        return jsonify({"success": False, "msg": f"{target} 不是群管理员"})

    return jsonify({"success": False, "msg": "无效操作"})


# ========== 排位赛 API（完整修复） ==========
@app.route("/api/rank/checkin", methods=["POST"])
def rank_checkin():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('rank'):
        return jsonify({"success": False, "msg": "排位赛功能已被管理员禁用"})

    username = session.get("username")
    role = session.get("role")
    if role not in ["super_admin", "teacher", "student"]:
        return jsonify({"success": False, "msg": "权限不足"})

    data = get_rank_data()
    if username not in data["users"]:
        data["users"][username] = {
            "rank": "木头",
            "mora_total": 0,
            "mora_3d": 0,
            "last_3d_reset": datetime.now().strftime("%Y-%m-%d"),
            "checkin_days": 0,
            "last_checkin": None
        }

    today = datetime.now().strftime("%Y-%m-%d")
    if data["users"][username].get("last_checkin") == today:
        return jsonify({"success": False, "msg": "今天已经打过卡了"})

    # +10 摩拉
    data["users"][username]["mora_total"] = data["users"][username].get("mora_total", 0) + 10
    data["users"][username]["mora_3d"] = data["users"][username].get("mora_3d", 0) + 10
    data["users"][username]["checkin_days"] = data["users"][username].get("checkin_days", 0) + 1
    data["users"][username]["last_checkin"] = today

    # 更新段位（按摩拉总额）
    total = data["users"][username]["mora_total"]
    rank_info = get_rank_by_score(total)
    data["users"][username]["rank"] = rank_info["name"]

    save_rank_data(data)
    add_log({"u": username, "e": "rank_checkin"})

    return jsonify({
        "success": True,
        "msg": "✅ 打卡成功！+10 摩拉",
        "mora": data["users"][username]["mora_total"],
        "rank": data["users"][username]["rank"],
        "rank_icon": rank_info["icon"]
    })

@app.route("/api/rank/get")
def get_rank():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('rank'):
        return jsonify({"success": False, "msg": "排位赛功能已被管理员禁用"})

    data = get_rank_data()
    username = session.get("username")

    rank_list = []
    for u, info in data["users"].items():
        if info.get("mora_total", 0) > 0:
            rank_list.append({
                "username": u,
                "mora": info.get("mora_total", 0),
                "rank": info.get("rank", "木头"),
                "mora_3d": info.get("mora_3d", 0)
            })

    rank_list.sort(key=lambda x: x["mora"], reverse=True)

    user_info = data["users"].get(username, {"mora_total": 0, "rank": "木头", "mora_3d": 0})
    rank_info = get_rank_by_score(user_info.get("mora_total", 0))

    return jsonify({
        "success": True,
        "user": {
            "username": username,
            "mora": user_info.get("mora_total", 0),
            "rank": user_info.get("rank", "木头"),
            "rank_icon": rank_info["icon"],
            "mora_3d": user_info.get("mora_3d", 0)
        },
        "rank_list": rank_list[:20],
        "next_settle": data.get("next_settle", "2026-07-18 00:00:00")
    })

@app.route("/api/rank/settle", methods=["POST"])
def rank_settle():
    """排位赛结算（每3天）"""
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if session.get("role") != "super_admin":
        return jsonify({"success": False, "msg": "权限不足"})

    data = get_rank_data()
    users = data["users"]

    # 按 3 天摩拉排序
    rank_list = []
    for u, info in users.items():
        rank_list.append({
            "username": u,
            "mora_3d": info.get("mora_3d", 0),
            "rank": info.get("rank", "木头")
        })

    rank_list.sort(key=lambda x: x["mora_3d"], reverse=True)

    results = []
    for idx, item in enumerate(rank_list, 1):
        u = item["username"]
        old_rank = users[u].get("rank", "木头")
        new_rank = old_rank

        # 前5 → 晋级
        if idx <= 5 and old_rank != "爱上雷神":
            rank_order = ["木头", "石头", "煤炭", "铁块", "黄金", "钻石", "下界合金", "爱上雷神"]
            if old_rank in rank_order and rank_order.index(old_rank) < len(rank_order) - 1:
                new_rank = rank_order[rank_order.index(old_rank) + 1]
        # 后5 → 降级
        elif idx > len(rank_list) - 5 and old_rank != "木头":
            rank_order = ["木头", "石头", "煤炭", "铁块", "黄金", "钻石", "下界合金", "爱上雷神"]
            if old_rank in rank_order and rank_order.index(old_rank) > 0:
                new_rank = rank_order[rank_order.index(old_rank) - 1]

        users[u]["rank"] = new_rank
        # 重置 3 天摩拉
        users[u]["mora_3d"] = 0
        results.append({
            "username": u,
            "old_rank": old_rank,
            "new_rank": new_rank,
            "mora": item["mora_3d"],
            "changed": old_rank != new_rank
        })

    # 更新下次结算时间
    next_settle = datetime.now() + timedelta(days=3)
    data["next_settle"] = next_settle.strftime("%Y-%m-%d %H:%M:%S")
    data["settle_history"].append({
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "results": results
    })
    save_rank_data(data)

    # 发布结算公告
    msg = "📊 排位结算完成！\n"
    for r in results[:10]:
        arrow = "🏆" if r["changed"] and r["new_rank"] != "木头" else "➖" if not r["changed"] else "⬇️"
        msg += f"{arrow} {r['username']} {r['old_rank']} → {r['new_rank']}（+{r['mora']} 摩拉）\n"

    add_system_message(msg)
    add_log({"u": session.get("username"), "e": "rank_settle"})

    return jsonify({"success": True, "msg": "结算完成", "results": results})


# ========== 相册 API ==========
@app.route("/api/albums/list")
def list_albums():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('album'):
        return jsonify({"success": False, "msg": "相册功能已被管理员禁用"})

    albums = load_albums()
    return jsonify({"success": True, "albums": albums})

@app.route("/api/albums/create", methods=["POST"])
def create_album():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('album'):
        return jsonify({"success": False, "msg": "相册功能已被管理员禁用"})

    username = session.get("username")
    if not is_admin(username) and not is_teacher(username):
        return jsonify({"success": False, "msg": "权限不足"})

    data = request.json
    name = data.get("name", "").strip()
    extract_code = data.get("extract_code", "ysnb")

    if not name:
        return jsonify({"success": False, "msg": "请输入相册名称"})

    albums = load_albums()
    if name in albums:
        return jsonify({"success": False, "msg": "相册已存在"})

    albums[name] = {
        "cover": None,
        "images": [],
        "extract_code": extract_code,
        "created_by": username,
        "created_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    save_albums(albums)
    add_log({"u": username, "e": "create_album", "name": name})

    return jsonify({"success": True, "msg": f"✅ 相册 '{name}' 已创建"})

@app.route("/api/albums/delete", methods=["POST"])
def delete_album():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('album'):
        return jsonify({"success": False, "msg": "相册功能已被管理员禁用"})

    username = session.get("username")
    if not is_admin(username) and not is_teacher(username):
        return jsonify({"success": False, "msg": "权限不足"})

    name = request.json.get("name", "").strip()
    albums = load_albums()

    if name not in albums:
        return jsonify({"success": False, "msg": "相册不存在"})

    # 删除相册中的图片（从 WebDAV）
    for img in albums[name].get("images", []):
        try:
            delete_from_webdav(img)
        except:
            pass

    del albums[name]
    save_albums(albums)
    add_log({"u": username, "e": "delete_album", "name": name})

    return jsonify({"success": True, "msg": f"✅ 相册 '{name}' 已删除"})

@app.route("/api/albums/add_image", methods=["POST"])
def add_image_to_album():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('album'):
        return jsonify({"success": False, "msg": "相册功能已被管理员禁用"})

    username = session.get("username")
    if not is_admin(username) and not is_teacher(username):
        return jsonify({"success": False, "msg": "权限不足"})

    data = request.json
    album_name = data.get("album", "").strip()
    image = data.get("image", "").strip()

    if not album_name or not image:
        return jsonify({"success": False, "msg": "请填写完整信息"})

    albums = load_albums()
    if album_name not in albums:
        return jsonify({"success": False, "msg": "相册不存在"})

    if image not in albums[album_name].get("images", []):
        albums[album_name]["images"].append(image)
        # 如果还没封面，设为第一张
        if not albums[album_name].get("cover"):
            albums[album_name]["cover"] = image
        save_albums(albums)
        add_log({"u": username, "e": "add_to_album", "album": album_name, "image": image})

    return jsonify({"success": True, "msg": "✅ 已添加到相册"})

@app.route("/api/albums/remove_image", methods=["POST"])
def remove_image_from_album():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('album'):
        return jsonify({"success": False, "msg": "相册功能已被管理员禁用"})

    username = session.get("username")
    if not is_admin(username) and not is_teacher(username):
        return jsonify({"success": False, "msg": "权限不足"})

    data = request.json
    album_name = data.get("album", "").strip()
    image = data.get("image", "").strip()

    albums = load_albums()
    if album_name not in albums:
        return jsonify({"success": False, "msg": "相册不存在"})

    if image in albums[album_name].get("images", []):
        albums[album_name]["images"].remove(image)
        if albums[album_name].get("cover") == image:
            albums[album_name]["cover"] = albums[album_name]["images"][0] if albums[album_name]["images"] else None
        save_albums(albums)
        add_log({"u": username, "e": "remove_from_album", "album": album_name, "image": image})

    return jsonify({"success": True, "msg": "✅ 已从相册移除"})

@app.route("/api/albums/set_cover", methods=["POST"])
def set_album_cover():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    if not is_feature_enabled('album'):
        return jsonify({"success": False, "msg": "相册功能已被管理员禁用"})

    username = session.get("username")
    if not is_admin(username) and not is_teacher(username):
        return jsonify({"success": False, "msg": "权限不足"})

    data = request.json
    album_name = data.get("album", "").strip()
    image = data.get("image", "").strip()

    albums = load_albums()
    if album_name not in albums:
        return jsonify({"success": False, "msg": "相册不存在"})

    if image not in albums[album_name].get("images", []):
        return jsonify({"success": False, "msg": "图片不在相册中"})

    albums[album_name]["cover"] = image
    save_albums(albums)
    add_log({"u": username, "e": "set_album_cover", "album": album_name, "image": image})

    return jsonify({"success": True, "msg": "✅ 封面已更新"})


# ========== 管理员禁用功能 ==========
@app.route("/api/admin/get_features")
def get_features():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})
    if session.get("role") != "super_admin":
        return jsonify({"success": False, "msg": "权限不足"})

    settings = load_settings()
    return jsonify({
        "success": True,
        "disabled_features": settings.get("disabled_features", {}),
        "updated_at": settings.get("updated_at")
    })

@app.route("/api/admin/set_features", methods=["POST"])
def set_features():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})
    if session.get("role") != "super_admin":
        return jsonify({"success": False, "msg": "权限不足"})

    data = request.json
    disabled = data.get("disabled_features", {})

    settings = {
        "disabled_features": disabled,
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "updated_by": session.get("username")
    }
    save_settings(settings)
    add_log({"u": session.get("username"), "e": "set_features", "disabled": disabled})

    return jsonify({"success": True, "msg": "✅ 功能开关已更新"})


# ========== Travel API ==========
@app.route("/api/travel/get")
def get_travel_data():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    travel_data = load_travel_data()

    if "users" not in travel_data:
        travel_data["users"] = {}
    if username not in travel_data["users"]:
        travel_data["users"][username] = {"xp": 0, "level": 0, "completed": [], "submitted": []}

    user = travel_data["users"][username]
    level = calculate_level(user.get("xp", 0))
    user["level"] = level

    save_travel_data(travel_data)

    return jsonify({
        "success": True,
        "xp": user.get("xp", 0),
        "level": level,
        "completed": user.get("completed", []),
        "submitted": user.get("submitted", []),
        "homework": travel_data.get("homework", [])
    })

@app.route("/api/travel/create_homework", methods=["POST"])
def create_homework():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    role = session.get("role")
    if role not in ["super_admin", "teacher"]:
        return jsonify({"success": False, "msg": "权限不足，仅老师或超管可发布作业"})

    if not is_feature_enabled('task'):
        return jsonify({"success": False, "msg": "任务功能已被管理员禁用"})

    data = request.json
    title = data.get("title", "").strip()
    content = data.get("content", "").strip()
    deadline = data.get("deadline", "").strip()

    if not title or not content or not deadline:
        return jsonify({"success": False, "msg": "请填写完整信息"})

    travel_data = load_travel_data()
    if "homework" not in travel_data:
        travel_data["homework"] = []

    hw = {
        "id": f"hw_{int(time.time())}",
        "title": title,
        "content": content,
        "deadline": deadline,
        "published_by": session.get("username"),
        "published_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "submissions": []
    }
    travel_data["homework"].append(hw)
    save_travel_data(travel_data)
    add_log({"u": session.get("username"), "e": "create_homework", "title": title})

    return jsonify({"success": True, "msg": "作业已发布"})

@app.route("/api/travel/submit_homework", methods=["POST"])
def submit_homework():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    role = session.get("role")
    if role not in ["student"]:
        return jsonify({"success": False, "msg": "仅学生可提交作业"})

    if not is_feature_enabled('task'):
        return jsonify({"success": False, "msg": "任务功能已被管理员禁用"})

    homework_id = request.json.get("homework_id")
    content = request.json.get("content", "").strip()

    if not homework_id or not content:
        return jsonify({"success": False, "msg": "请填写完整信息"})

    travel_data = load_travel_data()
    hw = None
    for h in travel_data.get("homework", []):
        if h.get("id") == homework_id:
            hw = h
            break

    if not hw:
        return jsonify({"success": False, "msg": "作业不存在"})

    for sub in hw.get("submissions", []):
        if sub.get("student") == username:
            return jsonify({"success": False, "msg": "已提交过该作业"})

    if "submissions" not in hw:
        hw["submissions"] = []

    hw["submissions"].append({
        "student": username,
        "content": content,
        "submitted_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "待批改",
        "score": 0,
        "comment": "",
        "is_excellent": False
    })

    travel_data["users"][username]["xp"] = travel_data["users"][username].get("xp", 0) + 50
    travel_data["users"][username]["level"] = calculate_level(travel_data["users"][username]["xp"])
    if "submitted" not in travel_data["users"][username]:
        travel_data["users"][username]["submitted"] = []
    if homework_id not in travel_data["users"][username]["submitted"]:
        travel_data["users"][username]["submitted"].append(homework_id)

    save_travel_data(travel_data)
    add_log({"u": username, "e": "submit_homework", "hw": homework_id})

    return jsonify({"success": True, "msg": "✅ 作业已提交，+50 XP"})

@app.route("/api/travel/grade_homework", methods=["POST"])
def grade_homework():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    role = session.get("role")
    if role not in ["super_admin", "teacher"]:
        return jsonify({"success": False, "msg": "权限不足"})

    data = request.json
    homework_id = data.get("homework_id")
    student = data.get("student")
    score = int(data.get("score", 0))
    comment = data.get("comment", "").strip()
    is_excellent = data.get("is_excellent", False)

    travel_data = load_travel_data()
    hw = None
    for h in travel_data.get("homework", []):
        if h.get("id") == homework_id:
            hw = h
            break

    if not hw:
        return jsonify({"success": False, "msg": "作业不存在"})

    sub = None
    for s in hw.get("submissions", []):
        if s.get("student") == student:
            sub = s
            break

    if not sub:
        return jsonify({"success": False, "msg": "提交记录不存在"})

    sub["status"] = "已批改"
    sub["score"] = score
    sub["comment"] = comment
    sub["is_excellent"] = is_excellent

    xp_gain = score
    if is_excellent:
        xp_gain += 950
    travel_data["users"][student]["xp"] = travel_data["users"][student].get("xp", 0) + xp_gain
    travel_data["users"][student]["level"] = calculate_level(travel_data["users"][student]["xp"])
    if "completed" not in travel_data["users"][student]:
        travel_data["users"][student]["completed"] = []
    if homework_id not in travel_data["users"][student]["completed"]:
        travel_data["users"][student]["completed"].append(homework_id)

    save_travel_data(travel_data)
    add_log({"u": session.get("username"), "e": "grade_homework", "student": student, "score": score})

    return jsonify({"success": True, "msg": f"✅ 已批改 {student} 的作业，+{xp_gain} XP"})


# ========== 私信 API ==========
@app.route("/api/private/get_conversations")
def get_conversations():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    messages = load_private_messages()

    conversations = {}
    for msg in messages:
        other = msg["to"] if msg["from"] == username else msg["from"]
        if other not in conversations:
            conversations[other] = {
                "last_msg": msg["content"],
                "last_time": msg["time"],
                "unread": 0
            }
        if not msg.get("is_read", False) and msg["to"] == username:
            conversations[other]["unread"] += 1

    return jsonify({"success": True, "conversations": conversations})

@app.route("/api/private/get/<other>")
def get_private_messages(other):
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    messages = load_private_messages()

    result = []
    for msg in messages:
        if (msg["from"] == username and msg["to"] == other) or (msg["from"] == other and msg["to"] == username):
            result.append(msg)
            if msg["to"] == username and not msg.get("is_read", False):
                msg["is_read"] = True
                save_private_messages(messages)

    return jsonify({"success": True, "messages": result})

@app.route("/api/private/send", methods=["POST"])
def send_private_message():
    try:
        if "username" not in session:
            return jsonify({"success": False, "msg": "请先登录"})

        username = session.get("username")
        to = request.json.get("to")
        content = request.json.get("content", "").strip()

        if not to or not content:
            return jsonify({"success": False, "msg": "请填写完整信息"})

        messages = load_private_messages()
        messages.append({
            "id": f"pm_{int(time.time())}",
            "from": username,
            "to": to,
            "content": content,
            "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "is_read": False
        })
        save_private_messages(messages)

        return jsonify({"success": True, "msg": "发送成功"})
    except Exception as e:
        print(f"私信发送错误: {e}")
        return jsonify({"success": False, "msg": "服务器内部错误"})


# ========== 反馈 API ==========
@app.route("/api/feedback/submit", methods=["POST"])
def submit_feedback():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    content = request.form.get("content", "").strip()
    file = request.files.get("file")

    if not content:
        return jsonify({"success": False, "msg": "请填写反馈内容"})

    screenshot = None
    if file:
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"feedback_{username}_{timestamp}.png"
        save_path = os.path.join(UPLOAD_FOLDER, "feedback", filename)
        file.save(save_path)
        screenshot = f"/static/uploads/feedback/{filename}"

    feedback = load_json(FEEDBACK_FILE)
    if not isinstance(feedback, list):
        feedback = []
    feedback.append({
        "id": f"fb_{int(time.time())}",
        "from": username,
        "content": content,
        "screenshot": screenshot,
        "time": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        "status": "未处理"
    })
    save_json(FEEDBACK_FILE, feedback)
    add_log({"u": username, "e": "submit_feedback"})

    add_system_message(f"📩 {username} 提交了一条新反馈")

    return jsonify({"success": True, "msg": "反馈已提交"})


# ========== 修改密码 API ==========
@app.route("/api/user/change_password", methods=["POST"])
def change_password():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    current = request.json.get("current_password")
    new = request.json.get("new_password")
    confirm = request.json.get("confirm_password")

    if not current or not new or not confirm:
        return jsonify({"success": False, "msg": "请填写完整"})

    if new != confirm:
        return jsonify({"success": False, "msg": "两次密码不一致"})

    if len(new) < 6:
        return jsonify({"success": False, "msg": "新密码至少 6 位"})

    users = load_users()
    if username not in users:
        return jsonify({"success": False, "msg": "用户不存在"})

    if users[username].get("password") != current:
        return jsonify({"success": False, "msg": "当前密码错误"})

    if new == current:
        return jsonify({"success": False, "msg": "新密码不能与当前密码相同"})

    users[username]["password"] = new
    save_users(users)
    add_log({"u": username, "e": "change_password"})

    return jsonify({"success": True, "msg": "✅ 密码已修改，请重新登录"})


# ========== 用户资料 API ==========
@app.route("/api/user/update_profile", methods=["POST"])
def update_profile():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    nickname = request.form.get("nickname", "").strip()
    file = request.files.get("avatar")

    users = load_users()
    if username not in users:
        return jsonify({"success": False, "msg": "用户不存在"})

    if nickname:
        last_change = users[username].get("last_nickname_change")
        changes = users[username].get("nickname_changes", 0)

        if last_change:
            last_date = datetime.strptime(last_change, "%Y-%m-%d")
            if (datetime.now() - last_date).days >= 30:
                changes = 0

        if changes >= 2:
            return jsonify({"success": False, "msg": "30天内只能修改2次昵称"})

        users[username]["nickname"] = nickname
        users[username]["nickname_changes"] = changes + 1
        users[username]["last_nickname_change"] = datetime.now().strftime("%Y-%m-%d")

    if file:
        timestamp = datetime.now().strftime("%Y%m%d%H%M%S")
        filename = f"avatar_{username}_{timestamp}.jpg"
        save_path = os.path.join(UPLOAD_FOLDER, "avatars", filename)
        file.save(save_path)
        users[username]["avatar"] = f"/static/uploads/avatars/{filename}"

    save_users(users)
    return jsonify({"success": True, "msg": "✅ 资料已更新"})


# ========== 成就系统 API ==========
def check_achievement(username, achievement_name):
    users = load_users()
    if username not in users:
        return
    if achievement_name in users[username].get("achievements", []):
        return

    achievements = load_achievements()
    if achievement_name not in achievements:
        return

    users[username]["achievements"].append(achievement_name)
    users[username]["checkin_days"] = users[username].get("checkin_days", 0) + 1
    save_users(users)
    add_log({"u": username, "e": "achievement", "name": achievement_name})
    add_system_message(f"🏆 {get_display_name(username, users[username].get('role'))} 解锁成就：{achievement_name}！")

@app.route("/api/achievements/get")
def get_achievements():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    username = session.get("username")
    users = load_users()
    achievements = load_achievements()
    user_achievements = users.get(username, {}).get("achievements", [])

    result = []
    for name, info in achievements.items():
        result.append({
            "name": name,
            "description": info.get("description", ""),
            "icon": info.get("icon", "🏆"),
            "unlocked": name in user_achievements
        })

    return jsonify({"success": True, "achievements": result})


# ========== 超管管理 API ==========
@app.route("/api/admin/add_score", methods=["POST"])
def admin_add_score():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    role = session.get("role")
    if role != "super_admin":
        return jsonify({"success": False, "msg": "权限不足"})

    data = request.json
    target = data.get("username")
    score_type = data.get("type")
    amount = int(data.get("amount", 0))

    if not target or amount == 0:
        return jsonify({"success": False, "msg": "请填写完整信息"})

    if score_type == "rank":
        rank_data = get_rank_data()
        if target not in rank_data["users"]:
            rank_data["users"][target] = {"mora_total": 0, "mora_3d": 0, "rank": "木头", "checkin_days": 0, "last_checkin": None}
        rank_data["users"][target]["mora_total"] = rank_data["users"][target].get("mora_total", 0) + amount
        rank_data["users"][target]["mora_3d"] = rank_data["users"][target].get("mora_3d", 0) + amount
        rank_info = get_rank_by_score(rank_data["users"][target]["mora_total"])
        rank_data["users"][target]["rank"] = rank_info["name"]
        save_rank_data(rank_data)
        add_log({"u": session.get("username"), "e": "admin_add_mora", "target": target, "amount": amount})
        return jsonify({"success": True, "msg": f"已为 {target} {'+' if amount >= 0 else ''}{amount} 摩拉"})

    elif score_type == "travel":
        travel_data = load_travel_data()
        if "users" not in travel_data:
            travel_data["users"] = {}
        if target not in travel_data["users"]:
            travel_data["users"][target] = {"xp": 0, "level": 0}
        old_xp = travel_data["users"][target].get("xp", 0)
        new_xp = old_xp + amount
        travel_data["users"][target]["xp"] = new_xp
        travel_data["users"][target]["level"] = calculate_level(new_xp)
        save_travel_data(travel_data)
        add_log({"u": session.get("username"), "e": "admin_add_travel_xp", "target": target, "amount": amount})
        return jsonify({"success": True, "msg": f"已为 {target} {'+' if amount >= 0 else ''}{amount} 阅历"})

    return jsonify({"success": False, "msg": "参数错误"})


# ========== 初始化系统 ==========
@app.route("/api/admin/reset", methods=["POST"])
def reset_system():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})

    role = session.get("role")
    if role != "super_admin":
        return jsonify({"success": False, "msg": "权限不足，仅超级管理员可操作"})

    password = request.json.get("password")
    users = load_users()
    if users.get("聂子恒", {}).get("password") != password:
        return jsonify({"success": False, "msg": "密码错误"})

    new_users = {
        "聂子恒": {
            "password": ".NZH.minecraft.",
            "role": "super_admin",
            "phone": "13320815030",
            "birthday": "2000-01-01",
            "student_id": None,
            "safe": True,
            "last_login": None,
            "device_type": None,
            "avatar": None,
            "nickname": "聂子恒",
            "nickname_changes": 0,
            "last_nickname_change": None,
            "achievements": [],
            "checkin_days": 0,
            "last_checkin": None
        },
        "admin": {
            "password": "admin4061",
            "role": "admin",
            "phone": None,
            "birthday": None,
            "student_id": None,
            "safe": True,
            "last_login": None,
            "device_type": None,
            "avatar": None,
            "nickname": "admin",
            "nickname_changes": 0,
            "last_nickname_change": None,
            "achievements": [],
            "checkin_days": 0,
            "last_checkin": None
        },
        "invite_code": "A7K9X2"
    }
    save_users(new_users)
    save_banned([])
    save_json(MESSAGES_FILE, [])
    save_json(LOGS_FILE, [])
    save_json(ATTACK_FILE, {"curfew_enabled": False, "curfew_until": None, "monitor_until": None})
    save_json(RANK_FILE, {"users": {}, "next_settle": "2026-07-18 00:00:00", "settle_history": []})
    save_json(TRAVEL_FILE, {"users": {}, "homework": []})
    save_json(PRIVATE_MESSAGES_FILE, [])
    save_json(FEEDBACK_FILE, [])
    save_json(ANNOUNCEMENT_FILE, {"content": "", "updated_at": "", "updated_by": "", "is_active": False})
    save_json(ALBUMS_FILE, {})
    save_json(SETTINGS_FILE, {"disabled_features": {}, "updated_at": None})

    import shutil
    for sub in ["images", "videos", "audio", "originals", "thumbnails", "chat_files", "recordings", "avatars", "feedback"]:
        folder = os.path.join(UPLOAD_FOLDER, sub)
        if os.path.exists(folder):
            shutil.rmtree(folder)
        os.makedirs(folder, exist_ok=True)

    add_log({"u": "聂子恒", "e": "system_reset"})
    return jsonify({"success": True, "msg": "✅ 系统已初始化！请重新登录"})


# ========== 退出 ==========
@app.route("/logout")
def logout():
    username = session.get("username")
    if username in ONLINE_USERS:
        del ONLINE_USERS[username]
    session.clear()
    if username:
        add_log({"u": username, "e": "logout"})
    return redirect(url_for("login"))


# ========== 应用内公告 API ==========
@app.route("/api/announcement/get")
def get_announcement():
    data = load_json(ANNOUNCEMENT_FILE)
    if not data:
        data = {"content": "", "is_active": False}
    return jsonify(data)

@app.route("/api/announcement/set", methods=["POST"])
def set_announcement():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})
    if session.get("role") != "super_admin":
        return jsonify({"success": False, "msg": "权限不足"})
    content = request.json.get("content", "").strip()
    data = {
        "content": content,
        "is_active": bool(content),
        "updated_by": session.get("username"),
        "updated_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    }
    save_json(ANNOUNCEMENT_FILE, data)
    add_log({"u": session.get("username"), "e": "set_announcement"})
    return jsonify({"success": True, "msg": "公告已更新"})


# ========== 维护模式 API ==========
def load_maintenance():
    if os.path.exists(MAINTENANCE_FILE):
        with open(MAINTENANCE_FILE, "r", encoding="utf-8") as f:
            return json.load(f)
    return {"enabled": False, "until": None}

def save_maintenance(data):
    with open(MAINTENANCE_FILE, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

@app.route("/api/maintenance/status")
def get_maintenance_status():
    data = load_maintenance()
    if data.get("enabled") and data.get("until"):
        now = time.time()
        if now >= data["until"]:
            data["enabled"] = False
            save_maintenance(data)
            return jsonify({"enabled": False})
        return jsonify({"enabled": True, "until": data["until"]})
    return jsonify({"enabled": False})

@app.route("/api/maintenance/set", methods=["POST"])
def set_maintenance():
    if "username" not in session:
        return jsonify({"success": False, "msg": "请先登录"})
    if session.get("role") != "super_admin":
        return jsonify({"success": False, "msg": "权限不足"})

    enabled = request.json.get("enabled", False)
    hours = int(request.json.get("hours", 0))

    if enabled and hours > 0:
        data = {
            "enabled": True,
            "until": time.time() + hours * 3600,
            "set_by": session.get("username"),
            "set_at": datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        }
    else:
        data = {"enabled": False, "until": None}

    save_maintenance(data)
    add_log({"u": session.get("username"), "e": "maintenance", "enabled": enabled, "hours": hours})
    return jsonify({"success": True, "msg": "维护模式已更新"})

@app.route("/maintenance")
def maintenance_page():
    return render_template("maintenance.html")

@app.before_request
def check_maintenance():
    if request.path in ['/maintenance', '/api/maintenance/status', '/api/maintenance/set']:
        return None
    if request.path.startswith('/static/') or request.path.startswith('/api/'):
        return None
    if session.get('role') == 'super_admin':
        return None

    data = load_maintenance()
    if data.get('enabled'):
        until = data.get('until', 0)
        if until and time.time() < until:
            return redirect(url_for('maintenance_page', until=int(until)))


# ========== 错误处理 ==========
@app.errorhandler(404)
def not_found(e):
    return "页面不存在", 404

@app.errorhandler(500)
def internal_error(e):
    return "服务器内部错误", 500

@app.route("/test_users")
def test_users():
    users = load_users()
    user_list = [u for u in users if u != "invite_code"]
    return jsonify({"users": user_list})


# ========== 临时变量（兼容旧代码） ==========
TEMP_BAN = {}
ONLINE_USERS = {}
ADMINS = []


if __name__ == "__main__":
    app.run(debug=True, host="0.0.0.0", port=5000)