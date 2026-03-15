from flask import Flask, jsonify, request, render_template, session, redirect, url_for, send_from_directory
from datetime import datetime
from werkzeug.security import generate_password_hash, check_password_hash
import random
import os

from ml.storage import init_db, _connect, log_event, update_hourly, get_user_state, set_user_mode, set_user_relay
from ml.fake_seed import seed_if_empty, seed_for_user
from ml.learner import (
    auto_decision, 
    active_hours_chart, 
    raw_frequency_chart,
    intensity_timeline, 
    usage_pattern, 
    peak_time_text,
    get_learning_summary,
    record_feedback
)

app = Flask(__name__)
app.secret_key = os.environ.get("FLASK_SECRET_KEY", "CHANGE_THIS_SECRET_IN_PRODUCTION")

# Initialize DB on startup
init_db()

# Auth helpers
def require_login():
    return "user_id" in session

def current_user_id():
    return session.get("user_id")

# -------------------------
# Pages
# -------------------------

@app.route("/favicon.ico")
def favicon():
    return send_from_directory(app.static_folder, "favicon.ico")

@app.route("/")
def home():
    if require_login():
        return redirect("/dashboard")
    return redirect("/login")

@app.route("/login", methods=["GET", "POST"])
def login():
    if request.method == "POST":
        identity = request.form.get("identity", "").strip()
        password = request.form.get("password", "")

        conn = _connect()
        user = conn.execute(
            "SELECT * FROM users WHERE username=? OR email=?",
            (identity, identity)
        ).fetchone()
        conn.close()

        if not user or not check_password_hash(user["password_hash"], password):
            return render_template("login.html", error="Invalid credentials")

        session["user_id"] = user["id"]
        session["username"] = user["username"]
        
        # Seed demo data for this user on first login if empty
        seed_if_empty(user["id"])
        
        return redirect("/dashboard")

    return render_template("login.html")

@app.route("/signup", methods=["GET", "POST"])
def signup():
    if request.method == "POST":
        username = request.form.get("username", "").strip()
        email = request.form.get("email", "").strip()
        password = request.form.get("password", "")

        if not username or not email or not password:
            return render_template("signup.html", error="All fields are required")

        pw_hash = generate_password_hash(password)

        conn = _connect()
        try:
            cur = conn.cursor()
            cur.execute(
                "INSERT INTO users (username, email, password_hash) VALUES (?, ?, ?)",
                (username, email, pw_hash)
            )
            user_id = cur.lastrowid
            conn.execute("INSERT OR IGNORE INTO user_state (user_id, mode, relay) VALUES (?, 'AUTO', 'OFF')", (user_id,))
            conn.commit()
            
            # Seed demo data immediately so the dashboard looks good
            seed_for_user(user_id)
            
        except Exception:
            conn.close()
            return render_template("signup.html", error="Username or email already exists")
        conn.close()

        return render_template("login.html", success="Account created! Please login.")

    return render_template("signup.html")

@app.route("/logout")
def logout():
    session.clear()
    return redirect("/login")

@app.route("/dashboard")
def dashboard_page():
    if not require_login():
        return redirect("/login")
    return render_template("detd.html")

@app.route("/insights")
def insights_page():
    if not require_login():
        return redirect("/login")
    return render_template("insights.html")

# -------------------------------------------------------
# Dashboard API:
# - Uses real ML learner data
# -------------------------------------------------------
@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    if not require_login():
        return jsonify({"success": False, "error": "Not logged in"}), 401
    
    user_id = session["user_id"]
    st = get_user_state(user_id)

    # AUTO mode decision from ML
    relay = st["relay"]
    if st["mode"] == "AUTO":
        relay = auto_decision(user_id)
        if relay != st["relay"]:
            set_user_relay(user_id, relay)

    payload = {
        "operatingMode": st["mode"],
        "relayStatus": relay,
        "dataSource": "ML Pattern (Beta-Binomial)",

        "activeHours": active_hours_chart(user_id),
        "usageFrequency": raw_frequency_chart(user_id),
        "intensityTimeline": intensity_timeline(user_id),
        "usagePattern": usage_pattern(user_id),

        "summary": {
            "peakTime": peak_time_text(user_id),
            "avgIntensity": get_learning_summary(user_id)["avgIntensity"],
            "totalDuration": f"{sum(usage_pattern(user_id)['values'])} hrs/day"
        },

        "timestamp": datetime.now().isoformat()
    }

    return jsonify(payload)

@app.route("/api/insights", methods=["GET"])
def api_insights():
    if not require_login():
        return jsonify({"success": False, "error": "Not logged in"}), 401
    
    user_id = session["user_id"]
    return jsonify(get_learning_summary(user_id))

# ESP Auth
ESP_API_KEY = "mysecret123"

def esp_auth_ok():
    return request.headers.get("X-ESP-KEY") == ESP_API_KEY

@app.route("/api/esp/dashboard", methods=["GET"])
def esp_dashboard():
    if not esp_auth_ok():
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    # For ESP, we only return global/latest state
    # In a real multi-user system, ESP would belong to a specific user_id
    # For now, we assume user_id=1 for the demo ESP
    user_id = 1
    st = get_user_state(user_id)
    
    relay = st["relay"]
    if st["mode"] == "AUTO":
        relay = auto_decision(user_id)

    return jsonify({
        "success": True,
        "operatingMode": st["mode"],
        "relayStatus": relay,
        "timestamp": datetime.now().isoformat()
    })

# -------------------------------------------------------
# Control API
# -------------------------------------------------------
@app.route("/api/mode", methods=["POST"])
def set_mode():
    if not require_login():
        return jsonify({"success": False, "error": "Not logged in"}), 401

    data = request.get_json(force=True)
    mode = (data.get("mode") or "").upper()

    if mode not in ["AUTO", "MANUAL"]:
        return jsonify({"error": "Invalid mode"}), 400

    user_id = session["user_id"]
    set_user_mode(user_id, mode)
    log_event("SYSTEM", "MODE", f"User set mode {mode}", user_id=user_id)
    
    relay = get_user_state(user_id)["relay"]
    if mode == "AUTO":
        relay = auto_decision(user_id)
        set_user_relay(user_id, relay)

    return jsonify({"success": True, "mode": mode, "relay": relay})

@app.route("/api/relay", methods=["POST"])
def relay_control():
    if not require_login():
        return jsonify({"success": False, "error": "Not logged in"}), 401
    
    user_id = session["user_id"]
    st = get_user_state(user_id)
    data = request.get_json(force=True)
    state = (data.get("state") or data.get("status") or "").upper()

    if state not in ["ON", "OFF"]:
        return jsonify({"success": False, "error": "Invalid relay state"}), 400

    if st["mode"] != "MANUAL":
        return jsonify({"error": "Control allowed only in MANUAL mode"}), 403

    set_user_relay(user_id, state)
    
    # LEARNING SIGNAL: Record manual interaction
    hour = datetime.now().hour
    record_feedback(user_id, hour, state)
    log_event("MANUAL", state, f"User manual set {state}", user_id=user_id)
    
    return jsonify({"success": True, "relayStatus": state, "mode": st["mode"]})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)


