from flask import Flask, render_template, jsonify, request
import subprocess, platform, time, threading, speedtest

app = Flask(__name__)

running = False
latest = {}
history = []
events = []

speed_state = {"running": False, "data": None}
start_time = None

threshold = 200  # 🔥 threshold ms

# ================= AI LOGIC ================= #
def classify(ping):
    if ping is None:
        return "No Connection"
    elif ping < 50:
        return "Excellent"
    elif ping < 150:
        return "Good"
    elif ping < 300:
        return "Poor"
    return "Bad"

def suggestion(ping):
    if ping is None:
        return "No Internet"
    elif ping < 50:
        return "🔥 Gaming Ready"
    elif ping < 150:
        return "👍 Good"
    elif ping < 300:
        return "⚠️ Slow"
    return "❌ Bad Connection"

def health(ping):
    if ping is None:
        return 0
    if ping < 50: return 100
    if ping < 100: return 80
    if ping < 200: return 60
    if ping < 300: return 40
    return 10

# ================= FIXED PING ================= #
def measure_ping():
    try:
        cmd = ["ping", "-n", "1", "8.8.8.8"] if platform.system()=="Windows" else ["ping","-c","1","8.8.8.8"]
        out = subprocess.run(cmd, capture_output=True, text=True)

        for line in out.stdout.split("\n"):
            if "time=" in line.lower():
                value = line.lower().split("time=")[1].split()[0]
                value = value.replace("ms", "").replace("<", "")
                return float(value)
    except:
        pass
    return None

# ================= MONITOR ================= #
def monitor():
    global latest, running, history, events, start_time

    start_time = time.time()

    while running:
        ping = measure_ping()
        status = classify(ping)
        sug = suggestion(ping)
        uptime = int(time.time() - start_time)
        current_time = time.strftime("%H:%M:%S")

        if ping is None:
            color = "gray"
        elif ping < 100:
            color = "#00ff7f"
        elif ping < 300:
            color = "orange"
        else:
            color = "red"

        # 🔊 ALERT CONDITION
        alert = False
        if ping is None or (ping is not None and ping > threshold):
            alert = True
            events.append(f"[{current_time}] 🚨 Alert! Ping: {ping}")

        latest = {
            "ping": ping,
            "ping_box": f"{ping} ms" if ping is not None else "-- ms",
            "connection_box": status,
            "status": status,
            "suggestion": sug,
            "color": color,
            "health": health(ping),
            "time": current_time,
            "uptime": uptime,
            "alert": alert
        }

        history.append({"time": current_time, "ping": ping if ping is not None else 0})
        if len(history) > 60:
            history.pop(0)

        if status in ["Poor", "Bad"]:
            events.append(f"[{current_time}] {status} ({ping})")

        time.sleep(1)

# ================= SPEED TEST ================= #
def speed_worker():
    global speed_state

    try:
        st = speedtest.Speedtest()
        st.get_best_server()

        speed_state["data"] = {
            "download": round(st.download()/1_000_000,2),
            "upload": round(st.upload()/1_000_000,2),
            "status": "done"
        }

    except:
        speed_state["data"] = {"status":"failed"}

    speed_state["running"] = False

@app.route("/speed/start")
def speed_start():
    if not speed_state["running"]:
        speed_state["running"] = True
        speed_state["data"] = {"status":"running"}
        threading.Thread(target=speed_worker, daemon=True).start()

    return jsonify({"msg":"started"})

@app.route("/speed/status")
def speed_status():
    return jsonify(speed_state["data"] or {"status":"idle"})

# ================= AI ================= #
@app.route("/ai", methods=["POST"])
def ai():
    text = request.json.get("command","").lower()
    ping = latest.get("ping")
    status = latest.get("status")

    # 🚀 Speed Test
    if "speed" in text:
        return jsonify({"reply":"🚀 Starting speed test...", "action":"speed"})

    # 📡 Ping / Latency
    elif "ping" in text or "latency" in text:
        return jsonify({
            "reply": f"📡 Latency: {ping} ms" if ping is not None else "❌ No latency data"
        })

    # 🌐 Status
    elif "status" in text:
        return jsonify({"reply": status})

    # 🤖 Smart AI
    elif "network" in text or "internet" in text:
        if ping is None:
            return jsonify({"reply": "❌ No internet connection"})
        elif ping < 50:
            return jsonify({"reply": "🔥 Your internet is excellent"})
        elif ping < 150:
            return jsonify({"reply": "👍 Your internet is good"})
        elif ping < 300:
            return jsonify({"reply": "⚠️ Your internet is slow"})
        else:
            return jsonify({"reply": "❌ Your internet is very bad"})

    return jsonify({"reply":"Try: speed, ping, latency, status"})

# ================= ROUTES ================= #
@app.route("/")
def home():
    return render_template("index.html")

@app.route("/start")
def start():
    global running
    if not running:
        running = True
        threading.Thread(target=monitor, daemon=True).start()
    return jsonify({"msg":"started"})

@app.route("/stop")
def stop():
    global running
    running = False
    return jsonify({"msg":"stopped"})

@app.route("/status")
def status():
    return jsonify(latest)

@app.route("/history")
def hist():
    return jsonify(history)

@app.route("/events")
def ev():
    return jsonify(events[-20:])

if __name__ == "__main__":
    app.run(debug=True)