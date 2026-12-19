import os
from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from config import (
    load_settings, save_settings, parse_list,
    get_admins, get_gc_ids,
)
from db import init_db, get_stats
from bot import runtime, login, verify_code, start_bot, stop_bot

app = Flask(__name__)
app.secret_key = os.environ.get("SECRET_KEY", "eren-ig-gc-bot-secret")

init_db()


@app.route("/")
def home():
    if session.get("logged_in"):
        return redirect(url_for("dashboard"))
    return render_template("login.html", error=None)


@app.route("/login", methods=["POST"])
def do_login():
    data = request.get_json(force=True)
    username   = (data.get("username") or "").strip()
    password   = (data.get("password") or "").strip()
    session_id = (data.get("session_id") or "").strip()
    admins     = parse_list(data.get("admins") or "")
    gc_ids     = parse_list(data.get("gc_thread_ids") or "")

    if not username:
        return jsonify({"ok": False, "error": "Enter bot username"}), 400
    if not password and not session_id:
        return jsonify({"ok": False, "error": "Enter password or session ID"}), 400

    res = login(username, password, session_id)

    # 2FA needed?
    if res.get("need_2fa"):
        return jsonify({"ok": False, "need_2fa": True, "method": res.get("method", "sms")}), 200

    if not res.get("ok"):
        return jsonify(res), 400

    # Save settings
    s = load_settings()
    if admins:
        s["admins"] = ",".join(admins)
    if gc_ids:
        s["gc_thread_ids"] = ",".join(gc_ids)
    if res.get("user"):
        s["bot_user"] = res.get("user")
    save_settings(s)

    session["logged_in"] = True
    session["bot_user"] = res.get("user")
    return jsonify({"ok": True, "user": res.get("user")})


@app.route("/verify_code", methods=["POST"])
def do_verify():
    data = request.get_json(force=True)
    code = (data.get("code") or "").strip()
    admins = parse_list(data.get("admins") or "")
    gc_ids = parse_list(data.get("gc_thread_ids") or "")

    if not code:
        return jsonify({"ok": False, "error": "Enter the verification code"}), 400

    res = verify_code(code)
    if not res.get("ok"):
        return jsonify(res), 400

    s = load_settings()
    if admins:
        s["admins"] = ",".join(admins)
    if gc_ids:
        s["gc_thread_ids"] = ",".join(gc_ids)
    if res.get("user"):
        s["bot_user"] = res.get("user")
    save_settings(s)

    session["logged_in"] = True
    session["bot_user"] = res.get("user")
    return jsonify({"ok": True, "user": res.get("user")})


@app.route("/dashboard")
def dashboard():
    if not session.get("logged_in"):
        return redirect(url_for("home"))
    return render_template("dashboard.html")


@app.route("/api/config")
def api_config():
    if not session.get("logged_in"):
        return jsonify({"ok": False}), 401
    s = load_settings()
    return jsonify({
        "ok": True,
        "bot_user": session.get("bot_user", "") or s.get("bot_user", ""),
        "admins": get_admins(),
        "gc_thread_ids": get_gc_ids(),
    })


@app.route("/api/save_config", methods=["POST"])
def api_save_config():
    if not session.get("logged_in"):
        return jsonify({"ok": False}), 401
    data = request.get_json(force=True)
    s = load_settings()

    bot_user = (data.get("bot_user") or "").strip()
    admins = parse_list(data.get("admins") or "")
    gc_ids = parse_list(data.get("gc_thread_ids") or "")

    s["bot_user"] = bot_user
    s["admins"] = ",".join(admins)
    s["gc_thread_ids"] = ",".join(gc_ids)
    save_settings(s)

    if bot_user:
        session["bot_user"] = bot_user

    return jsonify({"ok": True, "admins": len(admins), "gcs": len(gc_ids)})


@app.route("/api/start", methods=["POST"])
def api_start():
    if not session.get("logged_in"):
        return jsonify({"ok": False}), 401
    return jsonify(start_bot())


@app.route("/api/stop", methods=["POST"])
def api_stop():
    if not session.get("logged_in"):
        return jsonify({"ok": False}), 401
    return jsonify(stop_bot())


@app.route("/api/status")
def api_status():
    if not session.get("logged_in"):
        return jsonify({"ok": False}), 401
    return jsonify({
        "ok": True,
        "running": runtime.running,
        "status": runtime.status_text,
        "stats": get_stats(),
    })


@app.route("/logout")
def logout():
    session.clear()
    return redirect(url_for("home"))


if __name__ == "__main__":
    app.run(host="0.0.0.0", port=int(os.environ.get("PORT", 5000)))