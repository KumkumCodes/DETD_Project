from flask import Flask, jsonify, request, render_template,session,redirect,url_for,send_from_directory,abort
from datetime import datetime
from werkzeug.security import generate_password_hash,check_password_hash
import random
from ml.storage import init_db, _connect,log_event, update_hourly,get_user_state,set_user_mode,set_user_relay
from ml.fake_seed import seed_if_empty
from ml.learner import auto_decision, active_hours_chart, intensity_timeline, usage_pattern, peak_time_text

app = Flask(__name__)
app.secret_key= "CHANGE_THIS_SECRET_IN_PRODUCTION"

#Init DB +seed
init_db()
seed_if_empty()

#Auth helpers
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

# -----------------------------------------
# Default boot state:
# AUTO = default (works without human)
# relay OFF = safe startup state
# -----------------------------------------
system_state = {
    "mode": "AUTO",     # AUTO or MANUAL
    "relay": "OFF",     # ON/OFF
    "dataSource": "Learned Pattern (seed + user feedback)" #shown on UI
}
def demo_active_hours():
    # ML learned probability (looks realistic)
    labels = [f"{h:02d}:00" for h in range(24)]
    values = [
        0.1, 0.1, 0.1, 0.2, 0.4,
        0.7, 0.9, 0.8, 0.4, 0.2,
        0.1, 0.1, 0.1, 0.1, 0.2,
        0.4, 0.6, 0.85, 0.95, 0.9,
        0.6, 0.3, 0.2, 0.1
    ]
    return {"labels": labels, "values": values}

 

def demo_intensity_timeline():
    labels = []
    values = []
    now = datetime.now()
    # last 12 points, 5-min interval
    for i in range(12):
        t = now.timestamp() - (11- i) * 5 * 60
        dt = datetime.fromtimestamp(t)
        labels.append(dt.strftime("%I:%M %p"))
        values.append(random.randint(60, 90))
    return {"labels": labels, "values": values}

def demo_usage_pattern():
    labels = [f"{i:02d}:00" for i in range(24)]
    values = [1 if (6 <= h <= 8 or 18 <= h <= 21) else 0 for h in range(24)]
    return {"labels": labels, "values": values} 

def demo_peak_time_text():
    return "05:30 - 07:00 & 19:00 - 20:00"

def auto_decision_demo():
    """AUTO mode me relay ka decision (demo logic). Later replace with ML decision."""
    hour = datetime.now().hour
    if (5 <= hour <= 8) or (18 <= hour <= 21):
        return "ON"
    return "OFF"


#  Version-safe init (no before_first_request)
def bootstrap():
    init_db()
    seed_if_empty()

bootstrap()



# -------------------------------------------------------
# Dashboard API:
# - AUTO: relay decided by learned pattern
# - MANUAL: relay remains whatever user last set
# -------------------------------------------------------
@app.route("/api/dashboard", methods=["GET"])
def dashboard():
    print("Headers:",dict(request.headers))
    print("Cookies:",request.cookies)
    if not require_login():
        return jsonify({"success": False, "error":"Not logged in"}),401
    
    user_id = session["user_id"]
    st = get_user_state(user_id)



    if system_state["mode"] == "AUTO":
        relay= auto_decision_demo()
        system_state["relay"] = relay
        set_user_relay(user_id , relay)

    usage = demo_usage_pattern()
    total_on_hours = sum(1 for v in usage["values"] if v==1)

    payload = {
        "operatingMode": system_state["mode"],
        "relayStatus": system_state["relay"],
        "dataSource": system_state["dataSource"],

        "activeHours": demo_active_hours(),
        "intensityTimeline": demo_intensity_timeline(),
        "usagePattern": demo_usage_pattern(),

        "summary": {
            "peakTime": demo_peak_time_text(),
            "avgIntensity": 70,
            "totalDuration": "4 hrs/day"
        },

        #  IMPORTANT: timestamp string only (JSON safe)
        "timestamp": datetime.now().isoformat()
    }

    return jsonify(payload)

ESP_API_KEY = "mysecret123"   # change this

def esp_auth_ok():
    return request.headers.get("X-ESP-KEY") == ESP_API_KEY

@app.route("/api/esp/dashboard", methods=["GET"])
def esp_dashboard():
    if not esp_auth_ok():
        return jsonify({"success": False, "error": "Unauthorized"}), 401

    # If you want ESP to also run AUTO logic:
    if system_state["mode"] == "AUTO":
        relay = auto_decision_demo()
        system_state["relay"] = relay

    # Return only what ESP needs (keep it small)
    return jsonify({
        "success": True,
        "operatingMode": system_state["mode"],
        "relayStatus": system_state["relay"],
        "timestamp": datetime.now().isoformat()
    })











# -------------------------------------------------------
# Mode control from website
# -------------------------------------------------------
@app.route("/api/mode", methods=["POST"])
def set_mode():
    if not require_login():
        return jsonify({"success": False , "error": "Not logged in"}),401

    data = request.get_json(force=True)
    mode = (data.get("mode") or "").upper()

    if mode not in ["AUTO", "MANUAL"]:
        return jsonify({"error": "Invalid mode"}), 400


    set_user_mode(session["user_id"],mode)
    log_event("SYSTEM","MODE",f"user set mode{mode}",user_id= session["user_id"])
    system_state["mode"] = mode
    #if switched to auto, immediately compute relay
    if system_state["mode"]=="AUTO":
        system_state["relay"] = auto_decision_demo()

    return jsonify({"success": True, "mode": system_state["mode"],"relay": system_state["relay"]})

# -------------------------------------------------------
# Manual relay control (MANUAL only)
# -------------------------------------------------------
@app.route("/api/relay", methods=["POST"])
def relay_control():
    if not require_login():
        return jsonify({"success": False, "error": "Not logged in"}), 401
    
    user_id = session["user_id"]
    st = get_user_state(user_id)
    data = request.get_json(force=True)
    state = (data.get("state") or data.get("status")or "").upper()

    if state not in ["ON", "OFF"]:
        return jsonify({"success": False, "error": "Invalid relay state it must be ON or OFF"}), 400

    if system_state["mode"] != "MANUAL":
        return jsonify({"error": "Relay control allowed only in MANUAL mode"}), 403
    set_user_relay(user_id, state)

    #learning signal
    hour= datetime.now().hour
    update_hourly(session["user_id"],hour , state)
    log_event("MANUAL",state, f"user set relay {state} at hour {hour}")
    system_state["relay"] = state
    return jsonify({"success": True, "relayStatus":system_state["relay"],"mode": system_state["mode"]})

if __name__ == "__main__":
    app.run(host="0.0.0.0", port=5000, debug=True)

