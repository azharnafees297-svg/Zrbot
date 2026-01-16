import os
import threading
import time
from datetime import datetime
from flask import Flask, render_template_string, request, jsonify
from instagrapi import Client
from instagrapi.exceptions import TwoFactorRequired, ChallengeRequired, BadPassword

app = Flask(__name__)

BOT_THREAD = None
STOP_EVENT = threading.Event()
LOGS = []
SESSION_TOKEN = ""
start_time = 0
total_welcomes = 0

def log(msg):
    timestamp = datetime.now().strftime('%H:%M:%S')
    full_msg = f"[{timestamp}] {msg}"
    LOGS.append(full_msg)
    print(full_msg)

def login_client_token(token):
    cl = Client()
    try:
        if token:
            cl.login_by_sessionid(token)
            log("✅ Token login successful!")
            user = cl.account_info()
            log(f"👤 @{user.username} ready!")
            return cl
    except Exception as e:
        log(f"⚠️ Token error: {e}")
        return None

def login_client_username_pass(username, password):
    cl = Client()
    try:
        cl.login(username, password)
        cl.dump_settings("session.json")
        log("✅ Username/Password login successful!")
        return cl
    except Exception as e:
        log(f"⚠️ Login error: {e}")
        return None

def run_bot(token, username, password, welcome_messages, group_ids, delay, poll_interval, use_custom_name):
    global total_welcomes
    cl = login_client_token(token)
    if not cl:
        cl = login_client_username_pass(username, password)
    
    if not cl:
        log("🛑 Login failed!")
        return

    log("🤖 ULTRA AUTO WELCOME BOT ACTIVATED!")
    known_members = {}
    for gid in group_ids:
        try:
            group = cl.direct_thread(gid)
            known_members[gid] = {user.pk for user in group.users}
            log(f"📊 Group {gid}: {len(known_members[gid])} tracked")
        except Exception as e:
            log(f"⚠️ Group {gid}: {e}")
            known_members[gid] = set()

    while not STOP_EVENT.is_set():
        try:
            for gid in group_ids:
                if STOP_EVENT.is_set(): break
                try:
                    group = cl.direct_thread(gid)
                    current_members = {user.pk for user in group.users}
                    new_members = current_members - known_members[gid]

                    if new_members:
                        for user in group.users:
                            if user.pk in new_members and user.username != cl.account_info().username:
                                if STOP_EVENT.is_set(): break
                                for msg in welcome_messages:
                                    if STOP_EVENT.is_set(): break
                                    final_msg = f"@{user.username} {msg}" if use_custom_name else msg
                                    cl.direct_send(final_msg, thread_ids=[gid])
                                    total_welcomes += 1
                                    log(f"🎉 [{total_welcomes}] @{user.username} → {gid}")
                                    log(f"📤 '{final_msg[:50]}...'")
                                    for _ in range(delay):
                                        if STOP_EVENT.is_set(): break
                                        time.sleep(1)
                                known_members[gid].add(user.pk)
                    known_members[gid] = current_members
                except Exception as e:
                    log(f"⚠️ Group {gid}: {e}")
            if STOP_EVENT.is_set(): break
            log(f"⏳ Scanning... {poll_interval}s")
            for _ in range(poll_interval):
                if STOP_EVENT.is_set(): break
                time.sleep(1)
        except Exception as e:
            log(f"⚠️ Loop error: {e}")
            time.sleep(10)
    log(f"🛑 Stopped. Total welcomes: {total_welcomes}")

@app.route("/")
def index():
    return render_template_string(PAGE_HTML)

@app.route("/set_token", methods=["POST"])
def set_token():
    global SESSION_TOKEN
    token = request.form.get("token", "").strip()
    if token:
        SESSION_TOKEN = token
        log(f"🔑 Token activated: {token[:20]}...")
        return jsonify({"message": "✅ Token ready!"})
    return jsonify({"error": "Empty token!"})

@app.route("/start", methods=["POST"])
def start_bot():
    global BOT_THREAD, STOP_EVENT, start_time
    if BOT_THREAD and BOT_THREAD.is_alive():
        return jsonify({"message": "⚙️ Bot running!"})
    
    token = SESSION_TOKEN
    username = request.form.get("username", "")
    password = request.form.get("password", "")
    welcome_raw = request.form.get("welcome", "")
    welcome_messages = [m.strip() for m in welcome_raw.splitlines() if m.strip()]
    group_ids = [g.strip() for g in request.form.get("group_ids", "").split(",") if g.strip()]
    delay = int(request.form.get("delay", 3))
    poll_interval = int(request.form.get("poll", 10))
    use_custom_name = request.form.get("use_custom_name") == "yes"

    if not welcome_messages or not group_ids:
        return jsonify({"message": "⚠️ Messages & Groups required!"})
    if not token and not (username and password):
        return jsonify({"message": "❌ Token OR credentials required!"})

    STOP_EVENT.clear()
    start_time = time.time()
    BOT_THREAD = threading.Thread(target=run_bot, args=(token, username, password, welcome_messages, group_ids, delay, poll_interval, use_custom_name), daemon=True)
    BOT_THREAD.start()
    log("🚀 ULTRA BOT LIVE!")
    return jsonify({"message": "✅ Monitoring new members..."})

@app.route("/stop", methods=["POST"])
def stop_bot():
    global BOT_THREAD, STOP_EVENT
    STOP_EVENT.set()
    log("🛑 Emergency stop!")
    if BOT_THREAD:
        BOT_THREAD.join(timeout=10)
    log("✅ Bot terminated!")
    return jsonify({"message": "✅ Bot stopped!"})

@app.route("/logs")
def get_logs():
    return jsonify({"logs": LOGS[-50:], "token_set": bool(SESSION_TOKEN), "welcomes": total_welcomes})

@app.route("/status")
def status():
    uptime = 0
    if start_time:
        uptime = int(time.time() - start_time)
    return jsonify({
        "token_ready": bool(SESSION_TOKEN),
        "bot_running": BOT_THREAD and BOT_THREAD.is_alive() if BOT_THREAD else False,
        "log_count": len(LOGS),
        "uptime": uptime,
        "welcomes": total_welcomes
    })

PAGE_HTML = """
<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>🚀 ULTRA WELCOME BOT</title>
<link href="https://fonts.googleapis.com/css2?family=Orbitron:wght@400;700;900&family=Poppins:wght@300;400;500;600;700&display=swap" rel="stylesheet">
<link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
<style>
* { margin: 0; padding: 0; box-sizing: border-box; }

body {
    font-family: 'Poppins', sans-serif;
    background: linear-gradient(135deg, #0f0f23 0%, #1a1a2e 50%, #16213e 100%);
    color: #fff;
    min-height: 100vh;
    overflow-x: hidden;
}

.container {
    max-width: 1400px;
    margin: 0 auto;
    padding: 20px;
}

.glass-card {
    background: rgba(255, 255, 255, 0.1);
    backdrop-filter: blur(20px);
    border-radius: 25px;
    padding: 40px;
    border: 1px solid rgba(255, 255, 255, 0.2);
    box-shadow: 0 25px 50px rgba(0, 0, 0, 0.3);
    position: relative;
    overflow: hidden;
    margin-bottom: 30px;
}

.glass-card::before {
    content: '';
    position: absolute;
    top: 0;
    left: 0;
    right: 0;
    height: 4px;
    background: linear-gradient(90deg, #00eaff, #ff00ff, #00ff88);
    background-size: 300% 100%;
    animation: shimmer 3s infinite;
}

@keyframes shimmer {
    0% { background-position: 0% 0; }
    50% { background-position: 100% 0; }
    100% { background-position: 0% 0; }
}

h1 {
    text-align: center;
    font-family: 'Orbitron', monospace;
    font-size: 3rem;
    font-weight: 700;
    background: linear-gradient(45deg, #00eaff, #ff00ff);
    -webkit-background-clip: text;
    -webkit-text-fill-color: transparent;
    background-clip: text;
    margin-bottom: 30px;
    text-shadow: 0 0 30px rgba(0, 234, 255, 0.5);
}

.status-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(250px, 1fr));
    gap: 20px;
    margin-bottom: 30px;
}

.status-card {
    background: rgba(255, 255, 255, 0.1);
    border-radius: 20px;
    padding: 25px;
    text-align: center;
    border: 2px solid rgba(0, 234, 255, 0.3);
    transition: all 0.3s ease;
    cursor: pointer;
}

.status-card:hover {
    transform: translateY(-5px);
    border-color: #00eaff;
    box-shadow: 0 15px 30px rgba(0, 234, 255, 0.3);
}

.status-card.ready {
    border-color: #00ff88;
    background: rgba(0, 255, 136, 0.2);
}

.status-card.running {
    border-color: #00ff88;
    background: rgba(0, 255, 136, 0.3);
    animation: pulse 2s infinite;
}

@keyframes pulse {
    0% { box-shadow: 0 0 0 0 rgba(0, 255, 136, 0.7); }
    70% { box-shadow: 0 0 0 20px rgba(0, 255, 136, 0); }
    100% { box-shadow: 0 0 0 0 rgba(0, 255, 136, 0); }
}

.status-card.error {
    border-color: #ff4757;
    background: rgba(255, 71, 87, 0.2);
}

.status-icon {
    font-size: 2.5rem;
    margin-bottom: 15px;
    display: block;
}

.token-box {
    background: rgba(0, 255, 136, 0.15);
    border: 2px solid #00ff88;
    border-radius: 20px;
    padding: 30px;
    margin-bottom: 30px;
    text-align: center;
}

.form-grid {
    display: grid;
    grid-template-columns: repeat(auto-fit, minmax(350px, 1fr));
    gap: 25px;
    margin-bottom: 40px;
}

.input-group {
    position: relative;
}

.input-group label {
    display: block;
    margin-bottom: 12px;
    color: #00eaff;
    font-weight: 600;
    font-size: 1rem;
    text-transform: uppercase;
    letter-spacing: 1px;
}

input, textarea, select {
    width: 100%;
    padding: 18px 20px;
    background: rgba(255, 255, 255, 0.1);
    border: 2px solid rgba(0, 234, 255, 0.3);
    border-radius: 15px;
    color: #fff;
    font-size: 16px;
    font-family: 'Poppins', sans-serif;
    transition: all 0.3s ease;
    box-shadow: inset 0 2px 10px rgba(0, 0, 0, 0.2);
}

input:focus, textarea:focus, select:focus {
    outline: none;
    border-color: #00eaff;
    background: rgba(255, 255, 255, 0.15);
    box-shadow: 0 0 20px rgba(0, 234, 255, 0.3);
    transform: translateY(-2px);
}

textarea {
    resize: vertical;
    min-height: 140px;
}

select {
    cursor: pointer;
    appearance: none;
    background-image: url("data:image/svg+xml,%3Csvg xmlns='http://www.w3.org/2000/svg' width='24' height='24' viewBox='0 0 24 24' fill='none' stroke='%2300eaff' stroke-width='2'%3E%3Cpolyline points='6 9 12 15 18 9'%3E%3C/polyline%3E%3C/svg%3E");
    background-repeat: no-repeat;
    background-position: right 15px center;
    background-size: 18px;
    padding-right: 45px;
}

.full-width {
    grid-column: 1 / -1;
}

.btn {
    border: none;
    padding: 18px 40px;
    font-size: 16px;
    font-weight: 700;
    border-radius: 15px;
    color: white;
    cursor: pointer;
    transition: all 0.3s ease;
    text-transform: uppercase;
    letter-spacing: 1.5px;
    box-shadow: 0 8px 25px rgba(0, 0, 0, 0.3);
    font-family: 'Orbitron', monospace;
    margin: 10px;
}

.btn:hover {
    transform: translateY(-3px);
    box-shadow: 0 12px 35px rgba(0, 0, 0, 0.4);
}

.btn:active {
    transform: translateY(-1px);
}

.btn-success {
    background: linear-gradient(135deg, #00ff88, #00cc66);
}

.btn-primary {
    background: linear-gradient(135deg, #00c6ff, #0072ff);
    font-size: 18px;
    padding: 22px 50px;
}

.btn-danger {
    background: linear-gradient(135deg, #ff4757, #ff3838);
}

.btn-sample {
    background: linear-gradient(135deg, #43e97b, #38f9d7);
}

.buttons {
    display: flex;
    justify-content: center;
    flex-wrap: wrap;
    gap: 15px;
    margin: 40px 0;
}

.log-section {
    background: rgba(0, 0, 0, 0.5);
    border-radius: 20px;
    padding: 30px;
    border: 2px solid rgba(0, 234, 255, 0.3);
    margin-top: 30px;
}

.log-section h3 {
    text-align: center;
    margin-bottom: 20px;
    color: #00eaff;
    font-size: 1.5rem;
    font-weight: 600;
}

.log-box {
    background: rgba(0, 0, 0, 0.8);
    border-radius: 15px;
    padding: 20px;
    font-family: 'Courier New', monospace;
    font-size: 14px;
    line-height: 1.6;
    height: 350px;
    overflow-y: auto;
    border: 1px solid rgba(0, 234, 255, 0.4);
    box-shadow: inset 0 0 15px rgba(0, 0, 0, 0.5);
    max-height: 350px;
}

.log-box::-webkit-scrollbar {
    width: 8px;
}

.log-box::-webkit-scrollbar-track {
    background: rgba(0, 0, 0, 0.4);
    border-radius: 4px;
}

.log-box::-webkit-scrollbar-thumb {
    background: #00eaff;
    border-radius: 4px;
}

.log-box::-webkit-scrollbar-thumb:hover {
    background: #ff00ff;
}

@media (max-width: 768px) {
    .container {
        padding: 15px;
    }
    
    .glass-card {
        padding: 25px 20px;
    }
    
    h1 {
        font-size: 2.2rem;
    }
    
    .form-grid {
        grid-template-columns: 1fr;
        gap: 20px;
    }
    
    .btn {
        width: 100%;
        margin: 8px 0;
    }
    
    .btn-primary {
        padding: 20px;
        font-size: 16px;
    }
    
    .status-grid {
        grid-template-columns: repeat(2, 1fr);
        gap: 15px;
    }
    
    .log-box {
        height: 250px;
        font-size: 13px;
    }
}

@media (max-width: 480px) {
    .status-grid {
        grid-template-columns: 1fr;
    }
}
</style>
</head>
<body>
<div class="container">
    <div class="glass-card">
        <h1><i class="fas fa-robot"></i> AUTO WELCOME BOT</h1>

        <div class="status-grid" id="statusGrid">
            <div class="status-card error" id="tokenCard">
                <i class="fas fa-key status-icon"></i>
                <strong>Token</strong><br>
                <span id="tokenStatus">❌ Missing</span>
            </div>
            <div class="status-card error" id="botCard">
                <i class="fas fa-play status-icon"></i>
                <strong>Bot</strong><br>
                <span id="botStatus">🔴 Stopped</span>
            </div>
            <div class="status-card">
                <i class="fas fa-users status-icon"></i>
                <strong>Welcomes</strong><br>
                <span id="welcomeCount">0</span>
            </div>
            <div class="status-card">
                <i class="fas fa-clock status-icon"></i>
                <strong>Uptime</strong><br>
                <span id="uptime">00:00:00</span>
            </div>
        </div>

        <div class="token-box">
            <h3><i class="fas fa-paste"></i> Paste Token Here</h3>
            <form id="tokenForm">
                <div class="input-group full-width">
                    <label>Session Token</label>
                    <input type="text" id="tokenInput" name="token" placeholder="56748960230%3AF8ELTyGZTkSadW...">
                </div>
                <button type="button" class="btn btn-success" onclick="setToken()">
                    <i class="fas fa-check"></i> SET TOKEN
                </button>
            </form>
            <div id="tokenStatusText" style="margin-top: 10px; color: #00ff88;"></div>
        </div>

        <form id="botForm">
            <div class="form-grid">
                <div class="input-group">
                    <label><i class="fas fa-user"></i> Username (Optional)</label>
                    <input type="text" name="username" placeholder="@username">
                </div>

                <div class="input-group">
                    <label><i class="fas fa-lock"></i> Password (Optional)</label>
                    <input type="password" name="password" placeholder="••••••••">
                </div>

                <div class="input-group full-width">
                    <label><i class="fas fa-comment-dots"></i> Welcome Messages</label>
                    <textarea name="welcome" placeholder="Welcome @username!&#10;Glad you're here!&#10;Say hello everyone!"></textarea>
                </div>

                <div class="input-group full-width">
                    <label><i class="fas fa-users"></i> Group IDs</label>
                    <input type="text" name="group_ids" placeholder="24632887389663044, 123456789">
                </div>

                <div class="input-group">
                    <label><i class="fas fa-user-tag"></i> Mention Username?</label>
                    <select name="use_custom_name">
                        <option value="yes">✅ Yes (@username)</option>
                        <option value="no">❌ No</option>
                    </select>
                </div>

                <div class="input-group">
                    <label><i class="fas fa-stopwatch"></i> Delay (seconds)</label>
                    <input type="number" name="delay" value="3" min="1">
                </div>

                <div class="input-group">
                    <label><i class="fas fa-sync"></i> Check Interval</label>
                    <input type="number" name="poll" value="10" min="5">
                </div>
            </div>

            <div class="buttons">
                <button type="button" class="btn btn-primary" onclick="startBot()" id="startBtn" disabled>
                    <i class="fas fa-rocket"></i> START BOT
                </button>
                <button type="button" class="btn btn-danger" onclick="stopBot()">
                    <i class="fas fa-stop"></i> STOP BOT
                </button>
                <button type="button" class="btn btn-sample" onclick="downloadSample()">
                    <i class="fas fa-download"></i> SAMPLE
                </button>
            </div>
        </form>

        <div class="log-section">
            <h3><i class="fas fa-terminal"></i> Live Logs</h3>
            <div class="log-box" id="logs">Bot ready! Paste token and start monitoring...</div>
        </div>
    </div>
</div>

<script>
let tokenSet = false;
let startTime = 0;

function setToken() {
    const token = document.getElementById('tokenInput').value.trim();
    if(!token) return alert('❌ Token paste करें!');
    
    const form = new FormData();
    form.append('token', token);
    
    fetch('/set_token', {method: 'POST', body: form})
    .then(res => res.json())
    .then(data => {
        if(data.message) {
            document.getElementById('tokenStatusText').innerHTML = '✅ Token set!';
            tokenSet = true;
            document.getElementById('startBtn').disabled = false;
            document.getElementById('tokenCard').className = 'status-card ready';
            document.getElementById('tokenStatus').innerHTML = '✅ Ready';
            alert('✅ Token activated!');
        } else {
            alert('❌ ' + (data.error || 'Token error'));
        }
    }).catch(e => alert('❌ Error: ' + e.message));
}

function startBot() {
    if(!tokenSet) return alert('❌ पहले Token set करें!');
    const form = new FormData(document.getElementById('botForm'));
    
    fetch('/start', {method: 'POST', body: form})
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        if(data.message.includes('✅')) {
            document.getElementById('botCard').className = 'status-card running';
            document.getElementById('botStatus').innerHTML = '🟢 Running';
            startTime = Date.now();
        }
    }).catch(e => alert('❌ ' + e.message));
}

function stopBot() {
    fetch('/stop', {method: 'POST'})
    .then(res => res.json())
    .then(data => {
        alert(data.message);
        document.getElementById('botCard').className = 'status-card error';
        document.getElementById('botStatus').innerHTML = '🔴 Stopped';
    }).catch(e => alert('❌ Error'));
}

function fetchLogs() {
    fetch('/logs')
    .then(res => res.json())
    .then(data => {
        const box = document.getElementById('logs');
        box.innerHTML = data.logs.join('<br>');
        box.scrollTop = box.scrollHeight;
        document.getElementById('welcomeCount').textContent = data.welcomes || 0;
    });
}

function updateStatus() {
    fetch('/status')
    .then(res => res.json())
    .then(data => {
        document.getElementById('tokenStatus').textContent = data.token_ready ? '✅ Ready' : '❌ Missing';
        document.getElementById('botStatus').textContent = data.bot_running ? '🟢 Live' : '🔴 Stopped';
        
        if(data.uptime > 0) {
            const total = Math.floor(data.uptime);
            const h = Math.floor(total / 3600);
            const m = Math.floor((total % 3600) / 60);
            const s = total % 60;
            document.getElementById('uptime').textContent = 
                `${h.toString().padStart(2,'0')}:${m.toString().padStart(2,'0')}:${s.toString().padStart(2,'0')}`;
        }
    });
}

function downloadSample() {
    const text = "Welcome @username! 🎉\
Glad you're here! 👋\
Introduce yourself! 💬\
Stay active 24x7! 🔥";
    const blob = new Blob([text], {type: 'text/plain'});
    const link = document.createElement('a');
    link.href = URL.createObjectURL(blob);
    link.download = 'welcome.txt';
    link.click();
}

setInterval(fetchLogs, 2000);
setInterval(updateStatus, 3000);
updateStatus();
</script>
</body>
</html>
"""

if __name__ == "__main__":
    port = int(os.environ.get("PORT", 5000))
    print("🚀 SMOOTH WELCOME BOT - No lag, perfect scroll!")
    app.run(host="0.0.0.0", port=port, debug=False)