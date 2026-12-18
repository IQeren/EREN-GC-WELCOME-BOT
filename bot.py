import os, time, random, pathlib, logging, threading, re
from datetime import datetime
from instagrapi import Client
from instagrapi.exceptions import LoginRequired, PleaseWaitFewMinutes, ChallengeRequired
import pytz

from config import (
    SESSION_FILE, IST, WELCOME_MSGS, HELLO_MSGS, IGNORE_MSGS,
    LINK_MSGS, FIXED_MESSAGES,
    load_settings, save_settings, get_admins, get_gc_ids, gc_rules_message,
)
from db import (
    init_db, should_welcome, mark_welcomed, bump,
    get_stats, track_user, reset_daily,
)

log = logging.getLogger("eren-bot")
log.setLevel(logging.INFO)
IST_TZ = pytz.timezone(IST)


class BotRuntime:
    def __init__(self):
        self.cli = None
        self.running = False
        self.thread = None
        self.seen_dm = set()
        self.seen_gc = set()
        self.last_daily_reset = None
        self.last_schedule_slot = None
        self.status_text = "stopped"

runtime = BotRuntime()


def _load_session(cli):
    if pathlib.Path(SESSION_FILE).exists():
        try:
            cli.load_settings(SESSION_FILE)
        except Exception:
            pass

def _save_session(cli):
    try:
        cli.dump_settings(SESSION_FILE)
    except Exception:
        pass


def _apply_proxy(cli):
    proxy = os.environ.get("IG_PROXY", "").strip()
    if proxy:
        try:
            cli.set_proxy(proxy)
            log.info(f"proxy applied: {proxy.split('@')[-1]}")
        except Exception as e:
            log.warning(f"proxy set fail: {e}")


def _validate_session_format(sid: str):
    """Basic sanity check — numeric id + encoded colon."""
    if not sid or len(sid) < 30:
        return "session_id bahut chhota hai — poora cookie value copy karo"
    if "%3A" not in sid and ":" not in sid:
        return "session_id me %3A (encoded colon) missing hai — galat field copy kiya hoga"
    if not sid[0].isdigit():
        return "session_id numeric user id se start hona chahiye (e.g. 123456789%3A...)"
    return None


def login(username: str, password: str, session_id):
    cli = Client()
    cli.delay_range = [2, 5]
    cli.request_timeout = 30
    _apply_proxy(cli)

    try:
        if session_id:
            sid = session_id.strip()

            fmt_err = _validate_session_format(sid)
            if fmt_err:
                return {"ok": False, "error": fmt_err}

            try:
                cli.login_by_sessionid(sid)
            except Exception as se:
                err_low = str(se).lower()
                if "login_required" in err_low or "403" in err_low or "forbidden" in err_low:
                    return {
                        "ok": False,
                        "error": "Instagram ne session reject kiya — (1) sessionid expired hai fresh lo, YA (2) Render IP blocked hai — IG_PROXY env var me residential proxy lagao."
                    }
                if "challenge" in err_low:
                    return {
                        "ok": False,
                        "error": "challenge_required — phone pe verify karo, phir fresh sessionid lo"
                    }
                return {"ok": False, "error": f"session login fail: {str(se)[:150]}"}

            # verify session actually works
            try:
                cli.get_timeline_feed()
            except PleaseWaitFewMinutes:
                pass  # rate limit — session theek hai, ignore
            except LoginRequired:
                return {
                    "ok": False,
                    "error": "sessionid accepted but timeline call ne login_required diya — session dead hai, fresh lo"
                }
            except Exception as ve:
                log.warning(f"timeline verify warn: {ve}")
                # don't hard fail — some accounts just fail timeline

            _save_session(cli)
            runtime.cli = cli
            return {"ok": True, "user": cli.username, "uid": str(cli.user_id)}

        if pathlib.Path(SESSION_FILE).exists():
            _load_session(cli)
            if getattr(cli, "user_id", None):
                runtime.cli = cli
                return {"ok": True, "user": cli.username, "uid": str(cli.user_id)}

        if username and password:
            cli.login(username, password)
            _save_session(cli)
            runtime.cli = cli
            return {"ok": True, "user": cli.username, "uid": str(cli.user_id)}

        return {"ok": False, "error": "session_id ya username+password do"}

    except ChallengeRequired:
        return {"ok": False, "error": "challenge_required — phone pe verify karo, phir naya sessionid lo"}
    except PleaseWaitFewMinutes:
        return {"ok": False, "error": "rate limited — 10-15 min baad try karo"}
    except Exception as e:
        return {"ok": False, "error": str(e)[:200]}


def _pick(lst):
    return random.choice(lst)

def _extract_uid(m):
    return str(getattr(m, "user_id", None) or getattr(m, "pk", "") or "")

def _extract_username(m):
    return getattr(m, "username", None) or ""

def _is_gc_link(text: str) -> bool:
    if not text:
        return False
    return bool(re.search(
        r"(chat\.whatsapp\.com|instagram\.com/j|ig\.me|t\.me|discord\.gg)",
        text, re.I
    ))


def _send_dm(cli, user_id: str, text: str):
    try:
        cli.direct_send(text, [int(user_id)])
    except Exception as e:
        log.warning(f"DM send fail {user_id}: {e}")
    time.sleep(random.uniform(1.5, 3.0))

def _send_gc(cli, thread_id: str, text: str):
    try:
        cli.direct_send(text, thread_ids=[thread_id])
    except Exception as e:
        log.warning(f"GC send fail {thread_id}: {e}")
    time.sleep(random.uniform(1.5, 3.0))


def _process_dm(cli):
    try:
        threads = cli.direct_threads(amount=10, selected_filter="unread")
    except PleaseWaitFewMinutes:
        return
    except Exception as e:
        log.warning(f"dm poll: {e}")
        return

    now = int(time.time())
    admins = get_admins()
    gc_ids = get_gc_ids()

    for th in threads:
        for m in th.messages:
            mid = str(m.id)
            if mid in runtime.seen_dm:
                continue
            runtime.seen_dm.add(mid)
            if str(m.user_id) == str(cli.user_id):
                continue

            bump("total_message")
            uid = _extract_uid(m)
            uname = _extract_username(m)
            if uid:
                track_user(uid, now)

            text = (m.text or "").strip()
            low = text.lower()

            if uid and should_welcome(uid, now):
                msg = _pick(WELCOME_MSGS).format(u=uname or uid)
                _send_dm(cli, uid, msg)
                mark_welcomed(uid, now)
                bump("total_welcome")

            if low == "hello bot":
                _send_dm(cli, uid, _pick(HELLO_MSGS))
            elif low == "ignore":
                _send_dm(cli, uid, _pick(IGNORE_MSGS))
            elif low == "i'm new here":
                _send_dm(cli, uid, gc_rules_message())

            elif low.startswith("/send_gc"):
                if uname not in admins:
                    _send_dm(cli, uid, "admin only 👀")
                    continue
                rest = text[len("/send_gc"):].strip()
                if not rest:
                    continue
                parts = rest.split(" ", 1)
                if len(parts) == 2 and parts[0] in gc_ids:
                    _send_gc(cli, parts[0], parts[1])
                else:
                    for gid in gc_ids:
                        _send_gc(cli, gid, rest)

            elif low == "/status":
                if uname in admins:
                    s = get_stats()
                    _send_dm(
                        cli, uid,
                        f"📊 STATUS\nwelcome: {s['total_welcome']}\n"
                        f"messages: {s['total_message']}\n"
                        f"today: {s['total_user_today']}\n"
                        f"all_users: {s['total_user_all']}\n"
                        f"gc_count: {len(gc_ids)}"
                    )

            elif low == "/total_admin":
                _send_dm(cli, uid, "ADMINS -\n" + "\n".join("@" + a for a in admins))


def _process_gc(cli):
    gc_ids = get_gc_ids()
    if not gc_ids:
        return

    now = int(time.time())
    rules_text = None

    for gid in gc_ids:
        try:
            th = cli.direct_thread(gid)
        except PleaseWaitFewMinutes:
            continue
        except Exception as e:
            log.warning(f"gc fetch {gid}: {e}")
            continue

        for m in th.messages:
            mid = f"{gid}:{m.id}"
            if mid in runtime.seen_gc:
                continue
            runtime.seen_gc.add(mid)
            if str(m.user_id) == str(cli.user_id):
                continue

            bump("total_message")
            uid = _extract_uid(m)
            uname = _extract_username(m)
            if uid:
                track_user(uid, now)

            text = (m.text or "").strip()
            low = text.lower()

            if _is_gc_link(text):
                _send_gc(cli, gid, _pick(LINK_MSGS))
                continue

            if low == "hello bot":
                _send_gc(cli, gid, _pick(HELLO_MSGS))
            elif low == "ignore":
                _send_gc(cli, gid, _pick(IGNORE_MSGS))
            elif low == "i'm new here":
                if rules_text is None:
                    rules_text = gc_rules_message()
                _send_gc(cli, gid, rules_text)


def _scheduler_tick(cli):
    now = datetime.now(IST_TZ)
    hm = now.strftime("%H:%M")
    today = now.strftime("%Y-%m-%d")

    if runtime.last_daily_reset != today and hm == "00:00":
        reset_daily()
        runtime.last_daily_reset = today

    if hm in FIXED_MESSAGES:
        slot = f"{today} {hm}"
        if runtime.last_schedule_slot != slot:
            runtime.last_schedule_slot = slot
            gc_ids = get_gc_ids()
            msg = _pick(FIXED_MESSAGES[hm])
            for gid in gc_ids:
                _send_gc(cli, gid, msg)


def _loop():
    init_db()
    while runtime.running:
        cli = runtime.cli
        if not cli:
            time.sleep(3)
            continue
        try:
            _process_dm(cli)
            _process_gc(cli)
            _scheduler_tick(cli)
        except LoginRequired:
            runtime.status_text = "login_required"
            time.sleep(30)
            continue
        except Exception as e:
            log.warning(f"loop err: {e}")
        time.sleep(random.uniform(10, 15))


def start_bot():
    if runtime.running:
        return {"ok": True, "already": True}
    if not runtime.cli:
        return {"ok": False, "error": "not_logged_in"}
    runtime.running = True
    runtime.status_text = "running"
    runtime.thread = threading.Thread(target=_loop, daemon=True)
    runtime.thread.start()
    return {"ok": True}


def stop_bot():
    runtime.running = False
    runtime.status_text = "stopped"
    return {"ok": True}