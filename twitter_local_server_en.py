#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Local Twitter server to revive the Twitter 5.75.0 (2015) on the same phone via Termux.
- Python standard library only (without pip).
- It runs by default on 127.0.0.1:8765 and never connects to any external server.
- Accounts are local: the first login with any local username/password creates the account.
  ⚠️ Do not use your real account password for any service.
- Storage SQLite next to this file, and anonymous requests are logged in unknown_requests.log
Running:  python twitter_local_server_en.py [--host 127.0.0.1] [--port 8765]
Server version: v25 (appears in the startup banner and the /health; if you don't see v25 then you are
running an old file or an old server still bound to the port 8765).
From v5: No seed/welcome accounts at all; and on first run against an old database
the four seed accounts and all their traces are deleted automatically, fully preserving
the user's account and content.
From v6: One automatic backup (twitter75-backup.zip) next to the server
file, containing everything (accounts/tweets/media/messages/lists/settings),
and an English admin panel in the browser at http://127.0.0.1:8765/admin (verification,
ban/unban, editing, deletion, backup/restore). Resetting the admin
password: python twitter_local_server_en.py --reset-admin-password
From v7: Implementing the actual login flow /auth/1/xauth_password.json (the empty generic response
was interpreted as a "verify your identity" request and then failed access_token with401),
and deleting all accounts from the admin panel with double confirmation.
From v8: Comprehensive compatibility with the app local3 — saving account settings and actually changing the
username, pinning a tweet, relationships/subscription lists/messages with media
and deleting conversations, GIF intact, and local help/privacy pages for the links.
From v9: Closing the "verify your identity" path for good with app local4 — an explicit login
response with no challenge fields at all, and turning off the switches login_challenge/two_factor in
help/settings, and a working local page for any old challenge link instead of a blank page.
From v10: Fixing tweet display and search hanging — reading the rich timeline's actual
cursors up_cursor/down_cursor (NEWER/OLDER/GAP) instead of returning the latest page
always, and collecting nested retweet/quote authors into a map users, and a response
trends/plus in the format of the trend units {modules,metadata} that the client
parser expects instead of the rich timeline format that was hanging the search screen.
From v11: entity_id in every timeline entry andid=0 for trends with rank.
From v12: token OAuth unknown/revoked does not silently pass as a guest in read requests;
it responds 401 with the code 89 (the only code that actually makes the client log out
at verify_credentials), and a log Termux shows the token status anduser_id without
the token value. Pairs with app local6 which cleans up the session once.
From v13: Expanded admin features — setting a post's likes/retweets and displayed
follower counts (an admin base + real interaction), editing/pinning/posting as an
account and scheduling, changing username/email from the panel, general posting settings (closing
registration/blocking posts or media/maintenance mode/length limit/banned words), tweet search
and broader statistics and an admin action log.
From v14: «Exactly like the original» — The hidden-feature activation added by v13
in config response /help/settings (no hearts/Moments/avatar picker and no hidden
feature of ours; stars as in the original), and only disabling what connects
externally or breaks local operation remains (documented at each switch group below).
All admin features v13 and user data remain exactly as they are, unchanged.
From v15: Completing the explicit disabling of hidden features in config — all activation
switches local8/v13 are sent False under their literal names, and the values of the Moments experience/
avatar picker "unassigned", because fetching config on the client is throttled to once an hour
(feature_timestamp_) so a cache remained v13 visible despite v14. Pairs with app
4040013 which clears the switch cache once and enforces the original in code.
From v16: Two run modes from the same code — local Termux exactly as it is, and a hosting
mode WSGI permanent (PythonAnywhere/alwaysdata the free one) via application
in this file andserver/wsgi.py. In hosting mode: registration is closed
by default, and admin is only opened with a password TW_ADMIN_PASSWORD strong
(12+ characters) or an existing hash, and rate, request-size and space limits, and a secure cookie.
From v17: A safe public endpoint GET /server-info for the servers screen in the app
(name/description/version/account and tweet counts/registration and maintenance status
only, with no paths, emails or admin data and no tracking of who's online).
The name and description come from the admin settings, and the environment variables TW_SERVER_NAME and
TW_SERVER_DESCRIPTION if set, take precedence over the admin settings. And audit fixes:
message conversation privacy (participants only), media upload and attachment
for the logged-in owner only, literal search with no LIKE wildcard characters, no duplicate
retweets and no fake success for deletion/retweeting without permission, and an account with no saved
password cannot be opened with any password (it is reset from admin).
From v18: /server-info carries an explicit app fingerprint (app=twitter75-local
andapi=1) so the servers screen in the app can verify 4040015 that the URL is
actually a local Twitter server, not any site that responds 200, andHEAD on /health
and/server-info with no body. The rest of the behavior and security is as in v17 exactly.
From v19: media/avatar/banner URLs follow the actual request host (local,
Cloudflare tunnel, or hosting), chunked uploads validate segments/size/type,
video streams with Range/206 without locking the server.
From v20: photo/video publishing audit — bigger upload segments and gallery
video import in the client config, INIT/FINALIZE/STATUS semantics, visible
errors instead of silently dropping attached media, backup no longer blocks
requests, HEIC/MOV/WebP/EXIF handling, admin registration checkbox shows the
real state, list/DM/report fixes. Pairs with app 4040017.
From v21: media display fix — the client appends size suffixes
(:thumb/:small/:medium/:large/:orig) to media URLs; v20 did not match
them and returned an empty response (logged as "?"), so photos never
displayed. Suffixes are now accepted for media/avatar/banner and
unknown media paths return a real 404.
From v22: the pic.local media link no longer appears in post text.
Media entities carry an empty display_url and zero-length indices at
the end of the text, so the client renders only the user's own text
while the photo still displays from media_url. Existing tweets with
the glued link are cleaned on read.
From v24: full audit fixes - protected accounts and follow requests,
blocks/mutes/DM permissions enforced, quote-from-app and URL entities,
home social filter, DM groups and correct DM/activity envelopes, private
lists, search operators and pagination, profile banner/background/birthdate,
avatar _normal URLs, account settings email/password, admin hardening.
Data-compatible migrations only; no data is deleted. App stays 4040018.
From v23: tweet-detail crash fix. The v22 empty display_url with
indices [n,n] crashed the detail screen accessibility helper (fq:
line-finding loop runs past the last line when start == text length),
so entering a photo post exited the app. Media now uses the stock
shape: text ends with the https://pic.local/<id> token, indices point
at it, display_url is pic.local/<id>; the client's own strip logic
removes it from both timeline and detail display, so the link stays
invisible. conversation/show returns the reply array its parser
expects; related/retweets fallbacks return correct types.
"""
SERVER_VERSION = "v25"
import argparse, hashlib, hmac, html, io, json, os, re, secrets, shutil
import sqlite3, struct, sys, threading, time, zipfile, zlib
from contextvars import ContextVar
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote_plus, quote as _urlquote

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
def _data_dir():
    """A safe place for data: if the server is in shared storage (Download) thenSQLite
    there cannot be trusted (FUSE/locks), so we save in the home Termux folder automatically."""
    env = os.environ.get("TW_LOCAL_DATA_DIR")
    if env:
        return env
    if BASE_DIR.startswith(("/storage/emulated", "/sdcard", "/storage/self")):
        return os.path.join(os.path.expanduser("~"), ".twitter75-local")
    return BASE_DIR
DATA_DIR = _data_dir()
try:
    os.makedirs(DATA_DIR, exist_ok=True)
    _probe = os.path.join(DATA_DIR, ".write_probe")
    with open(_probe, "w") as _f:
        _f.write("ok")
    os.remove(_probe)
except Exception:
    DATA_DIR = os.path.join(os.path.expanduser("~"), ".twitter75-local")
    try:
        os.makedirs(DATA_DIR, exist_ok=True)
    except Exception:
        DATA_DIR = "/tmp/twitter75-local"
        os.makedirs(DATA_DIR, exist_ok=True)
DB_PATH = os.path.join(DATA_DIR, "twitter_local.db")
LOG_PATH = os.path.join(DATA_DIR, "unknown_requests.log")
# v6: One backup next to the server file itself (even if it is in
# Download) so the user can copy it. Writing one zip file, sequentially and atomically
# safe on shared storage, unlike SQLite the live one with its locks, so the database remains
# working in the DATA_DIR trusted place, and the backup is an updated mirror after every change.
BACKUP_PATH = os.path.join(BASE_DIR, "twitter75-backup.zip")
LOCK = threading.RLock()
ADMIN_SESSIONS = {}  # token -> {"exp": ts, "csrf": str} (memory only)
_backup_timer = [None]
HOST_LABEL = "127.0.0.1:8765"  # updated at startup to build image URLs
# ---- v16: Permanent hosting mode (WSGI) ----
HOSTED = os.environ.get("TW_HOSTED", "").strip().lower() in ("1", "true", "yes", "on")
PUBLIC_BASE = os.environ.get("TW_PUBLIC_BASE_URL", "").rstrip("/")
MAX_BODY = int(os.environ.get("TW_MAX_BODY_MB", "32" if HOSTED else "32")) * 1024 * 1024
MAX_STORAGE = int(os.environ.get("TW_MAX_STORAGE_MB", "400")) * 1024 * 1024
_RATE = {}
_RATE_LOCK = threading.Lock()
_REQUEST_BASE = ContextVar("twitter75_request_base", default="")
def _valid_host_label(host):
    host = (host or "").strip().split(",")[0].strip().lower().rstrip(".")
    if not host or len(host) > 253 or any(ch in host for ch in " /\\@#?[]"):
        return ""
    if host.startswith("["):
        return ""
    name, colon, port = host.rpartition(":")
    if colon:
        if not port.isdigit() or not (1 <= int(port) <= 65535):
            return ""
    else:
        name = host
    if name in ("twitter.com", "x.com") or name.endswith((".twitter.com", ".x.com")):
        return ""
    if not re.fullmatch(r"[a-z0-9.-]+", name) or ".." in name or name.startswith((".", "-")):
        return ""
    return host
def _request_public_base(headers, client_ip="", scheme="http"):
    # Explicit configuration always wins. Otherwise use the actual
    # request host so media/avatar/banner/trend URLs work identically
    # on 127.0.0.1, a Cloudflare quick tunnel, and hosted WSGI.
    # Forwarded headers are trusted only in hosted mode, from a local
    # tunnel process, or when the operator explicitly enables them;
    # the resulting URL is generated per response and never stored.
    if PUBLIC_BASE:
        return PUBLIC_BASE
    trust_proxy = HOSTED or client_ip in ("127.0.0.1", "::1") or os.environ.get("TW_TRUST_PROXY", "").strip().lower() in ("1", "true", "yes", "on")
    host = ""
    proto = (scheme or "http").lower()
    if trust_proxy:
        host = _valid_host_label(headers.get("X-Forwarded-Host") or "")
        forwarded_proto = (headers.get("X-Forwarded-Proto") or "").split(",")[0].strip().lower()
        if forwarded_proto in ("http", "https"):
            proto = forwarded_proto
    if not host:
        host = _valid_host_label(headers.get("Host") or "")
    if proto not in ("http", "https"):
        proto = "http"
    if host:
        return "%s://%s" % (proto, host)
    return "http://" + HOST_LABEL
def public_base():
    return _REQUEST_BASE.get() or PUBLIC_BASE or ("http://" + HOST_LABEL)
def admin_env_password():
    pw = os.environ.get("TW_ADMIN_PASSWORD", "")
    return pw if len(pw) >= 12 else ""
def registration_open(c):
    v = get_setting(c, "registration_open")
    if v is not None:
        return str(v).strip().lower() in ("1", "true", "yes", "on")
    if os.environ.get("TW_REGISTRATION_OPEN"):
        return os.environ["TW_REGISTRATION_OPEN"].strip().lower() in ("1", "true", "yes", "on")
    return not HOSTED  # on the internet: closed until the server owner opens it

DEFAULT_SERVER_NAME = "Local Twitter server"
DEFAULT_SERVER_DESCRIPTION = ("A server for the Twitter app 5.75 — Accounts and tweets "
                              "are stored on this server only.")
def clean_server_text(v, limit):
    # One clean line: no control characters/newlines, with an explicit length limit
    v = re.sub(r"[\x00-\x1f\x7f]+", " ", str(v or ""))
    return re.sub(r"\s+", " ", v).strip()[:limit]
def server_identity(c):
    """(name, description) shown in /server-info.
    Priority: the environment variables TW_SERVER_NAME/TW_SERVER_DESCRIPTION
    (if they are non-empty), then the two admin settings server_name/server_description
    then the Arabic default. Each value is cleaned and trimmed to (80/300 characters)."""
    name = (clean_server_text(os.environ.get("TW_SERVER_NAME"), 80)
            or clean_server_text(get_setting(c, "server_name"), 80)
            or DEFAULT_SERVER_NAME)
    desc = (clean_server_text(os.environ.get("TW_SERVER_DESCRIPTION"), 300)
            or clean_server_text(get_setting(c, "server_description"), 300)
            or DEFAULT_SERVER_DESCRIPTION)
    return name, desc
def server_info_obj(c):
    """response GET /server-info public: display information only for the servers screen.
    No file paths, emails, or any admin/session data, and no count of
    "online now" because the server does not track presence at all (sessions do not
    expire, so counting them would be a misleading number). registration_open is the actual
    state: closed during maintenance even if the registration switch is on."""
    name, desc = server_identity(c)
    maintenance = cfg_bool(c, "maintenance_mode", False)
    return {
        "app": "twitter75-local",
        "api": 1,
        "name": name,
        "description": desc,
        "version": SERVER_VERSION,
        "users": c.execute("SELECT COUNT(*) FROM users").fetchone()[0],
        "tweets": c.execute("SELECT COUNT(*) FROM tweets").fetchone()[0],
        "registration_open": bool(registration_open(c) and not maintenance),
        "maintenance": bool(maintenance),
    }
def like_contains(q):
    """pattern LIKE literal: the two characters % and_ and the backslash in the search
    text are ordinary characters, not wildcards. Used with ESCAPE in the query. Without it, searching «%» would return
    all tweets, and searching «_» would match any character (and usernames containing _ in the first place)."""
    return "%" + (q or "").replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
_DATA_BYTES_CACHE = [0, 0]
def data_dir_bytes():
    if time.time() - _DATA_BYTES_CACHE[0] < 30:
        return _DATA_BYTES_CACHE[1]
    total = 0
    for root, _dirs, files in os.walk(DATA_DIR):
        for fn in files:
            try: total += os.path.getsize(os.path.join(root, fn))
            except OSError: pass
    _DATA_BYTES_CACHE[0] = time.time(); _DATA_BYTES_CACHE[1] = total
    return total

MONTHS = ["Jan","Feb","Mar","Apr","May","Jun","Jul","Aug","Sep","Oct","Nov","Dec"]
DAYS = ["Mon","Tue","Wed","Thu","Fri","Sat","Sun"]

def tw_date(ts):
    d = datetime.fromtimestamp(ts, timezone.utc)
    return "%s %s %02d %02d:%02d:%02d +0000 %d" % (
        DAYS[d.weekday()], MONTHS[d.month-1], d.day, d.hour, d.minute, d.second, d.year)

def db():
    c = sqlite3.connect(DB_PATH)
    c.row_factory = sqlite3.Row
    return c

def init_db():
    with LOCK, db() as c:
        c.executescript("""
        CREATE TABLE IF NOT EXISTS users(
          id INTEGER PRIMARY KEY, screen_name TEXT UNIQUE COLLATE NOCASE,
          name TEXT, description TEXT DEFAULT '', location TEXT DEFAULT '',
          pw_hash TEXT DEFAULT '', created_at INTEGER, verified INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS tweets(
          id INTEGER PRIMARY KEY, user_id INTEGER, text TEXT, created_at INTEGER,
          in_reply_to_status_id INTEGER DEFAULT 0, in_reply_to_user_id INTEGER DEFAULT 0,
          retweet_of INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS favorites(user_id INTEGER, tweet_id INTEGER,
          PRIMARY KEY(user_id,tweet_id));
        CREATE TABLE IF NOT EXISTS follows(follower_id INTEGER, followee_id INTEGER,
          PRIMARY KEY(follower_id,followee_id));
        CREATE TABLE IF NOT EXISTS sessions(token TEXT PRIMARY KEY, user_id INTEGER);
        CREATE TABLE IF NOT EXISTS counters(k TEXT PRIMARY KEY, v INTEGER);
        CREATE TABLE IF NOT EXISTS settings(k TEXT PRIMARY KEY, v TEXT);
        CREATE TABLE IF NOT EXISTS dms(
          id INTEGER PRIMARY KEY, sender_id INTEGER, recipient_id INTEGER,
          text TEXT, created_at INTEGER);
        CREATE TABLE IF NOT EXISTS lists(
          id INTEGER PRIMARY KEY, owner_id INTEGER, name TEXT, description TEXT DEFAULT '',
          mode TEXT DEFAULT 'public', created_at INTEGER);
        CREATE TABLE IF NOT EXISTS list_members(list_id INTEGER, user_id INTEGER,
          PRIMARY KEY(list_id,user_id));
        CREATE TABLE IF NOT EXISTS blocks(user_id INTEGER, target_id INTEGER,
          PRIMARY KEY(user_id,target_id));
        CREATE TABLE IF NOT EXISTS mutes(user_id INTEGER, target_id INTEGER,
          PRIMARY KEY(user_id,target_id));
        CREATE TABLE IF NOT EXISTS saved_searches(
          id INTEGER PRIMARY KEY, user_id INTEGER, query TEXT, created_at INTEGER);
        CREATE TABLE IF NOT EXISTS list_subscribers(list_id INTEGER, user_id INTEGER,
          PRIMARY KEY(list_id,user_id));
        CREATE TABLE IF NOT EXISTS scheduled_tweets(
          id INTEGER PRIMARY KEY, user_id INTEGER, text TEXT DEFAULT '',
          media_ids TEXT DEFAULT '', publish_at INTEGER, created_at INTEGER);
        CREATE TABLE IF NOT EXISTS admin_log(
          id INTEGER PRIMARY KEY, ts INTEGER, action TEXT, detail TEXT DEFAULT '');
        CREATE TABLE IF NOT EXISTS media(
          id INTEGER PRIMARY KEY, owner_id INTEGER DEFAULT 0, type TEXT DEFAULT 'photo',
          content_type TEXT DEFAULT 'image/jpeg', ext TEXT DEFAULT 'jpg',
          size INTEGER DEFAULT 0, w INTEGER DEFAULT 0, h INTEGER DEFAULT 0,
          duration_ms INTEGER DEFAULT 0, created_at INTEGER DEFAULT 0,
          finalized INTEGER DEFAULT 0);
        """)
        # Migration of old databases: email/phone/media columns
        ucols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
        if "email" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN email TEXT DEFAULT ''")
        if "phone" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN phone TEXT DEFAULT ''")
        if "url" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN url TEXT DEFAULT ''")
        if "avatar_ver" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN avatar_ver INTEGER DEFAULT 0")
        if "banner_ver" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN banner_ver INTEGER DEFAULT 0")
        if "banned" not in ucols:
            c.execute("ALTER TABLE users ADD COLUMN banned INTEGER DEFAULT 0")
        # v8: Real account settings the client sends in account/settings
        for col, ddl in (
            ("protected", "INTEGER DEFAULT 0"), ("geo_enabled", "INTEGER DEFAULT 0"),
            ("discoverable_by_email", "INTEGER DEFAULT 0"),
            ("discoverable_by_mobile_phone", "INTEGER DEFAULT 0"),
            ("display_sensitive_media", "INTEGER DEFAULT 1"),
            ("email_follow_enabled", "INTEGER DEFAULT 0"),
            ("allow_ads_personalization", "INTEGER DEFAULT 0"),
            ("sleep_time_enabled", "INTEGER DEFAULT 0"),
            ("start_sleep_time", "TEXT DEFAULT ''"), ("end_sleep_time", "TEXT DEFAULT ''"),
            ("language", "TEXT DEFAULT 'ar'"), ("allow_media_tagging", "TEXT DEFAULT 'all'"),
            ("allow_dms_from", "TEXT DEFAULT 'following'"),
            ("trend_location_woeid", "INTEGER DEFAULT 1"),
            ("personalized_trends", "INTEGER DEFAULT 0"),
            ("pinned_tweet_id", "INTEGER DEFAULT 0"), ("birthdate", "TEXT DEFAULT ''")):
            if col not in ucols:
                c.execute("ALTER TABLE users ADD COLUMN %s %s" % (col, ddl))
        # v13: Displayed counts set by the admin (a base added to real engagement)
        for col, ddl in (("ban_until", "INTEGER DEFAULT 0"),
                         ("ban_reason", "TEXT DEFAULT ''"),
                         ("restrict_until", "INTEGER DEFAULT 0"),
                         ("media_restrict_until", "INTEGER DEFAULT 0"),
                         ("restrict_reason", "TEXT DEFAULT ''")):
            if col not in ucols:
                c.execute("ALTER TABLE users ADD COLUMN %s %s" % (col, ddl))
        for col in ("admin_followers_base", "admin_following_base"):
            if col not in ucols:
                c.execute("ALTER TABLE users ADD COLUMN %s INTEGER DEFAULT 0" % col)
        tcols = [r[1] for r in c.execute("PRAGMA table_info(tweets)")]
        for col in ("admin_fav_base", "admin_rt_base"):
            if col not in tcols:
                c.execute("ALTER TABLE tweets ADD COLUMN %s INTEGER DEFAULT 0" % col)
        if "media_ids" not in tcols:
            c.execute("ALTER TABLE tweets ADD COLUMN media_ids TEXT DEFAULT ''")
        if "quoted_status_id" not in tcols:
            c.execute("ALTER TABLE tweets ADD COLUMN quoted_status_id INTEGER DEFAULT 0")
        dcols = [r[1] for r in c.execute("PRAGMA table_info(dms)")]
        if "media_ids" not in dcols:
            c.execute("ALTER TABLE dms ADD COLUMN media_ids TEXT DEFAULT ''")
        mcols = [r[1] for r in c.execute("PRAGMA table_info(media)")]
        if "alt_text" not in mcols:
            c.execute("ALTER TABLE media ADD COLUMN alt_text TEXT DEFAULT ''")
        fcols = [r[1] for r in c.execute("PRAGMA table_info(follows)")]
        for col in ("want_retweets", "notifications"):
            if col not in fcols:
                c.execute("ALTER TABLE follows ADD COLUMN %s INTEGER DEFAULT %d"
                          % (col, 1 if col == "want_retweets" else 0))
        # v5: Never a seed. On an old database, the seed accounts are deleted
        # all four of them, along with their traces, once (idempotent) without touching the user's account.
        # v24: additive migrations only (no data loss). New tables/columns
        # for follow requests, DM groups/hidden state, username history,
        # activity read position; extra profile/tweet/dm/list columns.
        c.executescript("""
        CREATE TABLE IF NOT EXISTS follow_requests(
          requester_id INTEGER, target_id INTEGER, created_at INTEGER DEFAULT 0,
          PRIMARY KEY(requester_id,target_id));
        CREATE TABLE IF NOT EXISTS dm_conversations(
          id TEXT PRIMARY KEY, name TEXT DEFAULT '', created_by INTEGER DEFAULT 0,
          created_at INTEGER DEFAULT 0, sort_ts INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS dm_participants(
          conv_id TEXT, user_id INTEGER, notifications_disabled INTEGER DEFAULT 0,
          last_read_event_id INTEGER DEFAULT 0, PRIMARY KEY(conv_id,user_id));
        CREATE TABLE IF NOT EXISTS dm_hidden(
          user_id INTEGER, conv_id TEXT, PRIMARY KEY(user_id,conv_id));
        CREATE TABLE IF NOT EXISTS dm_hidden_msgs(
          user_id INTEGER, dm_id INTEGER, PRIMARY KEY(user_id,dm_id));
        CREATE TABLE IF NOT EXISTS username_history(
          old_name TEXT COLLATE NOCASE, user_id INTEGER, changed_at INTEGER DEFAULT 0);
        CREATE TABLE IF NOT EXISTS activity_read(
          user_id INTEGER PRIMARY KEY, pos INTEGER DEFAULT 0, ts INTEGER DEFAULT 0);
        """)
        ucols = [r[1] for r in c.execute("PRAGMA table_info(users)")]
        for col, ddl in (("banner_removed", "INTEGER DEFAULT 0"),
                         ("bg_ver", "INTEGER DEFAULT 0"),
                         ("bg_use", "INTEGER DEFAULT 0"),
                         ("birthdate_visibility", "TEXT DEFAULT 'public'"),
                         ("birthdate_year_visibility", "TEXT DEFAULT 'public'"),
                         ("location_place_id", "TEXT DEFAULT ''"),
                         ("profile_location", "TEXT DEFAULT ''"),
                         ("time_zone_name", "TEXT DEFAULT ''"),
                         ("notif_settings", "TEXT DEFAULT ''"),
                         ("graph_optout", "TEXT DEFAULT ''"),
                         ("dm_last_seen", "INTEGER DEFAULT 0")):
            if col not in ucols:
                c.execute("ALTER TABLE users ADD COLUMN %s %s" % (col, ddl))
        tcols = [r[1] for r in c.execute("PRAGMA table_info(tweets)")]
        for col, ddl in (("possibly_sensitive", "INTEGER DEFAULT 0"),
                         ("geo_lat", "REAL DEFAULT 0"), ("geo_long", "REAL DEFAULT 0"),
                         ("place_id", "TEXT DEFAULT ''"), ("place_name", "TEXT DEFAULT ''"),
                         ("lang", "TEXT DEFAULT ''"), ("media_tags", "TEXT DEFAULT ''")):
            if col not in tcols:
                c.execute("ALTER TABLE tweets ADD COLUMN %s %s" % (col, ddl))
        dcols = [r[1] for r in c.execute("PRAGMA table_info(dms)")]
        for col, ddl in (("conversation_id", "TEXT DEFAULT ''"),
                         ("attachment_tweet_id", "INTEGER DEFAULT 0"),
                         ("request_id", "TEXT DEFAULT ''")):
            if col not in dcols:
                c.execute("ALTER TABLE dms ADD COLUMN %s %s" % (col, ddl))
        lcols = [r[1] for r in c.execute("PRAGMA table_info(lists)")]
        if "slug" not in lcols:
            c.execute("ALTER TABLE lists ADD COLUMN slug TEXT DEFAULT ''")
        scols = [r[1] for r in c.execute("PRAGMA table_info(saved_searches)")]
        if "position" not in scols:
            c.execute("ALTER TABLE saved_searches ADD COLUMN position INTEGER DEFAULT 0")
        fcols2 = [r[1] for r in c.execute("PRAGMA table_info(favorites)")]
        if "created_at" not in fcols2:
            c.execute("ALTER TABLE favorites ADD COLUMN created_at INTEGER DEFAULT 0")
            c.execute("UPDATE favorites SET created_at=COALESCE("
                      "(SELECT created_at FROM tweets WHERE tweets.id=favorites.tweet_id),0)")
        # backfill list slugs (derived, unique per owner) without touching names
        for _lid, _oid, _name in c.execute(
                "SELECT id,owner_id,name FROM lists WHERE COALESCE(slug,'')=''").fetchall():
            _base = slugify(_name) or ("list-%d" % _lid)
            _slug, _i = _base, 2
            while c.execute("SELECT 1 FROM lists WHERE owner_id=? AND slug=? AND id<>?",
                            (_oid, _slug, _lid)).fetchone():
                _slug = "%s-%d" % (_base, _i); _i += 1
            c.execute("UPDATE lists SET slug=? WHERE id=?", (_slug, _lid))
        if get_setting(c, "max_tweet_len") is None and \
                c.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
            # stock 140 default for new installs; existing DBs keep their
            # current (possibly unlimited/admin-set) behavior untouched
            set_setting(c, "max_tweet_len", 140)
        remove_seed_accounts(c)

# The seed accounts that used to be planted in v1–v4 only, for deletion/cleanup purposes.
# The definition is strict: the sameID and the same username and with no password (pw_hash
# empty), so that no real account the user created is deleted even if the name is similar
# (User accounts start from ID 2001 and always have a password).
SEED_ACCOUNTS = [
    (1001, "local_welcome"),
    (1002, "termux_ar"),
    (1003, "old_twitter"),
    (1004, "dev_local"),
]

def next_id(c, key, start):
    row = c.execute("SELECT v FROM counters WHERE k=?", (key,)).fetchone()
    v = (row[0] + 1) if row else start
    c.execute("INSERT OR REPLACE INTO counters(k,v) VALUES(?,?)", (key, v))
    return v

def remove_seed_accounts(c):
    """Deleting the four seed accounts and all their traces from an existing database.

    The user's account and content are preserved in full: their tweets (even their replies to a seed
    tweet remain, with the reply reference zeroed), their media, lists, and messages to non-seed accounts.
    Only these are deleted: the seed accounts, their tweets, the user's retweets of them, their favorites
    of them, follows from/to them, messages from/to them, their list memberships and their lists,
    blocks/mutes from/to them, their sessions, saved searches, media and image files.
    Counters are computed live from the data in user_obj so they correct themselves automatically after deletion.
    Safe to repeat: if there is no seed, it does nothing."""
    seed_ids = [uid for uid, sn in SEED_ACCOUNTS
                if c.execute("SELECT 1 FROM users WHERE id=? AND screen_name=?"
                             " COLLATE NOCASE AND COALESCE(pw_hash,'')=''",
                             (uid, sn)).fetchone()]
    if not seed_ids:
        return []
    ph = ",".join("?" * len(seed_ids))
    seed_tweets = [r[0] for r in c.execute(
        "SELECT id FROM tweets WHERE user_id IN (%s)" % ph, seed_ids)]
    # A retweet (from any account) of a seed tweet disappears with its original
    rt_tweets = []
    if seed_tweets:
        tph = ",".join("?" * len(seed_tweets))
        rt_tweets = [r[0] for r in c.execute(
            "SELECT id FROM tweets WHERE retweet_of IN (%s)" % tph, seed_tweets)]
    gone_tweets = seed_tweets + rt_tweets
    if gone_tweets:
        gph = ",".join("?" * len(gone_tweets))
        c.execute("DELETE FROM favorites WHERE tweet_id IN (%s)" % gph, gone_tweets)
        # The user's replies to a deleted tweet remain; only the reference is zeroed
        c.execute("UPDATE tweets SET in_reply_to_status_id=0"
                  " WHERE in_reply_to_status_id IN (%s)" % gph, gone_tweets)
    c.execute("UPDATE tweets SET in_reply_to_user_id=0"
              " WHERE in_reply_to_user_id IN (%s)" % ph, seed_ids)
    c.execute("DELETE FROM favorites WHERE user_id IN (%s)" % ph, seed_ids)
    c.execute("DELETE FROM follows WHERE follower_id IN (%s)"
              " OR followee_id IN (%s)" % (ph, ph), seed_ids + seed_ids)
    c.execute("DELETE FROM sessions WHERE user_id IN (%s)" % ph, seed_ids)
    c.execute("DELETE FROM dms WHERE sender_id IN (%s)"
              " OR recipient_id IN (%s)" % (ph, ph), seed_ids + seed_ids)
    c.execute("DELETE FROM list_members WHERE user_id IN (%s)"
              " OR list_id IN (SELECT id FROM lists WHERE owner_id IN (%s))"
              % (ph, ph), seed_ids + seed_ids)
    c.execute("DELETE FROM lists WHERE owner_id IN (%s)" % ph, seed_ids)
    c.execute("DELETE FROM blocks WHERE user_id IN (%s)"
              " OR target_id IN (%s)" % (ph, ph), seed_ids + seed_ids)
    c.execute("DELETE FROM mutes WHERE user_id IN (%s)"
              " OR target_id IN (%s)" % (ph, ph), seed_ids + seed_ids)
    c.execute("DELETE FROM saved_searches WHERE user_id IN (%s)" % ph, seed_ids)
    # Seed media (it never actually uploaded anything) and its image files, if any
    for (mid, ext) in c.execute("SELECT id,ext FROM media WHERE owner_id IN (%s)"
                                % ph, seed_ids).fetchall():
        for fp in (media_file_path(mid, ext),
                   os.path.join(DATA_DIR, "media_%d.segs" % mid)):
            try:
                if os.path.isdir(fp):
                    for fn in os.listdir(fp):
                        os.remove(os.path.join(fp, fn))
                    os.rmdir(fp)
                elif os.path.exists(fp):
                    os.remove(fp)
            except Exception:
                pass
    c.execute("DELETE FROM media WHERE owner_id IN (%s)" % ph, seed_ids)
    if gone_tweets:
        gph = ",".join("?" * len(gone_tweets))
        c.execute("DELETE FROM tweets WHERE id IN (%s)" % gph, gone_tweets)
    c.execute("DELETE FROM users WHERE id IN (%s)" % ph, seed_ids)
    for uid in seed_ids:
        for kind in ("avatar", "banner"):
            try:
                os.remove(os.path.join(DATA_DIR, "%s_%d.img" % (kind, uid)))
            except Exception:
                pass
    print("🧹 v5: The four seed accounts and their traces were deleted (%s);"
          " your account and content are unchanged." %
          ", ".join("@" + sn for uid, sn in SEED_ACCOUNTS if uid in seed_ids),
          flush=True)
    return seed_ids

# ---------- v6: Backup + Admin ----------
def _data_files():
    out = []
    try:
        for fn in sorted(os.listdir(DATA_DIR)):
            if re.match(r"^(media_\d+\.(jpg|png|gif|mp4|webp|heic|mov|bin|img)|avatar_\d+\.img|banner_\d+\.img)$", fn):
                out.append(fn)
    except Exception:
        pass
    return out

def make_backup_bytes():
    """zip containing the database (a consistent snapshot via sqlite backup API) and all
    media/avatar/cover files + manifest. Called under LOCK."""
    tmp_db = os.path.join(DATA_DIR, ".backup_snapshot.db")
    src = sqlite3.connect(DB_PATH)
    try:
        dst = sqlite3.connect(tmp_db)
        try:
            src.backup(dst)
        finally:
            dst.close()
    finally:
        src.close()
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        z.write(tmp_db, "twitter_local.db")
        for fn in _data_files():
            z.write(os.path.join(DATA_DIR, fn), fn)
        z.writestr("manifest.json", json.dumps({
            "app": "twitter75-local", "server_version": SERVER_VERSION,
            "created_at": int(time.time())}, ensure_ascii=False))
    try:
        os.remove(tmp_db)
    except Exception:
        pass
    return buf.getvalue()

def write_backup_file():
    """Atomic writing of the backup next to the server file. Returns the path or None."""
    try:
        data = make_backup_bytes()
    except Exception as e:
        print("⚠️ The backup failed: %r" % e, flush=True)
        return None
    for target in (BACKUP_PATH, os.path.join(DATA_DIR, "twitter75-backup.zip")):
        try:
            tmp = target + ".tmp"
            with open(tmp, "wb") as f:
                f.write(data)
                f.flush()
                os.fsync(f.fileno())
            os.replace(tmp, target)
            return target
        except Exception:
            continue
    print("⚠️ Could not write the backup next to the server or in the data folder.",
          flush=True)
    return None

_BACKUP_LOCK = threading.Lock()
def schedule_backup():
    """After any change: a backup after two seconds, coalesced if changes keep coming."""
    def run():
        # v20: never hold the global request LOCK while zipping every media
        # file; on a phone that stalled uploads/timeline for the whole backup.
        # The sqlite snapshot API is consistent on its own and media files are
        # replaced atomically, so a private backup lock is enough.
        with _BACKUP_LOCK:
            write_backup_file()
    old = _backup_timer[0]
    if old:
        old.cancel()
    t = threading.Timer(10.0, run)
    t.daemon = True
    _backup_timer[0] = t
    t.start()

def restore_backup_bytes(data):
    """Restoring a backup. Called under LOCK and outside any open connection
    to the current database. Returns (ok, message). The current admin password stays
    as it is so the user is not locked out of their panel after the restore."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        return False, "The file is not a valid backup (zip)."
    names = z.namelist()
    if "twitter_local.db" not in names:
        return False, "The backup does not contain the database."
    for n in names:
        if n.startswith("/") or ".." in n.split("/"):
            return False, "The backup contains unsafe paths."
    tmp_db = os.path.join(DATA_DIR, ".restore_check.db")
    try:
        with open(tmp_db, "wb") as f:
            f.write(z.read("twitter_local.db"))
        chk = sqlite3.connect(tmp_db)
        try:
            ok = chk.execute("PRAGMA integrity_check").fetchone()[0]
            tables = {r[0] for r in chk.execute(
                "SELECT name FROM sqlite_master WHERE type='table'")}
        finally:
            chk.close()
        if ok != "ok" or not {"users", "tweets"} <= tables:
            return False, "The database in the backup is corrupted or is not for this server."
    except Exception as e:
        return False, "Could not check the backup: %s" % e
    # Save the current admin password
    admin_hash = None
    try:
        cur = sqlite3.connect(DB_PATH)
        try:
            row = cur.execute("SELECT v FROM settings WHERE k='admin_pw_hash'").fetchone()
            admin_hash = row[0] if row else None
        except Exception:
            pass
        finally:
            cur.close()
    except Exception:
        pass
    # Replace the media files, then the database
    for fn in _data_files():
        try:
            os.remove(os.path.join(DATA_DIR, fn))
        except Exception:
            pass
    for n in names:
        if re.match(r"^(media_\d+\.\w+|avatar_\d+\.img|banner_\d+\.img)$", n):
            with open(os.path.join(DATA_DIR, n), "wb") as f:
                f.write(z.read(n))
    os.replace(tmp_db, DB_PATH)
    for suffix in ("-wal", "-shm", "-journal"):
        try:
            os.remove(DB_PATH + suffix)
        except Exception:
            pass
    init_db()
    with LOCK, db() as c:
        # v24: restored sessions are never revived; everyone logs in again
        c.execute("DELETE FROM sessions")
    if admin_hash:
        with LOCK, db() as c:
            c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('admin_pw_hash',?)",
                      (admin_hash,))
    return True, "Restore completed successfully."

def get_setting(c, k):
    try:
        row = c.execute("SELECT v FROM settings WHERE k=?", (k,)).fetchone()
        return row[0] if row else None
    except Exception:
        return None

def set_setting(c, k, v):
    c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES(?,?)", (k, str(v)))

def cfg_bool(c, k, default=True):
    v = get_setting(c, k)
    if v is None:
        return default
    return str(v).strip().lower() in ("1", "true", "yes", "on")

def cfg_int(c, k, default=0):
    try:
        return int(get_setting(c, k))
    except Exception:
        return default

def admin_log_add(c, action, detail=""):
    try:
        c.execute("INSERT INTO admin_log(ts,action,detail) VALUES(?,?,?)",
                  (int(time.time()), action, str(detail)[:300]))
        c.execute("DELETE FROM admin_log WHERE id NOT IN"
                  " (SELECT id FROM admin_log ORDER BY id DESC LIMIT 200)")
    except Exception:
        pass

def publish_due_scheduled(c):
    """Publishing due scheduled posts (lazy: on any request). Returns the number published."""
    now = int(time.time())
    rows = c.execute("SELECT * FROM scheduled_tweets WHERE publish_at<=?"
                     " ORDER BY publish_at", (now,)).fetchall()
    n = 0
    for r in rows:
        u = c.execute("SELECT id FROM users WHERE id=? AND COALESCE(banned,0)=0",
                      (r["user_id"],)).fetchone()
        if not u:
            admin_log_add(c, "scheduled_held",
                          "Scheduled tweet %d held: author banned or missing."
                          % r["id"])
            continue
        if u:
            tid = next_id(c, "tweet", 700000000000000001)
            c.execute("INSERT INTO tweets(id,user_id,text,created_at,media_ids)"
                      " VALUES(?,?,?,?,?)",
                      (tid, r["user_id"], r["text"], now, r["media_ids"] or ""))
            n += 1
        c.execute("DELETE FROM scheduled_tweets WHERE id=?", (r["id"],))
    return n

def posting_gate(c, text="", media=False, me=None):
    """General posting settings + Temporary account restriction (admin v13).
    Returns (code,msg,err) or None."""
    now = int(time.time())
    if me is not None:
        ru = me["restrict_until"] if "restrict_until" in me.keys() else 0
        if ru and ru > now:
            return (403, "Posting is temporarily restricted on your account until %s.%s" % (
                time.strftime("%Y-%m-%d %H:%M", time.localtime(ru)),
                (" Reason: " + me["restrict_reason"]) if me["restrict_reason"] else ""), 261)
        mu = me["media_restrict_until"] if "media_restrict_until" in me.keys() else 0
        if media and mu and mu > now:
            return (403, "Media uploading is temporarily restricted on your account until %s.%s" % (
                time.strftime("%Y-%m-%d %H:%M", time.localtime(mu)),
                (" Reason: " + me["restrict_reason"]) if me["restrict_reason"] else ""), 261)
    if cfg_bool(c, "maintenance_mode", False):
        msg = (get_setting(c, "maintenance_msg") or "").strip() or \
            "The local server is temporarily in maintenance mode. Try again later."
        return (403, msg, 261)
    if not cfg_bool(c, "posting_open", True):
        return (403, "Posting is temporarily stopped by the local server administration.", 261)
    if media and HOSTED and data_dir_bytes() > MAX_STORAGE:
        return (507, "The free hosting space is almost full; delete old media or download the backup and trim the data.", 261)
    if media and not cfg_bool(c, "media_open", True):
        return (403, "Media uploading is temporarily stopped by the local server administration.", 261)
    maxlen = cfg_int(c, "max_tweet_len", 0)
    if maxlen > 0 and len(text or "") > maxlen:
        return (403, "You exceeded the allowed tweet length limit (%d characters)." % maxlen, 186)
    words = [w.strip().lower() for w in re.split(
        r"[,\n]", get_setting(c, "banned_words") or "") if w.strip()]
    low = (text or "").lower()
    for w in words:
        if w in low:
            return (403, "The tweet contains a word banned on this local server.", 261)
    return None

def is_banned(u):
    try:
        if not u["banned"]:
            return False
        until = u["ban_until"] if "ban_until" in u.keys() else 0
        return not until or until > int(time.time())
    except Exception:
        return False

def ban_message(u):
    reason = (u["ban_reason"] if "ban_reason" in u.keys() else "") or ""
    until = u["ban_until"] if "ban_until" in u.keys() else 0
    when = ("until %s" % time.strftime("%Y-%m-%d %H:%M", time.localtime(until))) \
        if until else "permanently"
    return ("Your local account is banned %s by the server administration.%s Unban from the panel "
            "Administration: http://127.0.0.1:8765/admin"
            % (when, (" Reason: " + reason + ".") if reason else ""))

def expire_bans(c):
    """Automatic unban of expired temporary bans (called on any request)."""
    now = int(time.time())
    rows = c.execute("SELECT id,screen_name FROM users WHERE COALESCE(banned,0)=1"
                     " AND COALESCE(ban_until,0)>0 AND ban_until<=?",
                     (now,)).fetchall()
    for r in rows:
        c.execute("UPDATE users SET banned=0, ban_until=0, ban_reason=''"
                  " WHERE id=?", (r["id"],))
        admin_log_add(c, "ban_expired",
                      "The ban period for @%s has ended and it was unbanned automatically." % r["screen_name"])
    return len(rows)

def delete_user_cascade(c, uid):
    """Deleting an account and all its traces (admin). Other people's replies to it remain with no reference."""
    tweet_ids = [r[0] for r in c.execute("SELECT id FROM tweets WHERE user_id=?", (uid,))]
    rt_ids = []
    if tweet_ids:
        ph = ",".join("?" * len(tweet_ids))
        rt_ids = [r[0] for r in c.execute(
            "SELECT id FROM tweets WHERE retweet_of IN (%s)" % ph, tweet_ids)]
        c.execute("UPDATE tweets SET in_reply_to_status_id=0, in_reply_to_user_id=0"
                  " WHERE in_reply_to_status_id IN (%s)" % ph, tweet_ids)
    gone = tweet_ids + rt_ids
    if gone:
        ph = ",".join("?" * len(gone))
        c.execute("DELETE FROM favorites WHERE tweet_id IN (%s)" % ph, gone)
        c.execute("DELETE FROM tweets WHERE id IN (%s)" % ph, gone)
    media_ids = [r[0] for r in c.execute("SELECT id FROM media WHERE owner_id=?", (uid,))]
    c.execute("DELETE FROM media WHERE owner_id=?", (uid,))
    for mid in media_ids:
        for e in ("jpg", "png", "gif", "mp4", "webp", "heic", "mov", "bin", "img"):
            try:
                os.remove(os.path.join(DATA_DIR, "media_%d.%s" % (mid, e)))
            except Exception:
                pass
        shutil.rmtree(os.path.join(DATA_DIR, "media_%d.segs" % mid), ignore_errors=True)
    list_ids = [r[0] for r in c.execute("SELECT id FROM lists WHERE owner_id=?", (uid,))]
    if list_ids:
        ph = ",".join("?" * len(list_ids))
        c.execute("DELETE FROM list_members WHERE list_id IN (%s)" % ph, list_ids)
        c.execute("DELETE FROM list_subscribers WHERE list_id IN (%s)" % ph, list_ids)
    for sql in ("DELETE FROM favorites WHERE user_id=?",
                "DELETE FROM follows WHERE follower_id=? OR followee_id=?",
                "DELETE FROM sessions WHERE user_id=?",
                "DELETE FROM dms WHERE sender_id=? OR recipient_id=?",
                "DELETE FROM lists WHERE owner_id=?",
                "DELETE FROM list_members WHERE user_id=?",
                "DELETE FROM list_subscribers WHERE user_id=?",
                "DELETE FROM blocks WHERE user_id=? OR target_id=?",
                "DELETE FROM mutes WHERE user_id=? OR target_id=?",
                "DELETE FROM saved_searches WHERE user_id=?",
                "DELETE FROM follow_requests WHERE requester_id=? OR target_id=?",
                "DELETE FROM dm_participants WHERE user_id=?",
                "DELETE FROM dm_hidden WHERE user_id=?",
                "DELETE FROM dm_hidden_msgs WHERE user_id=?",
                "DELETE FROM username_history WHERE user_id=?",
                "DELETE FROM activity_read WHERE user_id=?",
                "DELETE FROM scheduled_tweets WHERE user_id=?"):
        c.execute(sql, (uid, uid) if sql.count("?") == 2 else (uid,))
    c.execute("DELETE FROM users WHERE id=?", (uid,))
    for kind in ("avatar", "banner"):
        try:
            os.remove(os.path.join(DATA_DIR, "%s_%d.img" % (kind, uid)))
        except Exception:
            pass

def delete_all_accounts(c):
    """Deleting all accounts and all their content (admin v7).

    What remains: the admin password and the rest of the settings, and the counters of theIDs (counters)
    so that a deleted ID is not reused, confusing an old session/token with a new account.
    Called inside a transaction; the backup is written immediately after the commit
    by the caller so accounts do not unintentionally come back from an old backup."""
    n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    for table in ("favorites", "follows", "sessions", "dms", "list_members",
                  "list_subscribers", "scheduled_tweets", "follow_requests",
                  "dm_participants", "dm_conversations", "dm_hidden",
                  "dm_hidden_msgs", "username_history", "activity_read",
                  "lists", "blocks", "mutes", "saved_searches", "tweets",
                  "media", "users"):
        c.execute("DELETE FROM %s" % table)
    # Media, avatar and cover files and incomplete upload chunks
    try:
        for fn in os.listdir(DATA_DIR):
            if re.match(r"^(media_\d+\..+|avatar_\d+\.img|banner_\d+\.img)$", fn):
                fp = os.path.join(DATA_DIR, fn)
                if os.path.isdir(fp):
                    shutil.rmtree(fp, ignore_errors=True)
                else:
                    try: os.remove(fp)
                    except Exception: pass
    except Exception:
        pass
    try:
        os.remove(LOG_PATH)
    except Exception:
        pass
    return n

# ---------- objects JSON in the format of API 1.1 ----------
def user_obj(c, u, me_id=None):
    uid = u["id"]
    # v13: The displayed count = a base set by the admin + the real relationships
    followers = c.execute("SELECT COUNT(*) FROM follows WHERE followee_id=?", (uid,)).fetchone()[0] \
        + (u["admin_followers_base"] if "admin_followers_base" in u.keys() else 0)
    friends = c.execute("SELECT COUNT(*) FROM follows WHERE follower_id=?", (uid,)).fetchone()[0] \
        + (u["admin_following_base"] if "admin_following_base" in u.keys() else 0)
    statuses = c.execute("SELECT COUNT(*) FROM tweets WHERE user_id=?", (uid,)).fetchone()[0]
    favs = c.execute("SELECT COUNT(*) FROM favorites WHERE user_id=?", (uid,)).fetchone()[0]
    following = followed_by = blocking = muting = False
    if me_id and me_id != uid:
        blocking = c.execute("SELECT 1 FROM blocks WHERE user_id=? AND target_id=?",
                             (me_id, uid)).fetchone() is not None
        muting = c.execute("SELECT 1 FROM mutes WHERE user_id=? AND target_id=?",
                           (me_id, uid)).fetchone() is not None
        following = c.execute("SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?",
                              (me_id, uid)).fetchone() is not None
        followed_by = c.execute("SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?",
                                (uid, me_id)).fetchone() is not None
    aver = u["avatar_ver"] if "avatar_ver" in u.keys() else 0
    bver = u["banner_ver"] if "banner_ver" in u.keys() else 0
    img = "%s/img/avatar/%d%s_normal.png" % (public_base(), uid, "_v%d" % aver if aver else "")
    # v24: no uploaded banner (or banner removed) -> null, so the client
    # offers "add banner"; an uploaded banner keeps its versioned URL.
    banner = ("%s/img/banner/%d%s.png" % (public_base(), uid, "_v%d" % bver if bver else "")
              if bver and not _col(u, "banner_removed", 0) else None)
    bgver = _col(u, "bg_ver", 0) or 0
    bg_url = ("%s/img/background/%d_v%d.png" % (public_base(), uid, bgver)) if bgver else None
    user_url = (u["url"] if "url" in u.keys() else "") or ""
    media_count = sum(len([x for x in (r[0] or "").split(",") if x.strip()])
                      for r in c.execute("SELECT media_ids FROM tweets WHERE user_id=?"
                                         " AND media_ids<>''", (uid,)))
    listed = c.execute("SELECT COUNT(*) FROM list_members WHERE user_id=?",
                       (uid,)).fetchone()[0]
    protected = bool(u["protected"]) if "protected" in u.keys() else False
    pinned = u["pinned_tweet_id"] if "pinned_tweet_id" in u.keys() else 0
    _blocked_by = bool(me_id and me_id != uid and c.execute(
        "SELECT 1 FROM blocks WHERE user_id=? AND target_id=?",
        (uid, me_id)).fetchone())
    _frow = c.execute("SELECT * FROM follows WHERE follower_id=? AND followee_id=?",
                      (me_id, uid)).fetchone() if me_id and me_id != uid else None
    _desc = u["description"] or ""
    _bd = birthdate_obj(u)
    return {
        "id": uid, "id_str": str(uid), "name": u["name"], "screen_name": u["screen_name"],
        "location": u["location"] or "", "description": u["description"] or "",
        "url": user_url or None, "url_https": user_url or None,
        "entities": {"description": entities_for(_desc, c),
                     "url": {"urls": ([{"url": user_url, "expanded_url": user_url,
                                        "display_url": re.sub(r"^https?://", "", user_url),
                                        "indices": [0, _utf16_len(user_url)]}]
                                      if user_url else [])}},
        "protected": protected, "followers_count": followers, "friends_count": friends,
        "listed_count": listed, "created_at": tw_date(u["created_at"]),
        "favourites_count": favs, "utc_offset": 10800, "time_zone": (_col(u, "time_zone_name", "") or "Riyadh"),
        "geo_enabled": bool(u["geo_enabled"]) if "geo_enabled" in u.keys() else False, "verified": bool(u["verified"]), "statuses_count": statuses,
        "media_count": media_count, "lang": (_col(u, "language", "") or DEFAULT_LANG), "contributors_enabled": False,
        "is_translator": False, "is_translation_enabled": False,
        "profile_background_color": "1DA1F2", "profile_background_image_url": bg_url,
        "profile_background_image_url_https": bg_url, "profile_background_tile": False,
        "profile_image_url": img, "profile_image_url_https": img,
        "profile_banner_url": banner,
        "profile_link_color": "1DA1F2", "profile_sidebar_border_color": "C0DEED",
        "profile_sidebar_fill_color": "DDEEF6", "profile_text_color": "333333",
        "profile_use_background_image": bool(bg_url), "has_extended_profile": bool(_bd),
        "default_profile": False, "default_profile_image": not bool(aver),
        "following": following,
        "follow_request_sent": follow_requested(c, me_id, uid),
        "notifications": bool(_frow["notifications"]) if _frow is not None and "notifications" in _frow.keys() else False,
        "followed_by": followed_by, "blocking": blocking, "blocked_by": _blocked_by,
        "muting": muting,
        "can_dm": dm_allowed(c, me_id, u) if me_id else False,
        "can_media_tag": media_tag_allowed(c, me_id, u) if me_id else False,
        "want_retweets": bool(_frow["want_retweets"]) if _frow is not None and "want_retweets" in _frow.keys() else True,
        "extended_profile": ({"id": uid, "birthdate": _bd} if _bd else None),
        "profile_location": ({"id": _col(u, "location_place_id", "") or "",
                              "name": _col(u, "profile_location", "") or (u["location"] or "")}
                             if (_col(u, "profile_location", "") or _col(u, "location_place_id", "")) else None), "advertiser_account_type": "none",
        "pinned_tweet_ids": [pinned] if pinned else [], "fast_followers_count": 0,
    }

def safe_int(v, default=0):
    # IDs large (>2^53): do not pass them through float ever, so as not to lose precision
    try:
        return int(str(v).strip())
    except Exception:
        try:
            return int(float(str(v).strip()))
        except Exception:
            return default

def _utf16_len(s):
    return len(s.encode("utf-16-le")) // 2

def entities_for(text, c=None):
    """v24: real entities with UTF-16 indices. Hashtags stop at punctuation,
    mentions are not matched inside emails, $SYMBOLS and URLs are populated."""
    text = text or ""
    hashtags, mentions, symbols, urls = [], [], [], []
    url_spans = []
    for m in re.finditer(r"https?://[^\s<>\"']+|www\.[^\s<>\"']+", text):
        raw = m.group(0)
        trimmed = raw.rstrip(".,;:!?\u060c\u061b\u061f")
        while trimmed.endswith(")") and trimmed.count("(") < trimmed.count(")"):
            trimmed = trimmed[:-1]
        if not trimmed:
            continue
        end = m.start() + len(trimmed)
        expanded = trimmed if trimmed.startswith("http") else "http://" + trimmed
        display = re.sub(r"^https?://(www\.)?", "", expanded)
        if len(display) > 30:
            display = display[:27] + "\u2026"
        urls.append({"url": trimmed, "expanded_url": expanded,
                     "display_url": display,
                     "indices": [_utf16_len(text[:m.start()]),
                                 _utf16_len(text[:end])]})
        url_spans.append((m.start(), end))
    def _in_url(pos):
        return any(a <= pos < b for a, b in url_spans)
    for m in re.finditer(r"#([^\s#]+)", text):
        tag = re.match(r"[\w\u0600-\u06ff]+", m.group(1), re.U)
        if not tag or tag.group(0).isdigit() or _in_url(m.start()):
            continue
        name = tag.group(0)
        hashtags.append({"text": name,
                         "indices": [_utf16_len(text[:m.start()]),
                                     _utf16_len(text[:m.start() + 1 + len(name)])]})
    for m in re.finditer(r"(?<![A-Za-z0-9_@.])@([A-Za-z0-9_]{1,30})", text):
        if _in_url(m.start()):
            continue
        mu = c.execute("SELECT id,name,verified FROM users WHERE screen_name=? COLLATE NOCASE",
                       (m.group(1),)).fetchone() if c else None
        mentions.append({"screen_name": m.group(1),
                         "name": mu["name"] if mu else m.group(1),
                         "id": mu["id"] if mu else 0,
                         "id_str": str(mu["id"]) if mu else "0",
                         "verified": bool(mu["verified"]) if mu else False,
                         "indices": [_utf16_len(text[:m.start()]),
                                     _utf16_len(text[:m.end()])]})
    for m in re.finditer(r"(?<![A-Za-z0-9_])\$([A-Za-z]{1,6})\b", text):
        if _in_url(m.start()):
            continue
        symbols.append({"text": m.group(1).upper(),
                        "indices": [_utf16_len(text[:m.start()]),
                                    _utf16_len(text[:m.end()])]})
    return {"hashtags": hashtags, "symbols": symbols,
            "user_mentions": mentions, "urls": urls}

def tweet_obj(c, t, me_id=None, _depth=0, include_my_retweet=False):
    u = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
    # v13: displayed = the admin base + real engagement, so a real like
    # adds on top of the set number and does not cancel it out.
    fav_count = c.execute("SELECT COUNT(*) FROM favorites WHERE tweet_id=?", (t["id"],)).fetchone()[0] \
        + (t["admin_fav_base"] if "admin_fav_base" in t.keys() else 0)
    rt_count = c.execute("SELECT COUNT(*) FROM tweets WHERE retweet_of=?", (t["id"],)).fetchone()[0] \
        + (t["admin_rt_base"] if "admin_rt_base" in t.keys() else 0)
    favorited = bool(me_id and c.execute(
        "SELECT 1 FROM favorites WHERE user_id=? AND tweet_id=?", (me_id, t["id"])).fetchone())
    retweeted = bool(me_id and c.execute(
        "SELECT 1 FROM tweets WHERE user_id=? AND retweet_of=?", (me_id, t["id"])).fetchone())
    reply_user = c.execute("SELECT screen_name FROM users WHERE id=?",
                           (t["in_reply_to_user_id"],)).fetchone() \
        if t["in_reply_to_user_id"] else None
    media_ids = []
    try:
        media_ids = [x for x in (t["media_ids"] or "").split(",") if x.strip()]
    except Exception:
        pass
    _clean_ids = list(media_ids)
    if t["retweet_of"]:
        _orig = c.execute("SELECT media_ids FROM tweets WHERE id=?",
                          (t["retweet_of"],)).fetchone()
        if _orig and _orig[0]:
            _clean_ids += [x for x in _orig[0].split(",") if x.strip()]
    clean_text = clean_media_text(t["text"], _clean_ids)
    clean_text = strip_quote_url(clean_text, _col(t, "quoted_status_id", 0))
    _orig_row = c.execute("SELECT * FROM tweets WHERE id=?",
                          (t["retweet_of"],)).fetchone() if t["retweet_of"] else None
    if _orig_row is not None:
        fav_count = c.execute("SELECT COUNT(*) FROM favorites WHERE tweet_id=?",
                              (_orig_row["id"],)).fetchone()[0] + (_col(_orig_row, "admin_fav_base", 0) or 0)
        rt_count = c.execute("SELECT COUNT(*) FROM tweets WHERE retweet_of=?",
                             (_orig_row["id"],)).fetchone()[0] + (_col(_orig_row, "admin_rt_base", 0) or 0)
        favorited = bool(me_id and c.execute(
            "SELECT 1 FROM favorites WHERE user_id=? AND tweet_id=?",
            (me_id, _orig_row["id"])).fetchone())
        if me_id and t["user_id"] == me_id:
            retweeted = True
    display_text, _token, _token_start = media_token_text(clean_text, media_ids[:4])
    obj = {
        "id": t["id"], "id_str": str(t["id"]), "text": display_text,
        "created_at": tw_date(t["created_at"]),
        "source": '<a href="%s" rel="nofollow">Twitter Local</a>' % public_base(),
        "truncated": False,
        "in_reply_to_status_id": t["in_reply_to_status_id"] or None,
        "in_reply_to_status_id_str": str(t["in_reply_to_status_id"]) if t["in_reply_to_status_id"] else None,
        "in_reply_to_user_id": t["in_reply_to_user_id"] or None,
        "in_reply_to_user_id_str": str(t["in_reply_to_user_id"]) if t["in_reply_to_user_id"] else None,
        "in_reply_to_screen_name": reply_user["screen_name"] if reply_user else None,
        "user": user_obj(c, u, me_id) if u else {},
        "geo": ({"type": "Point", "coordinates": [_col(t, "geo_lat", 0), _col(t, "geo_long", 0)]}
                if _col(t, "geo_lat", 0) or _col(t, "geo_long", 0) else None),
        "coordinates": ({"type": "Point", "coordinates": [_col(t, "geo_long", 0), _col(t, "geo_lat", 0)]}
                        if _col(t, "geo_lat", 0) or _col(t, "geo_long", 0) else None),
        "place": ({"id": _col(t, "place_id", "") or "", "name": _col(t, "place_name", "") or "",
                   "full_name": _col(t, "place_name", "") or "", "place_type": "city",
                   "country": "", "country_code": "", "url": ""}
                  if (_col(t, "place_id", "") or _col(t, "place_name", "")) else None),
        "contributors": None,
        "is_quote_status": bool(_col(t, "quoted_status_id", 0)),
        "is_quoted_status": bool(_col(t, "quoted_status_id", 0)),
        "retweet_count": rt_count, "favorite_count": fav_count,
        "entities": entities_for(clean_text, c), "favorited": favorited,
        "retweeted": retweeted,
        "possibly_sensitive": bool(_col(t, "possibly_sensitive", 0)),
        "lang": (_col(t, "lang", "") or detect_lang(clean_text)),
    }
    if _col(t, "quoted_status_id", 0):
        obj["quoted_status_id"] = t["quoted_status_id"]
        obj["quoted_status_id_str"] = str(t["quoted_status_id"])
        orig = c.execute("SELECT * FROM tweets WHERE id=?",
                         (t["quoted_status_id"],)).fetchone()
        if orig and _depth < 3 and can_view_tweet(c, me_id, orig):
            obj["quoted_status"] = tweet_obj(c, orig, me_id, _depth + 1)
        else:
            # deleted/protected/too-deep quote: id kept, tombstone null
            obj["quoted_status"] = None
    if t["retweet_of"]:
        orig = c.execute("SELECT * FROM tweets WHERE id=?", (t["retweet_of"],)).fetchone()
        if orig and can_view_tweet(c, me_id, orig):
            obj["retweeted_status"] = tweet_obj(c, orig, me_id, _depth + 1)
    if include_my_retweet and me_id:
        _target = t["retweet_of"] or t["id"]
        _myrt = c.execute("SELECT id FROM tweets WHERE user_id=? AND retweet_of=?",
                          (me_id, _target)).fetchone()
        if _myrt:
            obj["current_user_retweet"] = {"id": _myrt[0], "id_str": str(_myrt[0])}
    if media_ids:
        media = [media_entity(c, mid, display_text, _token, _token_start) for mid in media_ids[:4]]
        obj["entities"]["media"] = media
        obj["extended_entities"] = {"media": media}
    return obj

def rich_timeline(c, tweets, me_id, up_cursor=0, down_cursor=0):
    """format timeline/home and timeline/user in this client:
    twitter_objects{tweets,users} + response{timeline:[{tweet:{id,sort_index}}],cursor}
    The client drops any entry whose author (or the author of its nested quote/retweet)
    is not present in the map users, so we collect all authors recursively,
    exclude the tweet if its author is missing, and remove the nested one if its author is missing."""
    tobj, uobj, entries, kept = {}, {}, [], []

    def collect(o):
        u = o.get("user") or {}
        if u.get("id"):
            uobj[str(u["id"])] = u
        for key in ("retweeted_status", "quoted_status"):
            sub = o.get(key)
            if sub is not None:
                if (sub.get("user") or {}).get("id"):
                    collect(sub)
                else:
                    del o[key]
                    if key == "quoted_status":
                        o["is_quote_status"] = False

    for t in tweets:
        o = tweet_obj(c, t, me_id)
        if not (o.get("user") or {}).get("id"):
            continue
        collect(o)
        tobj[str(t["id"])] = o
        kept.append(t)
        # entity_id effectively required by the client's parser (aj.d): without it, it is dropped
        # every entry, and the list stays empty no matter how valid the response is.
        entries.append({"tweet": {"id": str(t["id"]), "sort_index": str(t["id"])},
                        "sort_index": str(t["id"]),
                        "entity_id": {"type": "tweet", "ids": [str(t["id"])]}})
    # Empty response: return the same request cursor so the client does not save it "0" and send it again
    top = str(kept[0]["id"]) if kept else (str(up_cursor) if up_cursor else "")
    bottom = str(kept[-1]["id"]) if kept else (str(down_cursor) if down_cursor else "")
    return {"twitter_objects": {"tweets": tobj, "users": uobj},
            "response": {"timeline": entries,
                         "cursor": {"top": top, "bottom": bottom}}}

def make_png(seed, w=96, h=96):
    """PNG colored, generated locally (without image libraries)."""
    r = (seed * 73) % 200 + 30; g = (seed * 131) % 200 + 30; b = (seed * 197) % 200 + 30
    raw = b""
    for y in range(h):
        raw += b"\x00"
        for x in range(w):
            d = ((x - w//2) ** 2 + (y - h//2) ** 2) ** 0.5
            if d < min(w, h) * 0.32:
                raw += bytes((255, 255, 255))
            elif d < min(w, h) * 0.40:
                raw += bytes((r//2, g//2, b//2))
            else:
                raw += bytes((r, g, b))
    def chunk(tag, data):
        ch = struct.pack(">I", len(data)) + tag + data
        return ch + struct.pack(">I", zlib.crc32(tag + data) & 0xffffffff)
    ihdr = struct.pack(">IIBBBBB", w, h, 8, 2, 0, 0, 0)
    return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", ihdr)
            + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))


# ---------- Media: detect the type and dimensions from the bytes themselves ----------
def sniff_media(data):
    """Returns (type, content_type, ext, w, h, duration_ms) from the file header."""
    if not data:
        return ("photo", "image/jpeg", "jpg", 0, 0, 0)
    if data[:8] == b"\x89PNG\r\n\x1a\n" and len(data) > 24:
        w, h = struct.unpack(">II", data[16:24])
        return ("photo", "image/png", "png", w, h, 0)
    if data[:6] in (b"GIF87a", b"GIF89a") and len(data) > 10:
        w, h = struct.unpack("<HH", data[6:10])
        return ("animated_gif", "image/gif", "gif", w, h, 0)
    if data[:3] == b"\xff\xd8\xff":
        i, w, h = 2, 0, 0
        while i + 9 < len(data):
            if data[i] != 0xFF:
                i += 1; continue
            marker = data[i+1]
            if marker in (0xC0, 0xC1, 0xC2):
                h, w = struct.unpack(">HH", data[i+5:i+9]); break
            if marker in (0xD8, 0xD9) or 0xD0 <= marker <= 0xD7:
                i += 2; continue
            seg = struct.unpack(">H", data[i+2:i+4])[0]
            i += 2 + seg
        # EXIF orientation 5-8 means the stored pixels are rotated; report
        # display dimensions so the client reserves the right aspect box.
        try:
            ex = data.find(b"Exif\x00\x00")
            if 0 <= ex < 65536:
                tiff = ex + 6
                endian = "<" if data[tiff:tiff+2] == b"II" else ">"
                ifd = tiff + struct.unpack(endian + "I", data[tiff+4:tiff+8])[0]
                count = struct.unpack(endian + "H", data[ifd:ifd+2])[0]
                for n in range(min(count, 64)):
                    ent = ifd + 2 + n * 12
                    if struct.unpack(endian + "H", data[ent:ent+2])[0] == 0x0112:
                        orient = struct.unpack(endian + "H", data[ent+8:ent+10])[0]
                        if orient in (5, 6, 7, 8) and w and h:
                            w, h = h, w
                        break
        except Exception:
            pass
        return ("photo", "image/jpeg", "jpg", w, h, 0)
    if len(data) >= 12 and data[4:8] == b"ftyp" and data[8:12] in (
            b"heic", b"heix", b"hevc", b"mif1", b"mif2", b"msf1", b"heim", b"heis"):
        return ("photo", "image/heic", "heic", 0, 0, 0)
    if len(data) >= 8 and data[4:8] == b"ftyp":
        w = h = dur = 0
        mv = data.find(b"mvhd")
        if mv >= 0 and mv + 24 < len(data):
            ver = data[mv+4]
            if ver == 0:
                scale, length = struct.unpack(">II", data[mv+16:mv+24])
            else:
                scale, length = struct.unpack(">IQ", data[mv+28:mv+40]) if mv+40 <= len(data) else (0, 0)
            if scale:
                dur = int(length * 1000 / scale)
        tk = data.find(b"tkhd")
        while tk >= 0:
            # the last 8 bytes from the box tkhd: width/height in the format 16.16
            size = struct.unpack(">I", data[tk-4:tk])[0] if tk >= 4 else 0
            if 0 < size <= len(data) - (tk-4):
                end = tk - 4 + size
                ww, hh = struct.unpack(">II", data[end-8:end])
                if ww and hh:
                    w, h = ww >> 16, hh >> 16
                    break
            tk = data.find(b"tkhd", tk+4)
        if data[8:12] == b"qt  ":
            return ("video", "video/quicktime", "mov", w, h, dur)
        return ("video", "video/mp4", "mp4", w, h, dur)
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        w = h = 0
        try:
            if data[12:16] == b"VP8X" and len(data) >= 30:
                w = int.from_bytes(data[24:27], "little") + 1
                h = int.from_bytes(data[27:30], "little") + 1
            elif data[12:16] == b"VP8 " and len(data) >= 30:
                w = struct.unpack("<H", data[26:28])[0] & 0x3FFF
                h = struct.unpack("<H", data[28:30])[0] & 0x3FFF
            elif data[12:16] == b"VP8L" and len(data) >= 25:
                bits = int.from_bytes(data[21:25], "little")
                w = (bits & 0x3FFF) + 1
                h = ((bits >> 14) & 0x3FFF) + 1
        except Exception:
            w = h = 0
        return ("photo", "image/webp", "webp", w, h, 0)
    return ("photo", "application/octet-stream", "bin", 0, 0, 0)

def media_file_path(mid, ext=None):
    if ext:
        return os.path.join(DATA_DIR, "media_%s.%s" % (mid, ext))
    for e in ("jpg", "png", "gif", "mp4", "webp", "heic", "mov", "bin", "img"):
        fp = os.path.join(DATA_DIR, "media_%s.%s" % (mid, e))
        if os.path.exists(fp):
            return fp
    return os.path.join(DATA_DIR, "media_%s.img" % mid)

def media_row(c, mid):
    row = c.execute("SELECT * FROM media WHERE id=?", (safe_int(mid),)).fetchone()
    if row:
        return row
    fp = media_file_path(mid)
    if os.path.exists(fp) and os.path.getsize(fp) > 0:
        with open(fp, "rb") as f:
            head = f.read(262144)
        typ, ctype, ext, w, h, dur = sniff_media(head)
        c.execute("INSERT OR IGNORE INTO media(id,type,content_type,ext,size,w,h,duration_ms,created_at,finalized)"
                  " VALUES(?,?,?,?,?,?,?,?,?,1)",
                  (safe_int(mid), typ, ctype, ext, os.path.getsize(fp), w, h, dur, int(time.time())))
        return c.execute("SELECT * FROM media WHERE id=?", (safe_int(mid),)).fetchone()
    return None


def clean_media_text(text, media_ids):
    """v22: post text shows only the user's own words. The client
    replaces text[indices] with display_url (TweetEntities.a), so a
    non-empty display_url with indices [0,0] glued pic.local/<id> to
    the start of Arabic text. Heal stored text that already carries
    the link token for an attached media id, on read only."""
    text = text or ""
    for mid in media_ids or []:
        for token in ("https://pic.local/%s" % mid, "http://pic.local/%s" % mid,
                      "pic.local/%s" % mid):
            while token in text:
                i = text.find(token)
                before, after = text[:i], text[i + len(token):]
                if before.endswith((" ", "\t")) and after.startswith((" ", "\t")):
                    after = after[1:]
                elif before.endswith((" ", "\t")) and not after:
                    before = before[:-1]
                elif after.startswith((" ", "\t")) and not before:
                    after = after[1:]
                text = before + after
    return text

def media_token_text(clean_text, media_ids):
    """v23 stock shape: append one shared https://pic.local/<id> token.
    The client strips a trailing media token from display in both
    timeline (endsWith display_url) and detail (endsWith url), so the
    link never shows; indices point at the token in UTF-16 units."""
    if not media_ids:
        return clean_text, None, None
    token = "https://pic.local/%s" % media_ids[0]
    text = (clean_text + " " + token) if clean_text else token
    start = _utf16_len(text) - _utf16_len(token)
    return text, token, start

def media_indices(text):
    """Zero-length indices at the end of the text (UTF-16 units, as
    the client counts): nothing in the text is replaced or linked."""
    n = _utf16_len(text or "")
    return [n, n]

def media_entity(c, mid, text="", token=None, token_start=None):
    row = media_row(c, mid)
    if row:
        typ, ext, w, h = row["type"], row["ext"], row["w"] or 600, row["h"] or 400
        dur = row["duration_ms"] or 0
    else:
        typ, ext, w, h, dur = "photo", "jpg", 600, 400, 0
    base = "%s/media/%s" % (public_base(), mid)
    file_url = "%s.%s" % (base, ext)
    thumb = base + "/thumb" if typ == "video" else file_url
    def scaled(maxw):
        if w <= maxw:
            return {"w": w, "h": h, "resize": "fit"}
        return {"w": maxw, "h": max(1, int(h * maxw / w)), "resize": "fit"}
    if token is None:
        token = "https://pic.local/%s" % mid
        token_start = _utf16_len(text or "")
    ent = {"id": safe_int(mid), "id_str": str(mid),
           "indices": [token_start, token_start + _utf16_len(token)],
           "media_url": thumb, "media_url_https": thumb,
           "url": token, "url_https": token,
           "display_url": token.split("://", 1)[1], "expanded_url": file_url,
           "type": typ,
           "ext_alt_text": (row["alt_text"] if row and "alt_text" in row.keys() else "") or None,
           "sizes": {"thumb": {"w": 150, "h": 150, "resize": "crop"},
                     "small": scaled(340), "medium": scaled(600), "large": scaled(1024)}}
    if typ in ("video", "animated_gif"):
        import math as _math
        g = _math.gcd(w, h) or 1
        ent["video_info"] = {
            "aspect_ratio": [w//g, h//g], "duration_millis": dur,
            "variants": [{"bitrate": 832000,
                          "content_type": ("video/mp4" if typ == "video" else "image/gif"),
                          "url": file_url}]}
    return ent

def hash_pw(pw, salt=None):
    salt = salt or secrets.token_hex(8)
    h = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt.encode(), 20000).hex()
    return salt + "$" + h

def check_pw(pw, stored):
    if not stored or "$" not in stored:
        return False
    salt = stored.split("$", 1)[0]
    return hmac.compare_digest(hash_pw(pw, salt), stored)

def clean_screen_name(raw):
    s = (raw or "").strip()
    if "@" in s:
        s = s.split("@")[0]
    s = re.sub(r"[^A-Za-z0-9_]", "_", s)[:15].strip("_") or "local_user"
    return s

def _trend_data(c, limit=10):
    """Distinct non-RT tweets per hashtag; first-seen time kept stable."""
    counts, first = {}, {}
    for (tid, text, created) in c.execute(
            "SELECT t.id,t.text,t.created_at FROM tweets t JOIN users u ON u.id=t.user_id"
            " WHERE COALESCE(u.banned,0)=0 AND COALESCE(u.protected,0)=0"
            " AND COALESCE(t.retweet_of,0)=0 ORDER BY t.id ASC LIMIT 2000"):
        seen = set()
        for m in re.finditer(r"#([^\s#]+)", text or ""):
            tag = re.match(r"[\w\u0600-\u06ff]+", m.group(1), re.U)
            if not tag or tag.group(0).isdigit():
                continue
            name = "#" + tag.group(0)
            if name.lower() in seen:
                continue
            seen.add(name.lower())
            _key = next((k for k in counts if k.lower() == name.lower()), name)
            counts[_key] = counts.get(_key, 0) + 1
            if _key not in first:
                first[_key] = created or int(time.time())
    ranked = sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]
    return [(name, n, first.get(name, int(time.time()))) for name, n in ranked]
def local_trends(c, limit=10):
    return [name for name, _n, _f in _trend_data(c, limit)]
def local_trend_counts(c, limit=10):
    return [(name, n) for name, n, _f in _trend_data(c, limit)]

# ---------- v24 helpers ----------
DEFAULT_LANG = "en"
RESERVED_USERNAMES = ["admin", "twitter", "support", "help", "api", "oauth",
                      "settings", "login", "signup", "search", "home",
                      "messages", "notifications", "discover", "moments",
                      "about", "tos", "privacy", "local", "root", "system",
                      "twitterlocal", "xxxxxthefox"]
V24_MSG = {'protected': 'This account is protected. Follow it to see its tweets.', 'blocked': 'You cannot do that with an account you blocked or that blocked you.', 'self': 'You cannot do that to your own account.', 'banned_user': 'That account is suspended on this local server.', 'reserved': 'That username is reserved on this local server.', 'closed': 'Registration is closed on this local server.', 'name_empty': 'Name cannot be empty.', 'url_bad': 'That URL is not valid.', 'image_format': 'Profile images must be JPG, PNG or GIF. WebP/HEIC are not supported here.', 'image_truncated': 'That image file is incomplete or damaged. Choose it again.', 'image_dims': 'That image is too large (over 10000 pixels).', 'heic': 'HEIC photos are not supported by this app. Convert the photo to JPG first.', 'duplicate': 'You already posted that tweet.', 'reply_missing': 'The tweet you replied to does not exist.', 'quote_missing': 'The tweet you quoted does not exist.', 'media_mixed': 'Some attached media did not finish uploading or belongs to another account. Nothing was posted; try again.', 'media_many': 'You can attach at most 4 photos.', 'media_other': 'Attached media belongs to another account.', 'dm_none': 'This account does not accept direct messages from you.', 'dm_self': 'You cannot message yourself.', 'list_name': 'List name must be 1-25 characters.', 'list_mode': 'List mode must be public or private.', 'list_private': 'That list is private.', 'saved_empty': 'Search query cannot be empty.', 'renamed': 'That username was changed. Log in with the new username.', 'pw_short': 'Password must be at least 6 characters.', 'pw_current': 'Current password is incorrect.', 'email_bad': 'Please enter a valid email address.', 'unpin_wrong': 'That tweet is not pinned.', 'not_found_user': 'User not found.', 'not_found_list': 'List not found.', 'dm_conv': 'Conversation not found.', 'auth': 'Could not authenticate you.'}
def vm(k):
    return V24_MSG.get(k, k)
def _col(row, name, default=None):
    try:
        if row is not None and name in row.keys() and row[name] is not None:
            return row[name]
    except Exception:
        pass
    return default
def slugify(name):
    s = re.sub(r"[^A-Za-z0-9]+", "-", (name or "").strip().lower()).strip("-")
    return s[:25].strip("-")
def utf16_truncate(s, units):
    s = s or ""
    if _utf16_len(s) <= units:
        return s
    out = s.encode("utf-16-le")[:units * 2].decode("utf-16-le", "ignore")
    return out[:-1] if out and 0xD800 <= ord(out[-1]) <= 0xDBFF else out
def strip_controls(s, keep_newline=False):
    pat = r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]" if keep_newline else r"[\x00-\x1f\x7f]"
    return re.sub(pat, "", s or "")
def detect_lang(text):
    t = text or ""
    if re.search(r"[\u0600-\u06ff]", t):
        return "ar"
    if re.search(r"[A-Za-z]", t):
        return "en"
    return "und"
def follows(c, a, b):
    return bool(a and b and c.execute(
        "SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?",
        (a, b)).fetchone())
def blocked_pair(c, a, b):
    """(a blocks b, b blocks a)"""
    if not a or not b:
        return (False, False)
    return (bool(c.execute("SELECT 1 FROM blocks WHERE user_id=? AND target_id=?",
                           (a, b)).fetchone()),
            bool(c.execute("SELECT 1 FROM blocks WHERE user_id=? AND target_id=?",
                           (b, a)).fetchone()))
def follow_requested(c, a, b):
    try:
        return bool(a and b and c.execute(
            "SELECT 1 FROM follow_requests WHERE requester_id=? AND target_id=?",
            (a, b)).fetchone())
    except Exception:
        return False
def can_view_author(c, me_id, author):
    """Protected/blocked/banned enforcement for reading an author's tweets."""
    if author is None:
        return False
    if is_banned(author):
        return False
    aid = author["id"]
    if me_id and me_id == aid:
        return True
    ab, ba = blocked_pair(c, me_id, aid)
    if ab or ba:
        return False
    if _col(author, "protected", 0):
        return follows(c, me_id, aid)
    return True
def can_view_tweet(c, me_id, t):
    if t is None:
        return False
    author = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
    if not can_view_author(c, me_id, author):
        return False
    if t["retweet_of"]:
        orig = c.execute("SELECT * FROM tweets WHERE id=?",
                         (t["retweet_of"],)).fetchone()
        if orig is None:
            return False
        oa = c.execute("SELECT * FROM users WHERE id=?",
                       (orig["user_id"],)).fetchone()
        if not can_view_author(c, me_id, oa):
            return False
    return True
def muted_ids(c, me_id):
    if not me_id:
        return set()
    return {r[0] for r in c.execute(
        "SELECT target_id FROM mutes WHERE user_id=?", (me_id,))}
def dm_allowed(c, sender_id, recipient):
    """Whether sender may DM recipient under recipient's allow_dms_from."""
    if recipient is None or not sender_id:
        return False
    rid = recipient["id"]
    if sender_id == rid:
        return True
    if is_banned(recipient):
        return False
    ab, ba = blocked_pair(c, sender_id, rid)
    if ab or ba:
        return False
    mode = str(_col(recipient, "allow_dms_from", "following") or "following").lower()
    if mode == "all":
        return True
    if mode == "none":
        return False
    if mode == "followers":
        return follows(c, sender_id, rid)
    # "following" (stock default): people the recipient follows may DM them;
    # someone the recipient follows back / follows is the normal local case.
    return follows(c, rid, sender_id)
def media_tag_allowed(c, tagger_id, target):
    if target is None or not tagger_id:
        return False
    if tagger_id == target["id"]:
        return True
    ab, ba = blocked_pair(c, tagger_id, target["id"])
    if ab or ba:
        return False
    mode = str(_col(target, "allow_media_tagging", "all") or "all").lower()
    if mode == "none":
        return False
    if mode == "following":
        return follows(c, target["id"], tagger_id)
    return True
def validate_image_bytes(data, profile=False):
    """(ok, reason). Rejects truncated/absurd images; avatar/banner accept
    jpg/png/gif only (webp/heic rejected with a clear error)."""
    if not data:
        return False, "empty"
    typ, ctype, ext, w, h, dur = sniff_media(data)
    if profile and ctype not in ("image/jpeg", "image/png", "image/gif"):
        return False, "format"
    if ctype == "image/heic":
        return False, "heic"
    if ctype == "application/octet-stream":
        return False, "format"
    if typ in ("photo", "animated_gif"):
        if w > 10000 or h > 10000:
            return False, "dimensions"
        if ctype in ("image/jpeg", "image/png", "image/gif") and (not w or not h):
            return False, "truncated"
        if ctype == "image/jpeg" and not data.rstrip(b"\x00\r\n\t ").endswith(b"\xff\xd9"):
            return False, "truncated"
        if ctype == "image/png" and b"IEND" not in data[-64:]:
            return False, "truncated"
        if ctype == "image/gif" and not data.rstrip(b"\x00\r\n\t ").endswith(b";"):
            return False, "truncated"
    return True, ""
STATUS_URL_RE = re.compile(
    r"(?:https?://[^\s/]+(?:/[^\s]*)?|pic\.local)/status(?:es)?/(\d+)"
    r"|https?://[^\s/]+/[A-Za-z0-9_]{1,30}/status/(\d+)"
    r"|https?://pic\.local/(\d+)", re.I)
def extract_quote_url(text):
    """Trailing status URL (any host) -> (quoted_id, text_without_url).
    The app quotes by appending the status URL to the compose text."""
    t = (text or "").rstrip()
    m = re.search(r"(?:^|\s)(\S+)$", t)
    if not m:
        return 0, text
    token = m.group(1)
    mm = re.match(r"(?:https?://[^\s/]+)?/(?:[A-Za-z0-9_]{1,30}/)?status(?:es)?/(\d+)/?$",
                  token, re.I) or re.match(
                  r"https?://[^\s/]+/[A-Za-z0-9_]{1,30}/status/(\d+)/?$", token, re.I)
    if not mm:
        return 0, text
    return int(mm.group(1)), t[:m.start(1)].rstrip()
def strip_quote_url(text, quoted_id):
    if not quoted_id or not text:
        return text
    qid, stripped = extract_quote_url(text)
    return stripped if qid == quoted_id else text
def search_match(text, author_sn, q):
    """Basic operators: from:user, OR, -term, "phrase", #tag, plain terms AND."""
    t = (text or "").lower()
    q = (q or "").strip()
    if not q:
        return False
    for alt in re.split(r"\s+OR\s+", q):
        ok = True
        rest = alt
        for phrase in re.findall(r'"([^"]+)"', alt):
            if phrase.lower() not in t:
                ok = False
            rest = rest.replace('"%s"' % phrase, " ")
        for tok in rest.split():
            low = tok.lower()
            if low.startswith("from:"):
                if (author_sn or "").lower() != low[5:].lstrip("@"):
                    ok = False
            elif low.startswith("-") and len(low) > 1:
                if low[1:] in t:
                    ok = False
            elif low.startswith("#"):
                if not re.search(r"#" + re.escape(low[1:]) + r"(?![\w])", t, re.U):
                    ok = False
            elif low not in t:
                ok = False
        if ok:
            return True
    return False
def paginate_users(c, rows, p, me_id):
    count = max(1, min(safe_int(p.get("count"), 100) or 100, 200))
    cursor = safe_int(p.get("cursor"), -1)
    start = cursor if cursor and cursor > 0 else 0
    page = rows[start:start + count]
    nxt = start + count if start + count < len(rows) else 0
    return page, nxt
def cursor_obj(page_users, nxt):
    return {"users": page_users, "next_cursor": nxt, "next_cursor_str": str(nxt),
            "previous_cursor": 0, "previous_cursor_str": "0"}
def record_username_change(c, uid, old, new):
    if old and new and old.lower() != new.lower():
        try:
            c.execute("INSERT INTO username_history(old_name,user_id,changed_at)"
                      " VALUES(?,?,?)", (old, uid, int(time.time())))
        except Exception:
            pass
def birthdate_obj(u):
    raw = str(_col(u, "birthdate", "") or "")
    m = re.match(r"(\d{4})-(\d{1,2})-(\d{1,2})", raw)
    if not m:
        return None
    return {"day": int(m.group(3)), "month": int(m.group(2)),
            "year": int(m.group(1)),
            "visibility": _col(u, "birthdate_visibility", "public") or "public",
            "year_visibility": _col(u, "birthdate_year_visibility", "public") or "public"}

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "TwitterLocal/" + SERVER_VERSION

    def log_message(self, fmt, *args):
        # We do not print the raw request line (it may carry sensitive parameters in the URL);
        # the sanitized diagnostic printing is done in handle_req after the response.
        pass

    def _auth_kind(self):
        auth = self.headers.get("Authorization") or ""
        kinds = []
        if auth.startswith("Basic "):
            kinds.append("basic")
        elif auth.startswith("Bearer "):
            kinds.append("bearer")
        elif auth.startswith("OAuth "):
            kinds.append("oauth")
        if self.headers.get("X-Guest-Token"):
            kinds.append("guest")
        kind = "+".join(kinds) or "-"
        diag = getattr(self, "_auth_diag", "")
        # Safe diagnostics: token status anduser_id only, never the token value.
        if diag and "oauth" in kinds:
            kind += ":" + diag
        return kind

    # ---- Tools ----
    def send_json(self, obj, code=200, headers=None):
        self._status = code
        body = json.dumps(obj, ensure_ascii=False).encode("utf-8")
        self.send_response(code)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_bytes(self, body, ctype, headers=None):
        # Support Range: The client's video player requests parts of the file
        rng = self.headers.get("Range") or ""
        m = re.match(r"bytes=(\d*)-(\d*)", rng)
        if m and (m.group(1) or m.group(2)):
            total = len(body)
            if m.group(1):
                start = int(m.group(1))
                end = int(m.group(2)) if m.group(2) else total - 1
            else:
                start = max(0, total - int(m.group(2)))
                end = total - 1
            end = min(end, total - 1)
            if start > end or start >= total:
                self._status = 416
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % total)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            part = body[start:end+1]
            self._status = 206
            self.send_response(206)
            self.send_header("Content-Type", ctype)
            self.send_header("Accept-Ranges", "bytes")
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, total))
            for k, v in (headers or {}).items():
                self.send_header(k, v)
            self.send_header("Content-Length", str(len(part)))
            self.end_headers()
            if self.command != "HEAD":
                self.wfile.write(part)
            return
        self._status = 200
        self.send_response(200)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(body)

    def send_file(self, fp, ctype, headers=None):
        total = os.path.getsize(fp)
        rng = self.headers.get("Range") or ""
        m = re.match(r"bytes=(\d*)-(\d*)$", rng.strip())
        start, end, code = 0, total - 1, 200
        if m and (m.group(1) or m.group(2)):
            if m.group(1):
                start = int(m.group(1)); end = int(m.group(2)) if m.group(2) else total - 1
            else:
                start = max(0, total - int(m.group(2)))
            end = min(end, total - 1)
            if start > end or start >= total:
                self._status = 416
                self.send_response(416)
                self.send_header("Content-Range", "bytes */%d" % total)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            code = 206
        self._status = code
        self.send_response(code)
        self.send_header("Content-Type", ctype)
        self.send_header("Accept-Ranges", "bytes")
        if code == 206:
            self.send_header("Content-Range", "bytes %d-%d/%d" % (start, end, total))
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(end - start + 1 if total else 0))
        self.end_headers()
        if self.command == "HEAD" or not total:
            return
        remaining = end - start + 1
        with open(fp, "rb") as f:
            f.seek(start)
            while remaining > 0:
                block = f.read(min(262144, remaining))
                if not block:
                    break
                self.wfile.write(block)
                remaining -= len(block)

    def error(self, code, message, err_code=32):
        self.send_json({"errors": [{"message": message, "code": err_code}]}, code)

    def _read_body(self):
        # The client (HttpURLConnection) may send a chunked body (chunked) for some
        # entities; BaseHTTPRequestHandler it does not decode it automatically, so we handle it here.
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            chunks, total = [], 0
            while total <= MAX_BODY:
                line = self.rfile.readline(65536).strip()
                try:
                    size = int(line.split(b";")[0], 16)
                except Exception:
                    break
                if size <= 0:
                    # trailer headers up to an empty line
                    while True:
                        t = self.rfile.readline(65536)
                        if t in (b"\r\n", b"\n", b""):
                            break
                    break
                if total + size > MAX_BODY:
                    raise ValueError("request body too large")
                chunk = self.rfile.read(size)
                if len(chunk) != size:
                    raise ValueError("incomplete chunked body")
                chunks.append(chunk)
                total += size
                self.rfile.readline(65536)  # CRLF after each chunk
            return b"".join(chunks)
        length = safe_int(self.headers.get("Content-Length"), 0)
        if length < 0 or length > MAX_BODY:
            raise ValueError("request body too large")
        data = self.rfile.read(length) if length > 0 else b""
        if len(data) != length:
            raise ValueError("incomplete request body")
        return data

    def params(self):
        q = {k: v[0] for k, v in parse_qs(urlparse(self.path).query, keep_blank_values=True).items()}
        raw = self._read_body()
        self._raw_body = raw
        self._parts_cache = None
        ctype = self.headers.get("Content-Type") or ""
        if raw and "application/x-www-form-urlencoded" in ctype:
            for k, v in parse_qs(raw.decode("utf-8", "ignore"), keep_blank_values=True).items():
                q.setdefault(k, v[0])
        elif raw and "application/json" in ctype:
            try:
                _parsed_json = json.loads(raw.decode("utf-8", "ignore"))
                for k, v in (_parsed_json.items() if isinstance(_parsed_json, dict) else []):
                    q.setdefault(k, str(v))
            except Exception:
                pass
        elif raw and "multipart/form-data" in ctype:
            for name, filename, pct, body in self._multipart_parts():
                if filename is None:
                    q.setdefault(name, body.decode("utf-8", "ignore"))
        self._raw_len = len(raw)
        return q

    def _multipart_parts(self):
        """dechunking multipart actual: [(name, filename|None, content_type, body)].
        The client sends the image as a file part named image/banner/media with filename,
        and the text fields are parts without filename — Mixing the two up used to break
        changing the profile and cover photos."""
        if getattr(self, "_parts_cache", None) is not None:
            return self._parts_cache
        raw = getattr(self, "_raw_body", b"") or b""
        ctype = self.headers.get("Content-Type") or ""
        m = re.search(r"boundary=([^;]+)", ctype)
        parts = []
        if m and raw:
            boundary = b"--" + m.group(1).strip().strip('"').encode()
            # Split only where the boundary starts a line; the same byte
            # sequence can occur inside JPEG/MP4 payloads.
            chunks = re.split(br"(?:^|\r\n)" + re.escape(boundary) + br"(?=\r\n|--(?:\r\n|$))", raw)
            for chunk in chunks:
                if chunk in (b"", b"--", b"--\r\n", b"\r\n"):
                    continue
                if chunk.startswith(b"\r\n"):
                    chunk = chunk[2:]
                if chunk.endswith(b"\r\n"):
                    chunk = chunk[:-2]
                if chunk.endswith(b"--"):
                    chunk = chunk[:-2]
                    if chunk.endswith(b"\r\n"):
                        chunk = chunk[:-2]
                if b"\r\n\r\n" not in chunk:
                    continue
                head, body = chunk.split(b"\r\n\r\n", 1)
                head_s = head.decode("utf-8", "ignore")
                nm = re.search(r'name="([^"]+)"', head_s)
                if not nm:
                    continue
                fn = re.search(r'filename="([^"]*)"', head_s)
                ct = re.search(r"Content-Type:\s*([^\r\n]+)", head_s, re.I)
                parts.append((nm.group(1), fn.group(1) if fn else None,
                              ct.group(1).strip() if ct else "", body))
        self._parts_cache = parts
        return parts

    def _multipart_file(self, name=None):
        best = b""
        for pname, filename, pct, body in self._multipart_parts():
            if name and pname != name:
                continue
            if filename is not None or pname in ("media", "image", "banner"):
                if len(body) > len(best):
                    best = body
        return best

    def oauth_token(self, p):
        auth = self.headers.get("Authorization") or ""
        m = re.search(r'oauth_token="([^"]+)"', auth) or re.search(r'oauth_token=([^,\s]+)', auth)
        token = m.group(1) if m else None
        return token or p.get("oauth_token") or p.get("access_token")

    def auth_state(self, c, p):
        """(user, diag, token): diag safe for the log (status + user_id only).

        Issued tokens are always in the format <user_id>-<32 hex> and stored in
        sessions. We do not revive a token missing from sessions based on
        the prefix: its absence means deliberate revocation (ban/password reset/
        account deletion/logout/restoring an older backup), and reviving it would break the revocation.
        The prefix is only useful for diagnostics: legacy-unknown:<id>."""
        token = self.oauth_token(p)
        if not token:
            return None, "none", None
        row = c.execute("SELECT user_id FROM sessions WHERE token=?", (token,)).fetchone()
        if row:
            u = c.execute("SELECT * FROM users WHERE id=?", (row[0],)).fetchone()
            if u is None:
                return None, "orphan-session:%d" % row[0], token
            if is_banned(u):
                return None, "banned:%d" % u["id"], token
            return u, "known:%d" % u["id"], token
        m = re.match(r"^(\d+)-[0-9a-fA-F]{32}$", token)
        if m:
            uid = int(m.group(1))
            exists = c.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone()
            return None, "legacy-unknown:%d:%s" % (uid, "exists" if exists else "missing"), token
        return None, "unknown", token

    def me(self, c, p):
        return self.auth_state(c, p)[0]

    def log_unknown(self, method, path, p):
        safe = {k: ("<redacted>" if any(s in k.lower() for s in
                    ("password", "token", "secret", "email", "phone")) else v)
                for k, v in p.items()}
        try:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write("%s %s %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"),
                        method, path, json.dumps(safe, ensure_ascii=False)))
        except Exception:
            pass

    def tweets_query(self, c, p, where="", args=(), me_id=None, social=False, home=False):
        count = max(1, min(safe_int(p.get("count"), 50) or 50, 200))
        # Tweets from banned accounts are hidden from all timelines and search
        sql = ("SELECT * FROM tweets WHERE user_id IN"
               " (SELECT id FROM users WHERE COALESCE(banned,0)=0) " + where)
        a = list(args)
        # The actual rich timeline cursors in this client: up_cursor (newer than)
        # anddown_cursor (older than), and both in one request GAP. Without reading them,
        # every request returned the newest page, so older tweets were never delivered.
        up = safe_int(p.get("up_cursor"))
        down = safe_int(p.get("down_cursor"))
        if up > 0 and down > 0:
            # GAP: Fill in between the two ends of the gap (down < id < up)
            sql += " AND id>? AND id<?"; a += [down, up]
        elif up > 0:
            sql += " AND id>?"; a.append(up)
        elif down > 0:
            sql += " AND id<?"; a.append(down)
        if safe_int(p.get("since_id")):
            sql += " AND id>?"; a.append(safe_int(p["since_id"]))
        max_id = safe_int(p.get("max_id")) or safe_int(p.get("cursor"))
        if max_id:
            # cursor the rich timeline = the last id appeared; the next one is older than it
            sql += " AND id<?" if p.get("cursor") and not p.get("max_id") else " AND id<=?"
            a.append(max_id)
        sql += " ORDER BY id DESC LIMIT ?"
        a.append(count * 6 if (social or home) else count)
        rows = c.execute(sql, a).fetchall()
        if social or home:
            muted = muted_ids(c, me_id)
            followed = {r[0] for r in c.execute(
                "SELECT followee_id FROM follows WHERE follower_id=?",
                (me_id,))} if me_id else set()
            no_rt = {r[0] for r in c.execute(
                "SELECT followee_id FROM follows WHERE follower_id=?"
                " AND COALESCE(want_retweets,1)=0", (me_id,))} if me_id else set()
            out = []
            for t in rows:
                if not can_view_tweet(c, me_id, t):
                    continue
                if t["user_id"] in muted and t["user_id"] != me_id:
                    continue
                if home and me_id:
                    if t["user_id"] == me_id:
                        pass
                    elif t["user_id"] in followed:
                        if t["retweet_of"] and t["user_id"] in no_rt:
                            continue
                        reply_to = t["in_reply_to_user_id"] or 0
                        if reply_to and reply_to not in followed \
                                and reply_to != me_id and reply_to != t["user_id"]:
                            continue
                    else:
                        continue
                out.append(t)
                if len(out) >= count:
                    break
            return out
        return rows

    def find_user(self, c, p):
        if p.get("user_id"):
            return c.execute("SELECT * FROM users WHERE id=?", (safe_int(p["user_id"]),)).fetchone()
        if p.get("screen_name"):
            return c.execute("SELECT * FROM users WHERE screen_name=? COLLATE NOCASE",
                             (p["screen_name"].lstrip("@"),)).fetchone()
        if p.get("id"):
            try:
                return c.execute("SELECT * FROM users WHERE id=?", (int(p["id"]),)).fetchone()
            except ValueError:
                return c.execute("SELECT * FROM users WHERE screen_name=? COLLATE NOCASE",
                                 (p["id"].lstrip("@"),)).fetchone()
        return None

    def create_local_user(self, c, screen_name, name, password, email="", phone=""):
        uid = next_id(c, "user", 2001)
        c.execute("INSERT INTO users(id,screen_name,name,description,location,pw_hash,created_at,email,phone,language)"
                  " VALUES(?,?,?,?,?,?,?,?,?,?)",
                  (uid, screen_name, (name or screen_name)[:50],
                   "A local account on this device", "", hash_pw(password),
                   int(time.time()), email or "", phone or "", DEFAULT_LANG))
        # v5: No seed accounts, so no automatic follows; the account starts clean.
        return c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()

    def issue_session(self, c, u):
        token = "%d-%s" % (u["id"], secrets.token_hex(16))
        secret = secrets.token_hex(20)
        c.execute("INSERT OR REPLACE INTO sessions(token,user_id) VALUES(?,?)", (token, u["id"]))
        return token, secret

    def authenticate(self, c, identifier, password, allow_create=True):
        """Unified login verification for all client routes (xauth_password/access_token).

        Returns (user, None) or (None, (http_code, message, err_code)).
        Identifier: a username (with@ or without) or an email, case-insensitive
        and with no leading/trailing spaces. The password is exact as-is. A nonexistent account
        is created on first login (the declared local-server behavior); an existing account
        accepts only its own password. A deleted one is recreated with aID new."""
        ident = (identifier or "").strip()
        if not ident or not password:
            return None, (401, "Missing username or password", 32)
        u = None
        if "@" in ident[1:]:
            u = c.execute("SELECT * FROM users WHERE email=? COLLATE NOCASE"
                          " AND email<>''", (ident,)).fetchone()
        if u is None:
            u = c.execute("SELECT * FROM users WHERE screen_name=? COLLATE NOCASE",
                          (ident.lstrip("@"),)).fetchone()
        if u is None:
            # a name in the client's sanitized format (an account created from an old direct login)
            sn = clean_screen_name(ident)
            u = c.execute("SELECT * FROM users WHERE screen_name=? COLLATE NOCASE",
                          (sn,)).fetchone()
            if u is None:
                _renamed = c.execute(
                    "SELECT user_id FROM username_history WHERE old_name=? COLLATE NOCASE",
                    (ident.lstrip("@"),)).fetchone()
                if _renamed:
                    return None, (401, vm("renamed"), 32)
                if sn.lower() in RESERVED_USERNAMES:
                    return None, (403, vm("reserved"), 195)
                if not registration_open(c) or \
                        cfg_bool(c, "maintenance_mode", False):
                    return None, (403, "Registration is temporarily closed by the administration of "
                                  "the local server. Existing accounts log in normally.", 261)
                if len(password) < 6:
                    # New creation only (existing short-password accounts
                    # still log in above); local and hosted alike.
                    return None, (403, vm("pw_short"), 32)
                if not allow_create:
                    return None, (401, "Wrong username or password for this local "
                                  "account. If you forgot it, reset it from the "
                                  "admin panel: http://127.0.0.1:8765/admin", 32)
                u = self.create_local_user(
                    c, sn, ident, password,
                    email=ident if "@" in ident[1:] else "")
        elif not u["pw_hash"]:
            # A restored/old account with no saved password: it is not opened with any
            # password (it used to pass silently); the admin sets one for it.
            return None, (401, "This local account has no password set. "
                          "Reset it from the admin panel: "
                          "http://127.0.0.1:8765/admin", 32)
        elif not check_pw(password, u["pw_hash"]):
            return None, (401, "Wrong username or password for this local "
                          "account. If you forgot it, reset it from the "
                          "admin panel: http://127.0.0.1:8765/admin", 32)
        if is_banned(u):
            return None, (403, ban_message(u), 64)
        return u, None

    def login_response(self, c, u):
        token, secret = self.issue_session(c, u)
        # JsonLoginResponse.a(): The presence of oauth_token non-empty alone makes
        # LoginResponse type 1 (direct login) and ignores all verification fields.
        # We also explicitly declare the challenge fields as zero/empty so there is no ambiguity for
        # any parser: the verification link is explicitly empty, so no WebView.
        return {"oauth_token": token, "oauth_token_secret": secret,
                "user_id": str(u["id"]), "screen_name": u["screen_name"],
                "x_auth_expires": "0", "kdt": secrets.token_hex(10),
                "login_verification_user_id": 0,
                "login_verification_request_id": "",
                "login_verification_request_url": "",
                "login_verification_request_type": 0,
                "login_verification_request_cause": 0}


    # ---- v24 list/activity/DM helpers ----
    def find_list(self, c, p):
        lid = safe_int(p.get("list_id"))
        if lid:
            return c.execute("SELECT * FROM lists WHERE id=?", (lid,)).fetchone()
        slug = (p.get("slug") or "").strip()
        if slug:
            owner = None
            if p.get("owner_id"):
                owner = c.execute("SELECT * FROM users WHERE id=?",
                                  (safe_int(p["owner_id"]),)).fetchone()
            elif p.get("owner_screen_name"):
                owner = c.execute(
                    "SELECT * FROM users WHERE screen_name=? COLLATE NOCASE",
                    (p["owner_screen_name"].lstrip("@"),)).fetchone()
            if owner:
                row = c.execute("SELECT * FROM lists WHERE owner_id=? AND slug=?",
                                (owner["id"], slug)).fetchone()
                if row:
                    return row
                # legacy lists whose slug was never backfilled
                for r in c.execute("SELECT * FROM lists WHERE owner_id=?",
                                   (owner["id"],)).fetchall():
                    if slugify(r["name"]) == slug:
                        return r
        return None
    def list_visible(self, c, lst, me_id):
        if lst is None:
            return False
        if (lst["mode"] or "public") != "private":
            return True
        return bool(me_id and lst["owner_id"] == me_id)
    def activity_items(self, c, me, me_id, kind, p):
        """Activity array items: mentions/replies/likes/RTs/follows."""
        if not me:
            return []
        muted = muted_ids(c, me_id)
        followed = {r[0] for r in c.execute(
            "SELECT followee_id FROM follows WHERE follower_id=?", (me_id,))}
        items = []
        def add(action, event, ts, pos, sources, targets, tobjs):
            src = [u for u in sources if u and u["id"] not in muted
                   and not is_banned(u)]
            if not src:
                return
            items.append({
                "action": action, "event": event,
                "created_at": tw_date(ts or int(time.time())),
                "max_position": int(pos), "min_position": int(pos),
                "sources": [user_obj(c, u, me_id) for u in src],
                "targets": [user_obj(c, u, me_id) for u in targets if u],
                "target_objects": tobjs,
                "sources_size": len(src)})
        def user(uid):
            return c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
        if kind == "about_me":
            # likes / RTs / replies / mentions of me, follows of me
            for t in c.execute(
                    "SELECT t.* FROM tweets t WHERE t.user_id=? ORDER BY t.id DESC"
                    " LIMIT 100", (me_id,)).fetchall():
                for f in c.execute(
                        "SELECT user_id, COALESCE(created_at,0) FROM favorites"
                        " WHERE tweet_id=? AND user_id<>?", (t["id"], me_id)).fetchall():
                    add("favorite", "favorite", f[1] or t["created_at"],
                        t["id"], [user(f[0])], [me], [tweet_obj(c, t, me_id)])
                for rt in c.execute(
                        "SELECT * FROM tweets WHERE retweet_of=? AND user_id<>?",
                        (t["id"], me_id)).fetchall():
                    if can_view_tweet(c, me_id, rt):
                        add("retweet", "retweet", rt["created_at"], rt["id"],
                            [user(rt["user_id"])], [me], [tweet_obj(c, t, me_id)])
            for t in c.execute(
                    "SELECT * FROM tweets WHERE user_id<>? AND retweet_of=0"
                    " ORDER BY id DESC LIMIT 300", (me_id,)).fetchall():
                if not can_view_tweet(c, me_id, t):
                    continue
                if t["in_reply_to_user_id"] == me_id:
                    add("reply", "reply", t["created_at"], t["id"],
                        [user(t["user_id"])], [me], [tweet_obj(c, t, me_id)])
                else:
                    ents = entities_for(clean_media_text(t["text"], []), c)
                    if any(mn["id"] == me_id for mn in ents["user_mentions"]):
                        add("mention", "mention", t["created_at"], t["id"],
                            [user(t["user_id"])], [me], [tweet_obj(c, t, me_id)])
            for (fid,) in c.execute(
                    "SELECT follower_id FROM follows WHERE followee_id=?",
                    (me_id,)).fetchall():
                if fid != me_id:
                    add("follow", "follow", int(time.time()), fid,
                        [user(fid)], [me], [])
        else:  # by_friends: followed users' actions
            for t in c.execute(
                    "SELECT * FROM tweets WHERE retweet_of=0 ORDER BY id DESC"
                    " LIMIT 300").fetchall():
                if t["user_id"] not in followed or not can_view_tweet(c, me_id, t):
                    continue
                add("tweet", "tweet", t["created_at"], t["id"],
                    [user(t["user_id"])], [], [tweet_obj(c, t, me_id)])
            for f in c.execute(
                    "SELECT user_id,tweet_id,COALESCE(created_at,0) FROM favorites"
                    " ORDER BY created_at DESC LIMIT 100").fetchall():
                if f[0] in followed:
                    t = c.execute("SELECT * FROM tweets WHERE id=?",
                                  (f[1],)).fetchone()
                    if t and can_view_tweet(c, me_id, t):
                        add("favorite", "favorite", f[2] or t["created_at"],
                            t["id"], [user(f[0])], [user(t["user_id"])],
                            [tweet_obj(c, t, me_id)])
        # filters: following / verified / mention-only basics
        filt = str(p.get("filters") or p.get("filter") or "").lower()
        if "mention" in filt:
            items = [i for i in items if i["action"] in ("mention", "reply")]
        if "verified" in filt:
            items = [i for i in items
                     if i["sources"] and i["sources"][0].get("verified")]
        items.sort(key=lambda i: -i["max_position"])
        count = max(1, min(safe_int(p.get("count"), 50) or 50, 200))
        return items[:count]
    def activity_route(self, c, p, me, me_id, norm):
        if not me:
            return self.error(401, vm("auth"), 89)
        kind = "about_me" if norm.endswith("about_me") else "by_friends"
        items = self.activity_items(c, me, me_id, kind, p)
        if kind == "about_me" and items:
            c.execute("INSERT OR REPLACE INTO activity_read(user_id,pos,ts)"
                      " VALUES(?,?,?)",
                      (me_id, items[0]["max_position"], int(time.time())))
        return self.send_json(items)
    def do_block(self, c, me_id, target_id):
        """Block severs follows + pending requests both ways."""
        c.execute("INSERT OR IGNORE INTO blocks(user_id,target_id) VALUES(?,?)",
                  (me_id, target_id))
        c.execute("DELETE FROM follows WHERE (follower_id=? AND followee_id=?)"
                  " OR (follower_id=? AND followee_id=?)",
                  (me_id, target_id, target_id, me_id))
        c.execute("DELETE FROM follow_requests WHERE (requester_id=?"
                  " AND target_id=?) OR (requester_id=? AND target_id=?)",
                  (me_id, target_id, target_id, me_id))
    def dm_conv_of(self, d):
        cid = _col(d, "conversation_id", "") or ""
        if cid:
            return cid
        return "%d-%d" % tuple(sorted((d["sender_id"], d["recipient_id"])))
    def dm_participant_ids(self, c, conv_id):
        rows = c.execute("SELECT user_id FROM dm_participants WHERE conv_id=?",
                         (conv_id,)).fetchall()
        if rows:
            return [r[0] for r in rows]
        ids = [safe_int(x) for x in re.findall(r"\d+", conv_id or "")]
        return ids[:2] if len(ids) >= 2 else []
    def dm_conversation_obj(self, c, conv_id, me_id, rows):
        part_ids = self.dm_participant_ids(c, conv_id)
        meta = c.execute("SELECT * FROM dm_conversations WHERE id=?",
                         (conv_id,)).fetchone()
        is_group = len(part_ids) > 2 or bool(meta and _col(meta, "created_by", 0)
                                             and len(part_ids) != 2)
        last = rows[0] if rows else None
        prow = c.execute("SELECT * FROM dm_participants WHERE conv_id=?"
                         " AND user_id=?", (conv_id, me_id)).fetchone() if me_id else None
        return {
            "conversation_id": conv_id,
            "type": "GROUP_DM" if is_group else "ONE_TO_ONE",
            "sort_timestamp": str((last["created_at"] * 1000) if last
                                  else int(_col(meta, "sort_ts", 0) or 0) * 1000),
            "sort_event_id": str(last["id"]) if last else "0",
            "min_entry_id": str(rows[-1]["id"]) if rows else "0",
            "min_event_id": str(rows[-1]["id"]) if rows else "0",
            "last_readable_event_id": str(last["id"]) if last else "0",
            "created_by_user_id": str(_col(meta, "created_by", 0) or
                                      (part_ids[0] if part_ids else 0)),
            "notifications_disabled": bool(_col(prow, "notifications_disabled", 0)),
            "read_only": False,
            "last_read_event_id": str(_col(prow, "last_read_event_id", 0) or 0),
            "name": _col(meta, "name", "") or "",
            "title": _col(meta, "name", "") or "",
            "participants": [{"user_id": str(uid)} for uid in part_ids],
            "avatar_image_https": None,
        }
    def dm_entry(self, c, d, me_id=None):
        conv = self.dm_conv_of(d)
        _ids = [x for x in (_col(d, "media_ids", "") or "").split(",") if x.strip()]
        _clean = clean_media_text(d["text"], _ids)
        _ents = entities_for(_clean, c)
        _attachment = None
        if _ids:
            _ent = media_entity(c, _ids[0], _clean,
                                "https://pic.local/%s" % _ids[0],
                                _utf16_len(_clean))
            _ents["media"] = [_ent]
            _key = "video" if _ent.get("type") == "video" else "photo"
            _attachment = {_key: _ent}
        _tweet_id = _col(d, "attachment_tweet_id", 0) or 0
        if _tweet_id:
            _t = c.execute("SELECT * FROM tweets WHERE id=?",
                           (_tweet_id,)).fetchone()
            if _t and can_view_tweet(c, me_id, _t):
                _attachment = {"tweet": tweet_obj(c, _t, me_id)}
        _md = {"id": str(d["id"]), "time": str(d["created_at"] * 1000),
               "sender_id": str(d["sender_id"]),
               "recipient_id": str(d["recipient_id"]),
               "text": _clean, "entities": _ents}
        if _attachment:
            _md["attachment"] = _attachment
        return {"message": {
            "id": str(d["id"]), "conversation_id": conv,
            "request_id": str(_col(d, "request_id", "") or d["id"]),
            "affects_sort": True, "message_data": _md}}
    def dm_visible_rows(self, c, me_id, conv_id=None, p=None):
        p = p or {}
        count = max(1, min(safe_int(p.get("count"), 50) or 50, 200))
        max_id = safe_int(p.get("max_id") or p.get("cursor"))
        hidden_convs = {r[0] for r in c.execute(
            "SELECT conv_id FROM dm_hidden WHERE user_id=?", (me_id,))}
        hidden_msgs = {r[0] for r in c.execute(
            "SELECT dm_id FROM dm_hidden_msgs WHERE user_id=?", (me_id,))}
        rows = c.execute(
            "SELECT d.* FROM dms d JOIN users su ON su.id=d.sender_id"
            " AND COALESCE(su.banned,0)=0 ORDER BY d.id DESC LIMIT 1000").fetchall()
        out = []
        for d in rows:
            cid = self.dm_conv_of(d)
            if conv_id and cid != conv_id:
                continue
            if d["id"] in hidden_msgs:
                continue
            if not conv_id and cid in hidden_convs:
                continue
            parts = self.dm_participant_ids(c, cid)
            if me_id not in parts and d["sender_id"] != me_id \
                    and d["recipient_id"] != me_id:
                continue
            if max_id and d["id"] >= max_id:
                continue
            out.append(d)
        has_more = len(out) > count
        return out[:count], has_more
    def dm_payload(self, c, me_id, rows, has_more=False, envelope=None):
        users, conv_rows = {}, {}
        for d in rows:
            cid = self.dm_conv_of(d)
            conv_rows.setdefault(cid, []).append(d)
            for uid in self.dm_participant_ids(c, cid) + [d["sender_id"],
                                                           d["recipient_id"]]:
                if uid and str(uid) not in users:
                    u = c.execute("SELECT * FROM users WHERE id=?",
                                  (uid,)).fetchone()
                    if u:
                        users[str(uid)] = user_obj(c, u, me_id)
        convs = {cid: self.dm_conversation_obj(c, cid, me_id, rs)
                 for cid, rs in conv_rows.items()}
        entries = [self.dm_entry(c, d, me_id) for d in rows]
        _last_seen = 0
        if me_id:
            _u = c.execute("SELECT dm_last_seen FROM users WHERE id=?",
                           (me_id,)).fetchone()
            _last_seen = (_u[0] if _u else 0) or 0
        inner = {"entries": entries, "users": users, "conversations": convs,
                 "status": "HAS_MORE" if has_more else "AT_END",
                 "min_entry_id": str(rows[-1]["id"]) if rows else "0",
                 "max_entry_id": str(rows[0]["id"]) if rows else "0",
                 "cursor": str(rows[-1]["id"]) if rows and has_more else "",
                 "last_seen_event_id": str(_last_seen)}
        if envelope == "user_inbox":
            out = {"user_inbox": inner}
        elif envelope == "conversation":
            out = {"conversation": inner}
        else:
            out = {}
        # legacy flat keys kept alongside (older parser paths)
        timeline = {"status": inner["status"],
                    "min_entry_id": inner["min_entry_id"],
                    "max_entry_id": inner["max_entry_id"],
                    "cursor": inner["cursor"]}
        out.update({"inbox_timeline": timeline,
                    "conversation_timeline": timeline,
                    "inbox_timelines": {"trusted": timeline,
                                        "untrusted": timeline},
                    "entries": entries, "users": users,
                    "conversations": convs})
        return out
    def list_obj(self, c, lst, me_id=None):
        owner = c.execute("SELECT * FROM users WHERE id=?", (lst["owner_id"],)).fetchone()
        members = c.execute("SELECT COUNT(*) FROM list_members WHERE list_id=?",
                            (lst["id"],)).fetchone()[0]
        subscribers = c.execute("SELECT COUNT(*) FROM list_subscribers WHERE list_id=?",
                                (lst["id"],)).fetchone()[0]
        subscribed = bool(me_id and c.execute(
            "SELECT 1 FROM list_subscribers WHERE list_id=? AND user_id=?",
            (lst["id"], me_id)).fetchone())
        return {"id": lst["id"], "id_str": str(lst["id"]), "name": lst["name"],
                "uri": "/%s/lists/%s" % (owner["screen_name"] if owner else "local",
                                         _col(lst, "slug", "") or slugify(lst["name"])),
                "subscriber_count": subscribers, "member_count": members, "mode": lst["mode"],
                "description": lst["description"] or "",
                "slug": _col(lst, "slug", "") or slugify(lst["name"]),
                "full_name": "@%s/%s" % (owner["screen_name"] if owner else "local",
                                         _col(lst, "slug", "") or slugify(lst["name"])),
                "created_at": tw_date(lst["created_at"]), "following": subscribed,
                "user": user_obj(c, owner, me_id) if owner else {}}

    # ---- Processing ----
    def do_GET(self): self.handle_req()
    def do_POST(self): self.handle_req()
    def do_HEAD(self): self.handle_req()
    def do_PUT(self): self.handle_req()
    def do_DELETE(self): self.handle_req()

    # ---- v6: Browser admin interface (/admin) ----
    def send_html(self, body, code=200, headers=None):
        self._status = code
        data = body.encode("utf-8") if isinstance(body, str) else body
        self.send_response(code)
        self.send_header("Content-Type", "text/html; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("X-Frame-Options", "DENY")
        self.send_header("Referrer-Policy", "no-referrer")
        for k, v in (headers or {}).items():
            self.send_header(k, v)
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        if self.command != "HEAD":
            self.wfile.write(data)

    def admin_page(self, title, inner):
        return ("<!DOCTYPE html><html dir=ltr lang=en><head><meta charset=utf-8>"
                "<meta name=viewport content='width=device-width,initial-scale=1'>"
                "<title>%s — Local Twitter Admin</title><style>"
                "body{font-family:sans-serif;background:#e8f5fd;margin:0;padding:16px;color:#14171a}"
                ".card{background:#fff;border-radius:12px;padding:16px;margin:0 auto 14px;max-width:980px;"
                "box-shadow:0 1px 4px rgba(0,0,0,.12)}h1{font-size:20px}h2{font-size:16px}"
                "table{width:100%%;border-collapse:collapse;font-size:14px}"
                "td,th{padding:8px 6px;border-bottom:1px solid #e1e8ed;text-align:left;vertical-align:top}"
                "input,textarea{padding:8px;border:1px solid #ccd6dd;border-radius:8px;margin:2px}"
                "button,.btn{background:#1da1f2;color:#fff;border:0;border-radius:999px;"
                "padding:7px 14px;cursor:pointer;text-decoration:none;display:inline-block;font-size:13px}"
                "button.danger{background:#e0245e}button.gray{background:#657786}"
                "form.inline{display:inline}.msg{background:#e6f7e6;border:1px solid #8fd18f;"
                "padding:10px;border-radius:8px}.err{background:#fde8ec;border:1px solid #f2a3b5;"
                "padding:10px;border-radius:8px}.muted{color:#657786;font-size:13px}"
                ".stats{display:flex;gap:10px;flex-wrap:wrap}.stat{background:#f5f8fa;"
                "border-radius:10px;padding:10px 16px;text-align:center}.stat b{font-size:20px;display:block}"
                "img.av{width:40px;height:40px;border-radius:50%%;vertical-align:middle}"
                "</style></head><body>%s</body></html>" % (html.escape(title), inner))

    def admin_session(self):
        cookie = self.headers.get("Cookie") or ""
        m = re.search(r"admin_session=([A-Za-z0-9_-]+)", cookie)
        if not m:
            return None, None
        sess = ADMIN_SESSIONS.get(m.group(1))
        if not sess or sess["exp"] < time.time():
            ADMIN_SESSIONS.pop(m.group(1), None)
            return None, None
        return m.group(1), sess

    def admin_redirect(self, loc):
        self._status = 303
        self.send_response(303)
        self.send_header("Location", loc)
        self.send_header("Content-Length", "0")
        self.end_headers()

    def tweet_admin_controls(self, c, t, csrf, back):
        esc = html.escape
        real_fav = c.execute("SELECT COUNT(*) FROM favorites WHERE tweet_id=?",
                             (t["id"],)).fetchone()[0]
        real_rt = c.execute("SELECT COUNT(*) FROM tweets WHERE retweet_of=?",
                            (t["id"],)).fetchone()[0]
        disp_fav = max(0, real_fav + (t["admin_fav_base"] if "admin_fav_base" in t.keys() else 0))
        disp_rt = max(0, real_rt + (t["admin_rt_base"] if "admin_rt_base" in t.keys() else 0))
        au = c.execute("SELECT screen_name,pinned_tweet_id FROM users WHERE id=?",
                       (t["user_id"],)).fetchone()
        pinned = bool(au and au[1] == t["id"])
        hid = ("<input type=hidden name=csrf value=%s>"
               "<input type=hidden name=user_id value=%d>"
               "<input type=hidden name=tweet_id value=%d>"
               "<input type=hidden name=back value=\"%s\">"
               % (csrf, t["user_id"], t["id"], esc(back, quote=True)))
        return (
            "<div class=muted>@%s · %s%s</div>"
            "<form class=inline method=post action=/admin/action>%s"
            "<input type=hidden name=action value=set_counts>"
            "❤ <input type=number name=fav_target value=%d min=0 style='width:90px'>"
            " (actual %d) 🔁 <input type=number name=rt_target value=%d min=0 style='width:90px'>"
            " (actual %d) <button>Set counts</button></form><br>"
            "<form class=inline method=post action=/admin/action>%s"
            "<input type=hidden name=action value=edit_tweet>"
            "<textarea name=text rows=2 cols=40>%s</textarea>"
            "<button class=gray>Edit text</button></form> "
            "<form class=inline method=post action=/admin/action>%s"
            "<input type=hidden name=action value=%s>"
            "<button class=gray>%s</button></form> "
            "<form class=inline method=post action=/admin/action "
            "onsubmit=\"return confirm('Delete this tweet?')\">%s"
            "<input type=hidden name=action value=delete_tweet>"
            "<button class=danger>Delete</button></form>"
            % (esc(au[0] if au else "?"), tw_date(t["created_at"]),
               " · 📌 Pinned" if pinned else "", hid, disp_fav, real_fav,
               disp_rt, real_rt, hid, esc(t["text"] or ""), hid,
               "unpin_tweet" if pinned else "pin_tweet",
               "Unpin" if pinned else "📌 Pin", hid))

    def admin_route(self, path, p):
        # locally: localhost only. Hosting: the admin password is the gate.
        if not HOSTED and self.client_address[0] not in ("127.0.0.1", "::1"):
            return self.send_html(self.admin_page("Forbidden",
                "<div class=card><h1>⛔ The admin panel is accessible from the same device only</h1></div>"), 403)
        from urllib.parse import quote as _q
        with db() as _c:
            expire_bans(_c)
            publish_due_scheduled(_c)
        msg = p.get("msg") or ""
        flash = ("<div class=card><div class=msg>%s</div></div>" % html.escape(msg)) if msg else ""
        with db() as c:
            admin_hash = get_setting(c, "admin_pw_hash")
        token, sess = self.admin_session()

        if path == "/admin/setup" and self.command == "POST":
            if HOSTED:
                return self.send_html(self.admin_page("Forbidden",
                    "<div class=card><h1>⛔ In hosting mode, the admin password is set from the environment variable TW_ADMIN_PASSWORD (12 characters minimum) in the hosting settings, not from the browser.</h1></div>"), 403)
            if admin_hash:
                return self.admin_redirect("/admin")
            pw = p.get("password") or ""
            if len(pw) < 6 or pw != (p.get("confirm") or ""):
                return self.send_html(self.admin_page("Admin setup",
                    "<div class=card><div class=err>Password 6 characters at least, and they must match.</div>"
                    "<p><a href=/admin>Back</a></p></div>"))
            with db() as c:
                c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('admin_pw_hash',?)",
                          (hash_pw(pw),))
            schedule_backup()
            return self.admin_redirect("/admin?msg=" + _q("The admin password has been created; log in with it."))
        if path == "/admin/login" and self.command == "POST":
            pw = p.get("password") or ""
            env_pw = admin_env_password()
            if (env_pw and hmac.compare_digest(pw, env_pw)) or \
                    (not env_pw and admin_hash and check_pw(pw, admin_hash)):
                token = secrets.token_urlsafe(32)
                ADMIN_SESSIONS[token] = {"exp": time.time() + 12 * 3600,
                                         "csrf": secrets.token_urlsafe(24)}
                self._status = 303
                self.send_response(303)
                self.send_header("Location", "/admin")
                self.send_header("Set-Cookie",
                    "admin_session=%s; Path=/admin; HttpOnly; SameSite=Strict; Max-Age=43200%s"
                    % (token, "; Secure" if HOSTED else ""))
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            time.sleep(0.5)
            return self.send_html(self.admin_page("Admin login",
                "<div class=card><div class=err>Incorrect admin password.</div>"
                "<p><a href=/admin>Try again</a></p></div>"), 401)
        if HOSTED and not admin_hash and not admin_env_password():
            return self.send_html(self.admin_page("Admin setup",
                "<div class=card><h1>⛔ Admin panel locked</h1>"
                "<p>In public hosting mode, the panel does not open until you set "
                "<code>TW_ADMIN_PASSWORD</code> (12 characters minimum) in the environment variables of "
                "the hosting service, then reload the app.</p></div>"), 403)
        if not admin_hash and not admin_env_password():
            return self.send_html(self.admin_page("Admin setup", flash +
                "<div class=card><h1>🐦 Local Twitter Admin " + SERVER_VERSION + "</h1>"
                "<p>First time: set an admin password (for the panel only, not your account password).</p>"
                "<form method=post action=/admin/setup>"
                "<input type=password name=password placeholder='Admin password' required><br>"
                "<input type=password name=confirm placeholder='Re-enter it' required><br>"
                "<button>Create and enter the panel</button></form>"
                "<p class=muted>Forgot it later? In Termux: "
                "<code>python twitter_local_server_en.py --reset-admin-password</code></p></div>"))
        if not sess:
            return self.send_html(self.admin_page("Admin login", flash +
                "<div class=card><h1>🐦 Local Twitter Admin " + SERVER_VERSION + "</h1>"
                "<form method=post action=/admin/login>"
                "<input type=password name=password placeholder='Admin password' required>"
                "<button>Login</button></form>"
                "<p class=muted>Forgot it? In Termux: "
                "<code>python twitter_local_server_en.py --reset-admin-password</code></p></div>"))
        csrf = sess["csrf"]
        def csrf_ok():
            return hmac.compare_digest(p.get("csrf") or "", csrf)
        if self.command == "POST" and not csrf_ok():
            return self.send_html(self.admin_page("Error",
                "<div class=card><div class=err>Invalid security token; reload the page.</div></div>"), 403)

        if path == "/admin/logout" and self.command == "POST":
            ADMIN_SESSIONS.pop(token, None)
            self._status = 303
            self.send_response(303)
            self.send_header("Location", "/admin")
            self.send_header("Set-Cookie", "admin_session=; Path=/admin; Max-Age=0; HttpOnly")
            self.send_header("Content-Length", "0")
            self.end_headers()
            return
        if path == "/admin/backup" and self.command == "GET":
            data = make_backup_bytes()
            fn = "twitter75-backup-%s.zip" % time.strftime("%Y%m%d-%H%M%S")
            return self.send_bytes(data, "application/zip",
                {"Content-Disposition": "attachment; filename=%s" % fn})
        if path == "/admin/import" and self.command == "POST":
            if p.get("confirm") != "yes":
                return self.admin_redirect("/admin?msg=" + _q("The backup was not restored: enable replacement confirmation first."))
            data = self._multipart_file("backup")
            if not data:
                return self.admin_redirect("/admin?msg=" + _q("The backup file was not received."))
            ok, message = restore_backup_bytes(data)
            if ok:
                schedule_backup()
            return self.admin_redirect("/admin?msg=" + _q(message))
        if path == "/admin/action" and self.command == "POST":
            action = p.get("action") or ""
            uid = safe_int(p.get("user_id"))
            tid = safe_int(p.get("tweet_id"))
            done = "Done."
            immediate_backup = False
            with db() as c:
                u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None
                if action == "verify" and u:
                    c.execute("UPDATE users SET verified=1 WHERE id=?", (uid,))
                    done = "Verified @%s ✅ The badge will appear in the app." % u["screen_name"]
                elif action == "unverify" and u:
                    c.execute("UPDATE users SET verified=0 WHERE id=?", (uid,))
                    done = "Verification removed for @%s." % u["screen_name"]
                elif action == "ban" and u and safe_int(p.get("duration_hours")) < 0:
                    done = "Ban duration cannot be negative."
                elif action == "ban" and u:
                    hours = safe_int(p.get("duration_hours"))
                    until = int(time.time()) + hours * 3600 if hours > 0 else 0
                    reason = (p.get("reason") or "").strip()[:200]
                    c.execute("UPDATE users SET banned=1, ban_until=?, ban_reason=?"
                              " WHERE id=?", (until, reason, uid))
                    c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
                    done = ("Banned @%s 🚫 %s%s. their sessions have been terminated; they cannot log in, and "
                            "their tweets will not appear while banned."
                            % (u["screen_name"],
                               ("until " + time.strftime("%Y-%m-%d %H:%M",
                                time.localtime(until))) if until else "permanently",
                               (" — Reason: " + reason) if reason else ""))
                elif action == "unban" and u:
                    c.execute("UPDATE users SET banned=0, ban_until=0, ban_reason=''"
                              " WHERE id=?", (uid,))
                    done = "Ban lifted for @%s manually." % u["screen_name"]
                elif action == "restrict" and u and (p.get("scope") or "posting") \
                        not in ("posting", "media", "both"):
                    done = "Invalid restriction scope."
                elif action == "restrict" and u:
                    hours = max(1, safe_int(p.get("duration_hours"), 24))
                    until = int(time.time()) + hours * 3600
                    scope = p.get("scope") or "posting"
                    reason = (p.get("reason") or "").strip()[:200]
                    if scope in ("posting", "both"):
                        c.execute("UPDATE users SET restrict_until=?, restrict_reason=?"
                                  " WHERE id=?", (until, reason, uid))
                    if scope in ("media", "both"):
                        c.execute("UPDATE users SET media_restrict_until=?, restrict_reason=?"
                                  " WHERE id=?", (until, reason, uid))
                    done = ("Restricted @%s (%s) until %s.%s can log in and read normally."
                            % (u["screen_name"],
                               {"posting": "posting", "media": "media"}.get(scope, "posting and media"),
                               time.strftime("%Y-%m-%d %H:%M", time.localtime(until)),
                               (" Reason: " + reason) if reason else ""))
                elif action == "unrestrict" and u:
                    c.execute("UPDATE users SET restrict_until=0,"
                              " media_restrict_until=0, restrict_reason='' WHERE id=?",
                              (uid,))
                    done = "Restriction lifted from @%s." % u["screen_name"]
                elif action == "edit" and u:
                    if (p.get("name") or "").strip():
                        c.execute("UPDATE users SET name=? WHERE id=?",
                                  (p["name"].strip()[:50], uid))
                    c.execute("UPDATE users SET description=?, location=?, url=? WHERE id=?",
                              ((p.get("description") or "")[:160],
                               (p.get("location") or "")[:30],
                               (p.get("url") or "").strip()[:100], uid))
                    done = "Profile updated for @%s." % u["screen_name"]
                elif action == "reset_password" and u:
                    new = p.get("new_password") or ""
                    if len(new) < 6:
                        done = "New password 6 characters at least."
                    else:
                        c.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_pw(new), uid))
                        c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
                        done = "Password reset for @%s." % u["screen_name"]
                elif action == "delete_user" and u:
                    if p.get("confirm") != "yes":
                        done = "The account was not deleted: confirmation is required."
                    else:
                        sn = u["screen_name"]
                        delete_user_cascade(c, uid)
                        immediate_backup = True
                        done = "Deleted the account @%s and all its content." % sn
                elif action == "delete_all_users":
                    # Explicit double confirmation: a confirmation checkbox + typing the phrase
                    if p.get("confirm") != "yes" or \
                            (p.get("confirm_text") or "").strip() != "Delete all accounts":
                        done = ("Nothing was deleted: tick the confirmation checkbox and type "
                                "«Delete all accounts» exactly.")
                    else:
                        n = delete_all_accounts(c)
                        immediate_backup = True
                        done = ("All accounts have been deleted (%d) and all their content. "
                                "The admin password remains; create a new account "
                                "from the app." % n)
                elif action == "set_counts" and tid:
                    # The admin enters the target displayed count; we store a base of =
                    # target - actual now, so a real like adds on top of it.
                    t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    if t and t["retweet_of"]:
                        tid = t["retweet_of"]
                        t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    if t:
                        real_fav = c.execute("SELECT COUNT(*) FROM favorites WHERE tweet_id=?",
                                             (tid,)).fetchone()[0]
                        real_rt = c.execute("SELECT COUNT(*) FROM tweets WHERE retweet_of=?",
                                            (tid,)).fetchone()[0]
                        fav_t = (max(0, min(safe_int(p.get("fav_target")), 999999999))
                                 if (p.get("fav_target") or "").strip() != ""
                                 else real_fav + (_col(t, "admin_fav_base", 0) or 0))
                        rt_t = (max(0, min(safe_int(p.get("rt_target")), 999999999))
                                if (p.get("rt_target") or "").strip() != ""
                                else real_rt + (_col(t, "admin_rt_base", 0) or 0))
                        c.execute("UPDATE tweets SET admin_fav_base=?, admin_rt_base=?"
                                  " WHERE id=?", (fav_t - real_fav, rt_t - real_rt, tid))
                        uid = t["user_id"]
                        done = ("Tweet counts have been set: ❤ %d (actual %d) · 🔁 %d "
                                "(actual %d). Real engagement adds on top of them."
                                % (fav_t, real_fav, rt_t, real_rt))
                    else:
                        done = "Tweet not found."
                elif action == "edit_tweet" and tid:
                    t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    new_text = (p.get("text") or "").strip()
                    if t and t["retweet_of"]:
                        done = "This is a retweet; edit the original tweet."
                    elif t and (new_text or t["media_ids"]):
                        c.execute("UPDATE tweets SET text=? WHERE id=?",
                                  (new_text[:1000], tid))
                        # Retweet texts are frozen copies: rebuild them
                        au = c.execute("SELECT screen_name FROM users WHERE id=?",
                                       (t["user_id"],)).fetchone()
                        c.execute("UPDATE tweets SET text=? WHERE retweet_of=?",
                                  ("RT @%s: %s" % (au[0] if au else "local", clean_media_text(new_text, [x for x in (t["media_ids"] or "").split(",") if x.strip()])), tid))
                        uid = t["user_id"]
                        done = "Tweet edited."
                    else:
                        done = "Empty text or tweet not found."
                elif action in ("pin_tweet", "unpin_tweet") and tid:
                    t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    if t:
                        uid = t["user_id"]
                        c.execute("UPDATE users SET pinned_tweet_id=? WHERE id=?",
                                  (tid if action == "pin_tweet" else 0, uid))
                        done = "Tweet pinned to the profile." if action == "pin_tweet" \
                            else "Tweet unpinned."
                elif action in ("post_as", "schedule_post") and u:
                    text = (p.get("text") or "").strip()
                    if is_banned(u):
                        done = "The account is banned; lift the ban first so a hidden tweet is not posted."
                    elif not text:
                        done = "Write the tweet text first."
                    elif action == "post_as" and posting_gate(c, text, me=u):
                        done = posting_gate(c, text, me=u)[1]
                    elif action == "post_as":
                        new_id = next_id(c, "tweet", 700000000000000001)
                        c.execute("INSERT INTO tweets(id,user_id,text,created_at)"
                                  " VALUES(?,?,?,?)",
                                  (new_id, uid, text[:1000], int(time.time())))
                        done = "Tweet posted as @%s." % u["screen_name"]
                    else:
                        mins = max(1, min(safe_int(p.get("delay_minutes"), 60), 525600))
                        c.execute("INSERT INTO scheduled_tweets(user_id,text,publish_at,created_at)"
                                  " VALUES(?,?,?,?)",
                                  (uid, text[:1000], int(time.time()) + mins * 60,
                                   int(time.time())))
                        done = ("Tweet scheduled as @%s in %d minute(s) (it will be posted at the first "
                                "request after its scheduled time, even if the server was stopped at that time)."
                                % (u["screen_name"], mins))
                elif action == "cancel_schedule":
                    sid = safe_int(p.get("schedule_id"))
                    c.execute("DELETE FROM scheduled_tweets WHERE id=?", (sid,))
                    done = "Scheduled tweet cancelled."
                elif action == "set_user_counts" and u:
                    real_f = c.execute("SELECT COUNT(*) FROM follows WHERE followee_id=?",
                                       (uid,)).fetchone()[0]
                    real_g = c.execute("SELECT COUNT(*) FROM follows WHERE follower_id=?",
                                       (uid,)).fetchone()[0]
                    f_t = (max(0, min(safe_int(p.get("followers_target")), 999999999))
                           if (p.get("followers_target") or "").strip() != ""
                           else real_f + (_col(u, "admin_followers_base", 0) or 0))
                    g_t = (max(0, min(safe_int(p.get("following_target")), 999999999))
                           if (p.get("following_target") or "").strip() != ""
                           else real_g + (_col(u, "admin_following_base", 0) or 0))
                    c.execute("UPDATE users SET admin_followers_base=?,"
                              " admin_following_base=? WHERE id=?",
                              (f_t - real_f, g_t - real_g, uid))
                    done = ("Counts set for @%s displayed: %d followers (real %d) · "
                            "%d following (real %d)." % (u["screen_name"], f_t, real_f, g_t, real_g))
                elif action == "change_identity" and u:
                    sn = (p.get("screen_name") or "").strip().lstrip("@")
                    em = (p.get("email") or "").strip()
                    if not re.match(r"^[A-Za-z0-9_]{1,15}$", sn):
                        done = "Username: letters, numbers, and underscores only (1-15)."
                    elif c.execute("SELECT 1 FROM users WHERE screen_name=? COLLATE NOCASE AND id<>?",
                                   (sn, uid)).fetchone():
                        done = "Username @%s is already used by another account." % sn
                    elif em and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", em):
                        done = "Invalid email format."
                    elif em and c.execute("SELECT 1 FROM users WHERE email=? COLLATE NOCASE"
                                          " AND email<>'' AND id<>?", (em, uid)).fetchone():
                        done = "The email is already used by another account."
                    elif sn.lower() in RESERVED_USERNAMES and sn.lower() != u["screen_name"].lower():
                        done = "That username is reserved."
                    else:
                        record_username_change(c, uid, u["screen_name"], sn)
                        c.execute("UPDATE users SET screen_name=?, email=? WHERE id=?",
                                  (sn, em, uid))
                        done = ("Account identity updated to @%s. The current session remains, "
                                "and the next login will use the new username/email." % sn)
                elif action == "save_settings":
                    for k in ("registration_open", "posting_open", "media_open",
                              "maintenance_mode"):
                        set_setting(c, k, "1" if p.get(k) == "yes" else "0")
                    set_setting(c, "maintenance_msg", (p.get("maintenance_msg") or "")[:200])
                    if "server_name" in p:
                        set_setting(c, "server_name",
                                    clean_server_text(p.get("server_name"), 80))
                    if "server_description" in p:
                        set_setting(c, "server_description",
                                    clean_server_text(p.get("server_description"), 300))
                    set_setting(c, "max_tweet_len",
                                max(0, min(safe_int(p.get("max_tweet_len")), 10000)))
                    set_setting(c, "banned_words", (p.get("banned_words") or "")[:2000])
                    done = "General posting settings saved."
                elif action == "delete_tweet" and tid:
                    t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    if t:
                        c.execute("DELETE FROM favorites WHERE tweet_id=?", (tid,))
                        c.execute("DELETE FROM tweets WHERE id=? OR retweet_of=?", (tid, tid))
                        done = "Tweet deleted."
                else:
                    done = "Unknown action or account not found."
                admin_log_add(c, action, done)
            if immediate_backup:
                # Immediately after the transaction commits: the copy beside the server reflects
                # the deletion so accounts are not unintentionally restored from an old backup
                with LOCK:
                    write_backup_file()
            else:
                schedule_backup()
            back = re.sub(r"[\r\n\x00-\x1f\x7f]", "", p.get("back") or "")
            if not re.match(r"^/admin(?:/[A-Za-z0-9_/-]*)?$", back):
                back = "/admin/user/%d" % uid if (uid and action in
                        ("edit", "reset_password", "delete_tweet", "set_counts",
                         "edit_tweet", "pin_tweet", "unpin_tweet", "post_as",
                         "schedule_post", "set_user_counts", "change_identity")) \
                    else "/admin"
            return self.admin_redirect(back + "?msg=" + _q(done))

        m = re.match(r"^/admin/user/(\d+)$", path)
        if m and self.command == "GET":
            uid = int(m.group(1))
            with db() as c:
                u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                if not u:
                    return self.send_html(self.admin_page("not found",
                        "<div class=card><h1>Account not found</h1><p><a href=/admin>Back</a></p></div>"), 404)
                tweets = c.execute("SELECT * FROM tweets WHERE user_id=? ORDER BY id DESC LIMIT 100",
                                   (uid,)).fetchall()
                esc = html.escape
                rows = "".join(
                    "<tr><td><b>%s</b>%s</td></tr>" %
                    (esc(t["text"] or "(Media only)"),
                     self.tweet_admin_controls(c, t, csrf, "/admin/user/%d" % uid))
                    for t in tweets) or "<tr><td>No tweets yet.</td></tr>"
                inner = flash + (
                    "<div class=card><h1><img class=av src='/img/avatar/%d.png'> %s "
                    "<span class=muted>@%s</span> %s %s</h1>"
                    "<p class=muted>%s · Created %s</p>"
                    "<p><a class=btn href=/admin>⬅ All accounts</a></p></div>"
                    "<div class=card><h2>Edit profile</h2>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s><input type=hidden name=action value=edit>"
                    "<input type=hidden name=user_id value=%d>"
                    "Name <input name=name value=\"%s\"><br>"
                    "Description <textarea name=description rows=2 cols=40>%s</textarea><br>"
                    "Location <input name=location value=\"%s\"> Link <input name=url value=\"%s\"><br>"
                    "<button>Save changes</button></form>"
                    "<h2>Delete this account</h2>"
                    "<form method=post action=/admin/action "
                    "onsubmit=\"return confirm('Delete this account and all its content permanently?')\">"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=delete_user>"
                    "<input type=hidden name=user_id value=%d>"
                    "<input type=hidden name=confirm value=yes>"
                    "<button class=danger>🗑 Delete account @%s permanently</button></form>"
                    "<h2>Reset password (recover access)</h2>"
                    "<p class=muted>If you forgot this account's password or got stuck at "
                    "«Verify your identity»: set a new password here, then log in with it from the app "
                    "By username or email.</p>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=reset_password>"
                    "<input type=hidden name=user_id value=%d>"
                    "<input type=password name=new_password placeholder='New local password'>"
                    "<button class=gray>Set</button></form></div>"
                    "<div class=card><h2>Account tweets (%d)</h2><table>%s</table></div>"
                    % (uid, esc(u["name"] or ""), esc(u["screen_name"]),
                       "✅ Verified" if u["verified"] else "", "🚫 Banned" if is_banned(u) else "",
                       esc(u["email"] or "No email"), tw_date(u["created_at"]),
                       csrf, uid, esc(u["name"] or "", quote=True),
                       esc(u["description"] or ""), esc(u["location"] or "", quote=True),
                       esc(u["url"] or "", quote=True), csrf, uid,
                       esc(u["screen_name"]), csrf, uid, len(tweets), rows))
            with db() as c:
                esc = html.escape
                real_f = c.execute("SELECT COUNT(*) FROM follows WHERE followee_id=?",
                                   (uid,)).fetchone()[0]
                real_g = c.execute("SELECT COUNT(*) FROM follows WHERE follower_id=?",
                                   (uid,)).fetchone()[0]
                disp_f = max(0, real_f + (u["admin_followers_base"]
                             if "admin_followers_base" in u.keys() else 0))
                disp_g = max(0, real_g + (u["admin_following_base"]
                             if "admin_following_base" in u.keys() else 0))
                sched = c.execute("SELECT * FROM scheduled_tweets WHERE user_id=?"
                                  " ORDER BY publish_at", (uid,)).fetchall()
                sched_rows = "".join(
                    "<tr><td>%s<div class=muted>are posted %s</div></td><td>"
                    "<form class=inline method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=cancel_schedule>"
                    "<input type=hidden name=user_id value=%d>"
                    "<input type=hidden name=schedule_id value=%d>"
                    "<input type=hidden name=back value=\"/admin/user/%d\">"
                    "<button class=danger>Cancel</button></form></td></tr>"
                    % (esc(r["text"]), time.strftime(
                        "%Y-%m-%d %H:%M", time.localtime(r["publish_at"])),
                       csrf, uid, r["id"], uid) for r in sched)
                inner += (
                    "<div class=card><h2>👤 Identity and displayed counts</h2>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=change_identity>"
                    "<input type=hidden name=user_id value=%d>"
                    "Username @<input name=screen_name value=\"%s\"> "
                    "Email <input name=email value=\"%s\"> "
                    "<button>Save identity</button></form>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=set_user_counts>"
                    "<input type=hidden name=user_id value=%d>"
                    "Displayed followers <input type=number name=followers_target value=%d min=0>"
                    " (actual %d) · Displayed following "
                    "<input type=number name=following_target value=%d min=0>"
                    " (actual %d) <button>Set counts</button></form>"
                    "<p class=muted>The displayed count = what you set + the real relationships "
                    "that follow it. Follower lists inside the app remain real.</p></div>"
                    "<div class=card><h2>📣 Post as this account / schedule</h2>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=user_id value=%d>"
                    "<textarea name=text rows=3 cols=50 placeholder='Tweet text'></textarea><br>"
                    "<button name=action value=post_as>Post now as the account</button> "
                    "in <input type=number name=delay_minutes value=60 min=1 style='width:80px'> minute "
                    "<button class=gray name=action value=schedule_post>Schedule</button></form>"
                    "%s</div>"
                    % (csrf, uid, esc(u["screen_name"], quote=True),
                       esc(u["email"] or "", quote=True), csrf, uid, disp_f, real_f,
                       disp_g, real_g, csrf, uid,
                       ("<h2>Pending scheduled</h2><table>%s</table>" % sched_rows)
                       if sched_rows else ""))
            return self.send_html(self.admin_page("@" + u["screen_name"], inner))

        if path == "/admin/tweets" and self.command == "GET":
            q = (p.get("q") or "").strip()
            with db() as c:
                publish_due_scheduled(c)
                if q:
                    tweets = c.execute(
                        "SELECT t.* FROM tweets t JOIN users u ON u.id=t.user_id"
                        " WHERE t.text LIKE ? ESCAPE '\\'"
                        " OR u.screen_name LIKE ? ESCAPE '\\'"
                        " ORDER BY t.id DESC LIMIT 100",
                        (like_contains(q), like_contains(q.lstrip("@")))).fetchall()
                else:
                    tweets = c.execute("SELECT * FROM tweets ORDER BY id DESC"
                                       " LIMIT 100").fetchall()
                esc = html.escape
                rows = "".join(
                    "<tr><td><b>%s</b>%s</td></tr>" %
                    (esc(t["text"] or "(Media only)"),
                     self.tweet_admin_controls(c, t, csrf, "/admin/tweets"))
                    for t in tweets) or "<tr><td>No matching tweets.</td></tr>"
                inner = flash + (
                    "<div class=card><h1>🐦 Manage tweets</h1>"
                    "<p><a class=btn href=/admin>⬅ Admin panel</a></p>"
                    "<form method=get action=/admin/tweets>"
                    "<input name=q value=\"%s\" placeholder='Search by text or @username'>"
                    "<button>Search</button></form>"
                    "<p class=muted>Set the displayed likes/retweets, edit the text, "
                    "pin or delete. The displayed count = what you set + the real engagement after it.</p></div>"
                    "<div class=card><table>%s</table></div>"
                    % (esc(q, quote=True), rows))
            return self.send_html(self.admin_page("Manage tweets", inner))

        if path in ("/admin", "/admin/") and self.command == "GET":
            q = (p.get("q") or "").strip().lower()
            with db() as c:
                stats = {k: c.execute(sql).fetchone()[0] for k, sql in [
                    ("users", "SELECT COUNT(*) FROM users"),
                    ("tweets", "SELECT COUNT(*) FROM tweets"),
                    ("media", "SELECT COUNT(*) FROM media WHERE finalized=1"),
                    ("dms", "SELECT COUNT(*) FROM dms"),
                    ("lists", "SELECT COUNT(*) FROM lists"),
                    ("verified", "SELECT COUNT(*) FROM users WHERE verified=1"),
                    ("banned", "SELECT COUNT(*) FROM users WHERE COALESCE(banned,0)=1")]}
                users = c.execute("SELECT * FROM users ORDER BY id").fetchall()
                esc = html.escape
                rows = []
                for u in users:
                    if q and q not in (u["screen_name"] or "").lower() \
                            and q not in (u["name"] or "").lower() \
                            and q not in (u["email"] or "").lower():
                        continue
                    uid = u["id"]
                    tc = c.execute("SELECT COUNT(*) FROM tweets WHERE user_id=?", (uid,)).fetchone()[0]
                    fc = c.execute("SELECT COUNT(*) FROM follows WHERE followee_id=?", (uid,)).fetchone()[0]
                    def act(action, label, cls=""):
                        return ("<form class=inline method=post action=/admin/action>"
                                "<input type=hidden name=csrf value=%s>"
                                "<input type=hidden name=action value=%s>"
                                "<input type=hidden name=user_id value=%d>"
                                "<button class='%s'>%s</button></form> " % (csrf, action, uid, cls, label))
                    actions = (act("unverify", "Remove verification", "gray") if u["verified"]
                               else act("verify", "✅ Verify"))
                    if is_banned(u):
                        actions += act("unban", "Unban now")
                    else:
                        actions += (
                            "<form class=inline method=post action=/admin/action>"
                            "<input type=hidden name=csrf value=%s>"
                            "<input type=hidden name=action value=ban>"
                            "<input type=hidden name=user_id value=%d>"
                            "<select name=duration_hours>"
                            "<option value=1>hour</option><option value=6>6 hours</option>"
                            "<option value=24 selected>day</option>"
                            "<option value=72>3 days</option><option value=168>week</option>"
                            "<option value=720>month</option><option value=0>Permanent</option></select>"
                            "<input name=reason placeholder='Ban reason (optional)' size=14>"
                            "<button class=danger>🚫 Ban</button></form> "
                            "<form class=inline method=post action=/admin/action>"
                            "<input type=hidden name=csrf value=%s>"
                            "<input type=hidden name=action value=restrict>"
                            "<input type=hidden name=user_id value=%d>"
                            "<select name=scope><option value=posting>Restrict posting</option>"
                            "<option value=media>Restrict media</option>"
                            "<option value=both>posting and media</option></select>"
                            "<select name=duration_hours>"
                            "<option value=1>hour</option><option value=24 selected>day</option>"
                            "<option value=168>week</option></select>"
                            "<input name=reason placeholder='Reason' size=10>"
                            "<button class=gray>Restrict</button></form> "
                            % (csrf, uid, csrf, uid))
                    _now = int(time.time())
                    if (u["restrict_until"] if "restrict_until" in u.keys() else 0) > _now or \
                            (u["media_restrict_until"] if "media_restrict_until" in u.keys() else 0) > _now:
                        actions += act("unrestrict", "Lift restriction")
                    actions += ("<a class=btn href=/admin/user/%d>Tweets/edit</a> " % uid)
                    actions += ("<form class=inline method=post action=/admin/action "
                                "onsubmit=\"return confirm('Delete the account and all its content permanently?')\">"
                                "<input type=hidden name=csrf value=%s>"
                                "<input type=hidden name=action value=delete_user>"
                                "<input type=hidden name=user_id value=%d>"
                                "<input type=hidden name=confirm value=yes>"
                                "<button class=danger>Delete account</button></form>" % (csrf, uid))
                    rows.append(
                        "<tr><td><img class=av src='/img/avatar/%d.png'> <b>%s</b> %s %s"
                        "<div class=muted>@%s · %s</div><div class=muted>Created %s</div></td>"
                        "<td>%d tweet<br>%d follower</td><td>%s</td></tr>" %
                        (uid, esc(u["name"] or ""), "✅" if u["verified"] else "",
                         (("🚫 Banned until %s%s" % (
                             time.strftime("%Y-%m-%d %H:%M",
                                           time.localtime(u["ban_until"])),
                             (" — " + esc(u["ban_reason"])) if u["ban_reason"] else ""))
                          if is_banned(u) and u["ban_until"] else
                          ("🚫 Permanently banned%s" % (
                              (" — " + esc(u["ban_reason"])) if u["ban_reason"] else ""))
                          if is_banned(u) else
                          ("⏳ Restricted until %s" % time.strftime(
                              "%Y-%m-%d %H:%M", time.localtime(max(
                                  u["restrict_until"] or 0,
                                  u["media_restrict_until"] or 0))))
                          if max(u["restrict_until"] or 0,
                                 u["media_restrict_until"] or 0) > int(time.time())
                          else ""), esc(u["screen_name"]),
                         esc(u["email"] or "No email"), tw_date(u["created_at"]), tc, fc, actions))
                backup_info = "None yet"
                if os.path.exists(BACKUP_PATH):
                    backup_info = "%s (%.1f KB, last updated %s)" % (
                        BACKUP_PATH, os.path.getsize(BACKUP_PATH) / 1024.0,
                        time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(BACKUP_PATH))))
                inner = flash + (
                    "<div class=card><h1>🐦 Local Twitter Admin " + SERVER_VERSION + "</h1>"
                    "<div class=stats>"
                    "<div class=stat><b>%d</b>account</div><div class=stat><b>%d</b>tweet</div>"
                    "<div class=stat><b>%d</b>media</div><div class=stat><b>%d</b>message</div>"
                    "<div class=stat><b>%d</b>list</div><div class=stat><b>%d</b>Verified</div>"
                    "<div class=stat><b>%d</b>Banned</div></div>"
                    "<form method=get action=/admin><input name=q value=\"%s\" "
                    "placeholder='Search by name, username, or email'><button>Search</button></form>"
                    "<form class=inline method=post action=/admin/logout>"
                    "<input type=hidden name=csrf value=%s><button class=gray>Log out of admin</button></form>"
                    "</div>"
                    "<div class=card><h2>Accounts</h2><table>%s</table></div>"
                    "<div class=card><h2>⚙️ Server settings — Delete accounts</h2>"
                    "<p>Delete a specific account: the «Delete account» button next to each account in the table of "
                    "accounts above, or open «Tweets/edit» for the account.</p>"
                    "<h2>🗑 Delete all accounts</h2>"
                    "<p class=err>Deletes all accounts, tweets, media, messages "
                    "and lists and sessions permanently, and updates the backup immediately. "
                    "Only the admin password and server settings remain.</p>"
                    "<form method=post action=/admin/action "
                    "onsubmit=\"return confirm('Delete all accounts and all their content permanently?')\">"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=delete_all_users>"
                    "<label><input type=checkbox name=confirm value=yes> "
                    "I confirm deleting all accounts</label><br>"
                    "<input name=confirm_text placeholder='Type: Delete all accounts' required> "
                    "<button class=danger>Delete all accounts permanently</button></form></div>"
                    "<div class=card><h2>💾 Saving and backup</h2>"
                    "<p>Working database: <code>%s</code><br>Automatic backup beside the server: <code>%s</code></p>"
                    "<p class=muted>The backup is updated automatically after every change and contains the accounts and tweets "
                    "and media, messages, lists, and settings. Copy its file anywhere to keep it.</p>"
                    "<p><a class=btn href=/admin/backup>⬇ Download a backup now</a></p>"
                    "<form method=post action=/admin/import enctype='multipart/form-data' "
                    "onsubmit=\"return confirm('Restoring replaces all current data. Continue?')\">"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=file name=backup accept='.zip' required> "
                    "<label><input type=checkbox name=confirm value=yes> I confirm the replacement</label> "
                    "<button class=danger>⬆ Restore a backup</button></form></div>"
                    % (stats["users"], stats["tweets"], stats["media"], stats["dms"],
                       stats["lists"], stats["verified"], stats["banned"],
                       esc(p.get("q") or "", quote=True), csrf,
                       "".join(rows) or "<tr><td>No matching accounts.</td></tr>",
                       csrf, esc(DB_PATH), esc(backup_info), csrf))
            with db() as c:
                esc = html.escape
                publish_due_scheduled(c)
                def chk(k, default=True):
                    return " checked" if cfg_bool(c, k, default) else ""
                day_ago = int(time.time()) - 86400
                week_ago = int(time.time()) - 7 * 86400
                extra_stats = [
                    ("Tweets today", c.execute(
                        "SELECT COUNT(*) FROM tweets WHERE created_at>=?",
                        (day_ago,)).fetchone()[0]),
                    ("tweet 7 days", c.execute(
                        "SELECT COUNT(*) FROM tweets WHERE created_at>=?",
                        (week_ago,)).fetchone()[0]),
                    ("Real likes", c.execute(
                        "SELECT COUNT(*) FROM favorites").fetchone()[0]),
                    ("Real follows", c.execute(
                        "SELECT COUNT(*) FROM follows").fetchone()[0]),
                    ("Active sessions", c.execute(
                        "SELECT COUNT(*) FROM sessions").fetchone()[0]),
                    ("Pending scheduled", c.execute(
                        "SELECT COUNT(*) FROM scheduled_tweets").fetchone()[0]),
                ]
                top = c.execute(
                    "SELECT t.text, u.screen_name, COUNT(f.tweet_id) n FROM tweets t"
                    " JOIN users u ON u.id=t.user_id"
                    " LEFT JOIN favorites f ON f.tweet_id=t.id"
                    " GROUP BY t.id ORDER BY n DESC, t.id DESC LIMIT 1").fetchone()
                sched = c.execute(
                    "SELECT s.*, u.screen_name FROM scheduled_tweets s"
                    " JOIN users u ON u.id=s.user_id ORDER BY s.publish_at").fetchall()
                sched_rows = "".join(
                    "<tr><td>@%s: %s<div class=muted>are posted %s</div></td><td>"
                    "<form class=inline method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=cancel_schedule>"
                    "<input type=hidden name=schedule_id value=%d>"
                    "<button class=danger>Cancel</button></form></td></tr>"
                    % (esc(r["screen_name"]), esc(r["text"]), time.strftime(
                        "%Y-%m-%d %H:%M", time.localtime(r["publish_at"])),
                       csrf, r["id"]) for r in sched)
                logs = c.execute("SELECT * FROM admin_log ORDER BY id DESC LIMIT 30").fetchall()
                log_rows = "".join(
                    "<tr><td class=muted>%s</td><td>%s</td><td>%s</td></tr>"
                    % (time.strftime("%m-%d %H:%M", time.localtime(r["ts"])),
                       esc(r["action"]), esc(r["detail"])) for r in logs)
                inner += (
                    "<div class=card><h2>📊 Broader statistics</h2><div class=stats>%s</div>%s"
                    "<p><a class=btn href=/admin/tweets>🐦 Manage tweets and likes</a></p></div>"
                    "<div class=card><h2>⚙️ General posting settings</h2>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=save_settings>"
                    "Server name (shown on the servers screen in the app) "
                    "<input name=server_name value=\"%s\" size=40 maxlength=80 "
                    "placeholder='Local Twitter server'><br>"
                    "Server description <input name=server_description value=\"%s\" size=60 maxlength=300 "
                    "placeholder='A server for the Twitter app 5.75'><br>"
                    "<span class=muted>%s</span><br>"
                    "<label><input type=checkbox name=registration_open value=yes%s> Registration is open</label><br>"
                    "<label><input type=checkbox name=posting_open value=yes%s> Posting is open</label><br>"
                    "<label><input type=checkbox name=media_open value=yes%s> Media uploads are open</label><br>"
                    "<label><input type=checkbox name=maintenance_mode value=yes%s> Maintenance mode (blocks registration, posting, and media; reading and login still work)</label><br>"
                    "Maintenance message <input name=maintenance_msg value=\"%s\" size=50><br>"
                    "Tweet length limit (0 = No special limit) "
                    "<input type=number name=max_tweet_len value=%d min=0 style='width:90px'><br>"
                    "Banned words when posting (one per line or separated by commas)<br>"
                    "<textarea name=banned_words rows=3 cols=50>%s</textarea><br>"
                    "<button>Save settings</button></form></div>"
                    "%s"
                    "<div class=card><h2>🧾 Admin action log</h2><table>%s</table></div>"
                    % ("".join("<div class=stat><b>%d</b>%s</div>" % (v, k)
                               for k, v in extra_stats),
                       ("<p class=muted>Most real likes: @%s «%s» (%d)</p>"
                        % (esc(top["screen_name"]), esc((top["text"] or "")[:80]), top["n"]))
                       if top and top["n"] else "",
                       csrf,
                       esc(get_setting(c, "server_name") or "", quote=True),
                       esc(get_setting(c, "server_description") or "", quote=True),
                       ("⚠️ The two environment variables TW_SERVER_NAME/TW_SERVER_DESCRIPTION "
                        "are set in the hosting and take precedence over the two fields above in "
                        "/server-info; edit them in the hosting settings."
                        if (os.environ.get("TW_SERVER_NAME") or "").strip()
                        or (os.environ.get("TW_SERVER_DESCRIPTION") or "").strip()
                        else "The name and description appear via /server-info on the servers screen "
                             "in the app. Empty = the default, and the two environment variables "
                             "TW_SERVER_NAME/TW_SERVER_DESCRIPTION if set, "
                             "take precedence over these two fields."),
                       chk("registration_open", registration_open(c)), chk("posting_open"),
                       chk("media_open"), chk("maintenance_mode", False),
                       esc(get_setting(c, "maintenance_msg") or "", quote=True),
                       cfg_int(c, "max_tweet_len", 0),
                       esc(get_setting(c, "banned_words") or ""),
                       ("<div class=card><h2>⏰ Pending scheduled tweets</h2>"
                        "<table>%s</table></div>" % sched_rows) if sched_rows else "",
                       log_rows or "<tr><td>No actions logged yet.</td></tr>"))
            return self.send_html(self.admin_page("Admin panel", inner))
        return self.send_html(self.admin_page("not found",
            "<div class=card><h1>Page not found</h1><p><a href=/admin>Admin panel</a></p></div>"), 404)

    def client_ip(self):
        # v24: trust X-Forwarded-For only when the operator says a known
        # proxy is in front (TW_TRUST_PROXY); otherwise rate limits use
        # the real peer IP and cannot be spoofed per-request.
        if os.environ.get("TW_TRUST_PROXY", "").strip().lower() in ("1", "true", "yes", "on"):
            xff = self.headers.get("X-Forwarded-For") or ""
            if xff:
                return xff.split(",")[0].strip()
        return self.client_address[0]
    def rate_limited(self, path):
        if not HOSTED:
            return False
        now = time.time()
        if path in ("/server-info", "/server-info.json"):
            # Checking the servers screen is inherently frequent: a generous separate limit that does not consume
            # the quota for other requests and is not throttled by it (120/minute per IP).
            limit, window, bucket = 120, 60, "server-info"
        elif path.startswith("/media/") or path.startswith("/img/") or \
                path.endswith("/media/upload.json"):
            # v20: one photo is dozens of APPEND requests and every timeline
            # image is a GET; counting those in the general bucket could 429
            # mid-upload and lose the whole photo. Generous separate bucket.
            limit, window, bucket = 6000, 60, "media"
        elif path.startswith("/admin"):
            limit, window, bucket = 240, 300, "admin"
        elif path in ("/auth/1/xauth_password.json", "/oauth/access_token"):
            limit, window, bucket = 30, 300, "auth"
        elif "account/create" in path or "signup" in path:
            limit, window, bucket = 10, 3600, "signup"
        else:
            limit, window, bucket = 900, 60, "all"
        key = (bucket, self.client_ip())
        with _RATE_LOCK:
            hits = [t for t in _RATE.get(key, []) if now - t < window]
            if len(hits) >= limit:
                _RATE[key] = hits
                return True
            hits.append(now)
            _RATE[key] = hits
            if len(_RATE) > 5000:
                for k in list(_RATE)[:1000]:
                    _RATE.pop(k, None)
        return False
    def serve_public_media(self, path):
        # Served without the global route lock: one slow public video
        # download must not block login, timeline, or uploads.
        m = re.match(r"^/img/(avatar|banner|background)/(\d+)(?:_v\d+)?(?:_(?:normal|bigger|mini|reasonably_small|x96|mobile|web|ipad|retina|300x100|600x200|1500x500))?\.(?:png|jpg|jpeg|gif)(?::(?:thumb|small|medium|large|orig|normal|bigger|mini|mobile|web|ipad|retina|300x100|600x200|1500x500))?(?:/.*)?$", path)
        if m:
            uid = int(m.group(2)); saved = os.path.join(DATA_DIR, "%s_%d.img" % (m.group(1), uid))
            with db() as _c:
                if not _c.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone():
                    return self.error(404, "User not found", 50)
            if os.path.exists(saved) and os.path.getsize(saved) > 0:
                with open(saved, "rb") as f:
                    head = f.read(262144)
                return self.send_file(saved, sniff_media(head)[1], {"Cache-Control": "no-cache"})
            return self.send_bytes(make_png(uid, 600, 200) if m.group(1) in ("banner", "background") else make_png(uid), "image/png")
        m = re.match(r"^/media/(\d+)(?:\.(\w+))?(?::(?:thumb|small|medium|large|orig))?(/thumb(?::(?:thumb|small|medium|large|orig))?)?$", path)
        if m:
            mid = m.group(1)
            if m.group(3):
                _sz = {"thumb": (150, 150), "small": (340, 191), "medium": (600, 340),
                       "large": (1024, 576), "orig": (1024, 576)}
                _key = m.group(3).rsplit(":", 1)[-1] if ":" in m.group(3) else "medium"
                _w, _h = _sz.get(_key, (600, 340))
                return self.send_bytes(make_png(safe_int(mid), _w, _h), "image/png", {"Cache-Control": "public, max-age=86400"})
            fp = media_file_path(mid)
            if os.path.exists(fp) and os.path.getsize(fp) > 0:
                with open(fp, "rb") as f:
                    head = f.read(262144)
                return self.send_file(fp, sniff_media(head)[1], {"Cache-Control": "public, max-age=31536000, immutable"})
            return self.error(404, "Media not found", 34)
        return self.error(404, "Media not found", 34)

    def handle_req(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        self._status = 0
        _base_token = _REQUEST_BASE.set(_request_public_base(
            self.headers, self.client_address[0] if self.client_address else ""))
        try:
            if self.rate_limited(path):
                self.error(429, "Too many requests. Try again later.", 88)
                return
            if self.command in ("GET", "HEAD") and (path.startswith("/media/") or path.startswith("/img/")):
                self.serve_public_media(path)
                return
            p = self.params()
            if path == "/admin" or path.startswith("/admin/"):
                with LOCK:
                    self.admin_route(path, p)
            else:
                with LOCK, db() as c:
                    self.route(c, path, p)
                # v6: Update the backup beside the server after every change
                if self.command in ("POST", "PUT", "DELETE") \
                        and 200 <= (self._status or 0) < 300 \
                        and path not in ("/scribe", "/1.1/scribe", "/i/anonymize",
                                         "/oauth2/token", "/1.1/guest/activate.json",
                                         "/1.1/contacts/upload_and_match.json") \
                        and "clientlogs" not in path \
                        and not (path.endswith("/media/upload.json") and
                                 (self.headers.get("X-SessionPhase") or "").upper() in ("INIT", "APPEND")):
                    schedule_backup()
        except ValueError as e:
            if "too large" in str(e):
                try:
                    self.error(413, "Request body too large", 32)
                except Exception:
                    pass
            else:
                try:
                    self.error(400, "Incomplete request body", 32)
                except Exception:
                    pass
        except BrokenPipeError:
            pass
        except Exception as e:
            sys.stderr.write("ERROR %s %s: %r\n" % (self.command, path, e))
            try:
                self.error(500, "local server error", 131)
            except Exception:
                pass
        finally:
            # Diagnostics in Termux: One image is enough. Path only, without query
            # and without any password/token (authentication type only).
            extra = ""
            try:
                if path.endswith("/timeline/home.json") or \
                        path.endswith("/timeline/user.json"):
                    extra = " (up=%s down=%s count=%s results=%s)" % (
                        p.get("up_cursor", "-"), p.get("down_cursor", "-"),
                        p.get("count", "-"), getattr(self, "_result_count", "-"))
            except Exception:
                pass
            _REQUEST_BASE.reset(_base_token)
            print("[%s] %s %s -> %s (auth=%s)%s" % (
                time.strftime("%H:%M:%S"), self.command, path,
                self._status or "?", self._auth_kind(), extra), flush=True)

    def route(self, c, path, p):
        expire_bans(c)
        publish_due_scheduled(c)
        # Normalization: removing .json and /1.1
        norm = path
        if norm.endswith(".json"):
            norm = norm[:-5]
        if norm.startswith("/1.1/"):
            norm = norm[4:]
        me, self._auth_diag, _oauth_token = self.auth_state(c, p)
        me_id = me["id"] if me else None
        # Dead session gate (v12): Before it, an unknown token would pass in
        # reading as a guest 200 empty (timeline/profile with no tweets) and is not exposed
        # except when posting 401, and the client would not log out because our error code
        # was 32 while bg.smali only logs out on 401+the code 89.
        # Now: a token OAuth present but unknown/revoked/banned = 401/89
        # explicit in every non-public path, so the client exits to the login screen instead of
        # the «logged in but empty» state. Public paths (login/signup/guest/
        # help/measurement/images) remain open until a clean login is completed.
        if _oauth_token and me is None:
            _public = (
                path in ("/", "/health", "/server-info", "/server-info.json")
                or path.startswith("/local/")
                or path.startswith("/img/") or path.startswith("/crashlytics")
                or (path.startswith("/media/") and self.command == "GET")
                or norm in ("/auth/1/xauth_password", "/oauth/access_token",
                            "/oauth/request_token", "/oauth2/token",
                            "/guest/activate", "/account/create",
                            "/mobile_client_api/signup", "/account/logout",
                            "/oauth/invalidate_token", "/account/password_strength",
                            "/users/phone_number_available", "/i/config",
                            "/i/anonymize", "/jot/t", "/scribe", "/clientlogs",
                            "/ton/bucket/clientlogs")
                or norm.startswith("/help/") or norm.startswith("/i/users/")
                or norm.startswith("/users/email_available")
                or norm.startswith("/users/username_available")
                or norm.startswith("/users/suggest_screen_names")
                or norm.startswith("/signup/") or norm.startswith("/device/sms_")
                or "clientlogs" in path or norm.endswith("/promoted_content/log")
                or norm.endswith("/prompts/record_event"))
            if not _public:
                if self._auth_diag.startswith("banned:"):
                    _bu = c.execute("SELECT * FROM users WHERE id=?",
                                    (safe_int(self._auth_diag.split(":")[1]),)).fetchone()
                    return self.error(401, ban_message(_bu) if _bu else
                                      "Your local account is banned by the server admin.", 89)
                return self.error(401, "Invalid or expired token. Log in again "
                                  "with your local username and password.", 89)

        if path in ("/server-info", "/server-info.json"):
            # Public with no login for the servers screen; read-only.
            if self.command not in ("GET", "HEAD"):
                return self.error(405, "Method not allowed", 32)
            return self.send_json(server_info_obj(c),
                                  headers={"Cache-Control": "no-store"})
        if path in ("/", "/health"):
            return self.send_bytes(
                ("<html dir=ltr lang=en><meta charset=utf-8>"
                 "<h2>TwitterLocal " + SERVER_VERSION + " Running</h2>"
                 "<p>Open the modified Twitter app and log in with any username and a local password "
                 "(Do not use your real account password).</p>"
                 "<p><a href=/admin>🛠 Admin panel (verification/banning/backup)</a></p></html>").encode("utf-8"),
                "text/html; charset=utf-8")

        if path.startswith("/local/"):
            # Local pages for help/privacy/terms and share links that
            # used to open Twitter's dead sites (local3 redirects them here).
            if path in ("/local/ads.html", "/local/ads.js", "/local/gen_204"):
                return self.send_bytes(b"<!doctype html><title>local</title>" if path.endswith(".html") else b"",
                                       "text/html; charset=utf-8" if path.endswith(".html")
                                       else "application/javascript; charset=utf-8")
            title, body = "Local Twitter", "This app works with a local server on your device only, and does not connect to Twitter's servers/X."
            mloc = re.match(r"^/local/status/(\d+)$", path)
            if mloc:
                t = c.execute("SELECT * FROM tweets WHERE id=?", (int(mloc.group(1)),)).fetchone()
                if t:
                    au = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
                    title = "@%s" % (au["screen_name"] if au else "local")
                    body = t["text"] or "(media)"
                else:
                    title, body = "Not found", "This tweet does not exist on the local server."
            elif path == "/local/privacy":
                title, body = "Privacy", "Your accounts, tweets, and media are stored only on this device in the Termux local server, and are not sent to any external party."
            elif path == "/local/tos":
                title, body = "Terms", "A local copy for personal testing on your device. Do not use your real account password."
            elif path in ("/local/help", "/local/login-challenge",
                          "/local/login_challenge", "/local/verify-login"):
                title, body = "Local login help", ("There is no identity verification on this local server. Go back to the login screen and sign in with your username or email and local password. If you forgot it, set a new one from the admin panel http://127.0.0.1:8765/admin then sign in with it from the app.")
            return self.send_bytes(
                ("<html dir=ltr lang=en><meta charset=utf-8><title>%s</title>"
                 "<h2>%s</h2><p>%s</p><p><a href=/admin>Admin panel</a></p></html>"
                 % (html.escape(title), html.escape(title), html.escape(body))).encode("utf-8"),
                "text/html; charset=utf-8")
        m = re.match(r"^/img/(avatar|banner|background)/(\d+)(?:_v\d+)?(?:_(?:normal|bigger|mini|reasonably_small|x96|mobile|web|ipad|retina|300x100|600x200|1500x500))?\.(?:png|jpg|jpeg|gif)(?::(?:thumb|small|medium|large|orig|normal|bigger|mini|mobile|web|ipad|retina|300x100|600x200|1500x500))?(?:/.*)?$", path)
        if m:
            uid = int(m.group(2))
            if not c.execute("SELECT 1 FROM users WHERE id=?", (uid,)).fetchone():
                return self.error(404, "User not found", 50)
            saved = os.path.join(DATA_DIR, "%s_%d.img" % (m.group(1), uid))
            if os.path.exists(saved) and os.path.getsize(saved) > 0:
                with open(saved, "rb") as f:
                    data = f.read()
                return self.send_bytes(data, sniff_media(data)[1],
                                       {"Cache-Control": "no-cache"})
            if m.group(1) in ("banner", "background"):
                return self.send_bytes(make_png(uid, 600, 200), "image/png")
            return self.send_bytes(make_png(uid), "image/png")
        m = re.match(r"^/media/(\d+)(?:\.(\w+))?(?::(?:thumb|small|medium|large|orig))?(/thumb(?::(?:thumb|small|medium|large|orig))?)?$", path)
        if m:
            mid = m.group(1)
            if m.group(3):
                return self.send_bytes(make_png(safe_int(mid), 600, 340), "image/png")
            fp = media_file_path(mid)
            if os.path.exists(fp) and os.path.getsize(fp) > 0:
                with open(fp, "rb") as f:
                    data = f.read()
                return self.send_bytes(data, sniff_media(data)[1])
            return self.send_bytes(make_png(safe_int(mid)), "image/png")

        # ---- Login: the actual path for this client ----
        # The login screen sends POST /auth/1/xauth_password.json with parameters
        # x_auth_identifier + x_auth_password, and the response parser (JsonLoginResponse)
        # reads oauth_token: If it is missing/empty, it interprets the response as an identity-verification request
        # (LoginResponse type 2) and opened the «Verify your identity» screen, then sent
        # login_verification_* to /oauth/access_token without a name/password
        # so the server rejected it 401 in a loop. The correct response here prevents all of that.
        if norm == "/auth/1/xauth_password":
            ident = (p.get("x_auth_identifier") or p.get("x_auth_username")
                     or p.get("username") or "")
            u, err = self.authenticate(c, ident, p.get("x_auth_password")
                                       or p.get("password") or "")
            if err:
                return self.error(err[0], err[1], err[2])
            return self.send_json(self.login_response(c, u))
        if norm in ("/oauth/access_token", "/oauth/request_token"):
            ident = (p.get("x_auth_username") or p.get("x_auth_identifier")
                     or p.get("username") or "")
            password = p.get("x_auth_password") or p.get("password") or ""
            if not ident and p.get("login_verification_user_id") is not None:
                # An old verification challenge from an empty response before v7: We do not issue a session just because of
                # user_id/request_id. If what the user typed on the
                # verification screen really is their password, we accept it; otherwise, a clear message
                # to return to normal login instead of a 401 silent loop.
                uid = safe_int(p.get("login_verification_user_id"))
                resp = p.get("login_verification_challenge_response") or ""
                u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None
                if u and resp and u["pw_hash"] and check_pw(resp, u["pw_hash"]) \
                        and not is_banned(u):
                    return self.send_json(self.login_response(c, u))
                if u and is_banned(u):
                    return self.error(403, "This local account has been suspended "
                                      "by the server admin. Unban it from the "
                                      "admin panel: http://127.0.0.1:8765/admin", 64)
                return self.error(401, "Identity verification expired on this "
                                  "local server. Go back and log in again with "
                                  "your username or email and password; if you "
                                  "forgot it, reset it from the admin panel: "
                                  "http://127.0.0.1:8765/admin", 32)
            u, err = self.authenticate(c, ident, password,
                                       allow_create=(norm != "/oauth/request_token"))
            if err:
                return self.error(err[0], err[1], err[2])
            return self.send_json(self.login_response(c, u))

        # ---- Guest authentication: without it, this appears "Failed to obtain any auth" during signup ----
        # The client: POST /oauth2/token (grant_type=client_credentials) then
        # POST /1.1/guest/activate.json with Bearer, so it obtains guest_token.
        if norm == "/oauth2/token":
            return self.send_json({"token_type": "bearer",
                                   "access_token": "local-app-%s" % secrets.token_hex(16)})
        if norm == "/guest/activate":
            return self.send_json({"guest_token": str(1000000000000000000 + secrets.randbelow(899999999999999999))})

        # ---- Signup (creating an account) ----
        if norm in ("/i/users/email_available", "/users/email_available"):
            if not registration_open(c) or cfg_bool(c, "maintenance_mode", False):
                return self.send_json({"valid": False, "msg": vm("closed")})
            email = (p.get("email") or "").strip()
            if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                return self.send_json({"valid": False, "msg": "Please enter a valid email address."})
            taken = c.execute("SELECT 1 FROM users WHERE email=? COLLATE NOCASE AND email<>''",
                              (email,)).fetchone()
            if taken:
                return self.send_json({"valid": False,
                                       "msg": "This email is already registered on this local server. Try logging in."})
            return self.send_json({"valid": True, "msg": ""})
        if norm in ("/i/users/username_available", "/users/username_available"):
            if not registration_open(c) or cfg_bool(c, "maintenance_mode", False):
                return self.send_json({"valid": False, "msg": vm("closed")})
            username = (p.get("username") or "").strip().lstrip("@")
            if username.lower() in RESERVED_USERNAMES:
                return self.send_json({"valid": False, "msg": vm("reserved")})
            if not re.match(r"^[A-Za-z0-9_]{1,15}$", username):
                return self.send_json({"valid": False,
                                       "msg": "Username may only contain letters, numbers and underscores."})
            taken = c.execute("SELECT 1 FROM users WHERE screen_name=? COLLATE NOCASE",
                              (username,)).fetchone()
            if taken:
                return self.send_json({"valid": False, "msg": "This username is already taken on this local server."})
            return self.send_json({"valid": True, "msg": ""})
        if norm in ("/i/users/suggest_screen_names", "/users/suggest_screen_names"):
            base = clean_screen_name(p.get("full_name") or p.get("email") or "local_user")
            out, i = [], 0
            while len(out) < 5 and i < 50:
                cand = base if i == 0 else ("%s%d" % (base[:13], i))
                if cand.lower() not in RESERVED_USERNAMES and not c.execute(
                        "SELECT 1 FROM users WHERE screen_name=? COLLATE NOCASE",
                        (cand,)).fetchone():
                    out.append({"suggestion": cand})
                i += 1
            return self.send_json(out)
        if norm == "/account/password_strength":
            pw = p.get("password") or ""
            ok = len(pw) >= 6
            return self.send_json({"pass": ok,
                                   "message": "" if ok else "Password must be at least 6 characters."})
        if norm == "/users/phone_number_available":
            raw = (p.get("raw_phone_number") or p.get("phone_number") or "").strip()
            taken = raw and c.execute("SELECT 1 FROM users WHERE phone=? AND phone<>''",
                                      (raw,)).fetchone()
            return self.send_json({"valid": bool(raw), "available": not taken,
                                   "normalized_phone_number": raw})
        if norm in ("/signup/sms_verify_begin", "/device/sms_verify_begin"):
            return self.send_json({"valid": True, "available": True,
                                   "normalized_phone_number": p.get("raw_phone_number") or ""})
        if norm in ("/signup/sms_verify_complete", "/device/sms_verify_complete"):
            # locally: any code is accepted (not a real SMS ) until the phone flow completes
            return self.send_json({"valid": True, "available": True,
                                   "normalized_phone_number": p.get("phone_number") or ""})
        if norm in ("/account/create", "/mobile_client_api/signup"):
            if not registration_open(c) or \
                    cfg_bool(c, "maintenance_mode", False):
                return self.send_json(
                    {"screen_name": "Registration is temporarily closed by the local server admin."}, 403)
            name = (p.get("name") or p.get("fullname") or "").strip()
            screen = (p.get("screen_name") or "").strip().lstrip("@")
            email = (p.get("email") or "").strip()
            phone = (p.get("phone_number") or "").strip()
            password = p.get("password") or ""
            errors = {}
            if not name:
                errors["fullname"] = "Please enter your name."
            if not re.match(r"^[A-Za-z0-9_]{1,15}$", screen):
                errors["screen_name"] = "Username may only contain letters, numbers and underscores."
            elif screen.lower() in RESERVED_USERNAMES:
                errors["screen_name"] = vm("reserved")
            elif c.execute("SELECT 1 FROM users WHERE screen_name=? COLLATE NOCASE",
                           (screen,)).fetchone():
                errors["screen_name"] = "This username is already taken on this local server."
            if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                errors["email"] = "Please enter a valid email address."
            elif email and c.execute("SELECT 1 FROM users WHERE email=? COLLATE NOCASE AND email<>''",
                                     (email,)).fetchone():
                errors["email"] = "This email is already registered on this local server."
            if len(password) < 6:
                errors["password"] = "Password must be at least 6 characters."
            if errors:
                # format 403 that the client displays under each field
                return self.send_json(errors, 403)
            u = self.create_local_user(c, screen, name, password, email=email, phone=phone)
            for _param, _colname in (("discoverable_by_email", "discoverable_by_email"),
                                     ("discoverable_by_mobile_phone", "discoverable_by_mobile_phone")):
                if _param in p:
                    c.execute("UPDATE users SET %s=? WHERE id=?" % _colname,
                              (1 if str(p[_param]).lower() in ("true", "1", "yes") else 0, u["id"]))
            if p.get("lang") or p.get("language"):
                c.execute("UPDATE users SET language=? WHERE id=?",
                          ((p.get("lang") or p.get("language"))[:10], u["id"]))
            if p.get("time_zone"):
                c.execute("UPDATE users SET time_zone_name=? WHERE id=?",
                          (str(p["time_zone"])[:60], u["id"]))
            u = c.execute("SELECT * FROM users WHERE id=?", (u["id"],)).fetchone()
            token, secret = self.issue_session(c, u)
            return self.send_json(user_obj(c, u, u["id"]), headers={
                "x-twitter-new-account-oauth-access-token": token,
                "x-twitter-new-account-oauth-secret": secret})
        if norm in ("/account/logout", "/oauth/invalidate_token"):
            _tok = self.oauth_token(p)
            if _tok:
                c.execute("DELETE FROM sessions WHERE token=?", (_tok,))
            return self.send_json({})

        # ---- Measurement/logging: an empty successful response so it does not connect externally or hang ----
        if norm in ("/jot/t", "/scribe", "/clientlogs", "/ton/bucket/clientlogs") \
                or path.startswith("/crashlytics") or "clientlogs" in path \
                or norm.endswith("/promoted_content/log") or norm.endswith("/prompts/record_event"):
            return self.send_json({})

        # ---- Account ----
        if norm == "/account/verify_credentials":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            return self.send_json(user_obj(c, me, me_id))
        if norm == "/account/settings":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            if self.command == "POST":
                # The client (aaw) sends all settings at once, including changing
                # the username itself (screen_name) and security. v7 used to ignore them.
                def _b(v):
                    return 1 if str(v).lower() in ("true", "1", "yes") else 0
                # v24: EditAccount sends email + current/new password here.
                if p.get("new_password") or p.get("password_confirmation"):
                    _cur = p.get("current_password") or ""
                    if not me["pw_hash"] or not check_pw(_cur, me["pw_hash"]):
                        return self.error(403, vm("pw_current"), 32)
                    _new = p.get("new_password") or ""
                    if p.get("password_confirmation") and p["password_confirmation"] != _new:
                        return self.error(403, vm("pw_current"), 32)
                    if len(_new) < 6:
                        return self.error(403, vm("pw_short"), 32)
                    c.execute("UPDATE users SET pw_hash=? WHERE id=?",
                              (hash_pw(_new), me_id))
                    c.execute("DELETE FROM sessions WHERE user_id=? AND token<>?",
                              (me_id, _oauth_token or ""))
                if "email" in p:
                    _em = (p.get("email") or "").strip()
                    if _em != (me["email"] or ""):
                        _cur = p.get("current_password") or ""
                        if not me["pw_hash"] or not check_pw(_cur, me["pw_hash"]):
                            return self.error(403, vm("pw_current"), 32)
                        if _em and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", _em):
                            return self.error(403, vm("email_bad"), 195)
                        if _em and c.execute(
                                "SELECT 1 FROM users WHERE email=? COLLATE NOCASE"
                                " AND email<>'' AND id<>?", (_em, me_id)).fetchone():
                            return self.error(403, vm("email_bad"), 195)
                        c.execute("UPDATE users SET email=? WHERE id=?", (_em[:100], me_id))
                new_sn = (p.get("screen_name") or "").strip().lstrip("@")
                if new_sn and new_sn != me["screen_name"]                         and new_sn.lower() == me["screen_name"].lower():
                    c.execute("UPDATE users SET screen_name=? WHERE id=?",
                              (new_sn, me_id))  # case-only change applies
                if new_sn and new_sn.lower() in RESERVED_USERNAMES                         and new_sn.lower() != me["screen_name"].lower():
                    return self.error(403, vm("reserved"), 195)
                if new_sn and new_sn.lower() != me["screen_name"].lower():
                    if not re.match(r"^[A-Za-z0-9_]{1,15}$", new_sn):
                        return self.error(403, "Username may only contain letters, numbers and underscores.", 195)
                    if c.execute("SELECT 1 FROM users WHERE screen_name=? COLLATE NOCASE AND id<>?",
                                 (new_sn, me_id)).fetchone():
                        return self.error(403, "This username is already taken on this local server.", 195)
                    record_username_change(c, me_id, me["screen_name"], new_sn)
                    c.execute("UPDATE users SET screen_name=? WHERE id=?", (new_sn, me_id))
                _was_protected = bool(_col(me, "protected", 0))
                for param, col in (("geo_enabled", "geo_enabled"), ("protected", "protected"),
                                   ("discoverable_by_email", "discoverable_by_email"),
                                   ("discoverable_by_mobile_phone", "discoverable_by_mobile_phone"),
                                   ("display_sensitive_media", "display_sensitive_media"),
                                   ("email_follow_enabled", "email_follow_enabled"),
                                   ("allow_ads_personalization", "allow_ads_personalization"),
                                   ("sleep_time_enabled", "sleep_time_enabled"),
                                   ("personalized_trends", "personalized_trends")):
                    if param in p:
                        c.execute("UPDATE users SET %s=? WHERE id=?" % col, (_b(p[param]), me_id))
                for param, col in (("start_sleep_time", "start_sleep_time"),
                                   ("end_sleep_time", "end_sleep_time"),
                                   ("allow_media_tagging", "allow_media_tagging"),
                                   ("allow_dms_from", "allow_dms_from")):
                    if param in p:
                        c.execute("UPDATE users SET %s=? WHERE id=?" % col,
                                  (str(p[param])[:30], me_id))
                _woeid = safe_int(p.get("trend_location_woeid"))
                if _woeid > 0:
                    c.execute("UPDATE users SET trend_location_woeid=? WHERE id=?",
                              (_woeid, me_id))
                    # aaw sends personalized_trends explicitly; a bare woeid
                    # without it means personalized trends were turned off.
                    if "personalized_trends" not in p:
                        c.execute("UPDATE users SET personalized_trends=0 WHERE id=?",
                                  (me_id,))
                if p.get("time_zone"):
                    c.execute("UPDATE users SET time_zone_name=? WHERE id=?",
                              (str(p["time_zone"])[:60], me_id))
                _now_me = c.execute("SELECT * FROM users WHERE id=?", (me_id,)).fetchone()
                if _was_protected and not _col(_now_me, "protected", 0):
                    for (_req,) in c.execute(
                            "SELECT requester_id FROM follow_requests WHERE target_id=?",
                            (me_id,)).fetchall():
                        c.execute("INSERT OR IGNORE INTO follows(follower_id,followee_id)"
                                  " VALUES(?,?)", (_req, me_id))
                    c.execute("DELETE FROM follow_requests WHERE target_id=?", (me_id,))
                if p.get("lang") or p.get("language"):
                    c.execute("UPDATE users SET language=? WHERE id=?",
                              ((p.get("lang") or p.get("language"))[:10], me_id))
                me = c.execute("SELECT * FROM users WHERE id=?", (me_id,)).fetchone()
            def _u(col, default=0):
                return me[col] if col in me.keys() and me[col] is not None else default
            return self.send_json({
                "screen_name": me["screen_name"],
                "language": _u("language", DEFAULT_LANG) or DEFAULT_LANG,
                "email": me["email"] or "",
                "protected": bool(_u("protected")), "geo_enabled": bool(_u("geo_enabled")),
                "discoverable_by_email": bool(_u("discoverable_by_email")),
                "discoverable_by_mobile_phone": bool(_u("discoverable_by_mobile_phone")),
                "display_sensitive_media": bool(_u("display_sensitive_media", 1)),
                "email_follow_enabled": bool(_u("email_follow_enabled")),
                "allow_ads_personalization": bool(_u("allow_ads_personalization")),
                "sleep_time": {"enabled": bool(_u("sleep_time_enabled")),
                               "start_time": _u("start_sleep_time", "") or None,
                               "end_time": _u("end_sleep_time", "") or None},
                "time_zone": {"name": _u("time_zone_name", "") or "Riyadh",
                              "tzinfo_name": _u("time_zone_name", "") or "Asia/Riyadh",
                              "utc_offset": 10800},
                "allow_media_tagging": _u("allow_media_tagging", "all") or "all",
                "allow_dms_from": _u("allow_dms_from", "following") or "following",
                "trend_location": [{"name": "Worldwide",
                                    "woeid": _u("trend_location_woeid", 1) or 1}],
                "personalized_trends": bool(_u("personalized_trends")),
                "use_cookie_personalization": False})
        if norm == "/account/change_password":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            cur = p.get("current_password") or ""
            new = p.get("new_password") or p.get("password") or ""
            if me["pw_hash"] and not check_pw(cur, me["pw_hash"]):
                return self.error(403, "Current password is incorrect", 32)
            if p.get("password_confirmation") and p["password_confirmation"] != new:
                return self.error(403, "Passwords do not match", 32)
            if len(new) < 6:
                return self.error(403, "Password must be at least 6 characters", 32)
            c.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_pw(new), me_id))
            c.execute("DELETE FROM sessions WHERE user_id=? AND token<>?",
                      (me_id, _oauth_token or ""))
            return self.send_json(user_obj(c, me, me_id))
        if norm == "/account/update_email":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            email = (p.get("email") or "").strip()
            if not me["pw_hash"] or not check_pw(p.get("password") or p.get("current_password") or "", me["pw_hash"]):
                return self.error(403, "Current password is incorrect", 32)
            if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                return self.error(403, "Please enter a valid email address.", 195)
            if email and c.execute("SELECT 1 FROM users WHERE email=? COLLATE NOCASE AND id<>? AND email<>''",
                                   (email, me_id)).fetchone():
                return self.error(403, "This email is already registered on this local server.", 195)
            c.execute("UPDATE users SET email=? WHERE id=?", (email[:100], me_id))
            me = c.execute("SELECT * FROM users WHERE id=?", (me_id,)).fetchone()
            return self.send_json(user_obj(c, me, me_id))
        if norm in ("/account/pin_tweet", "/account/unpin_tweet"):
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            tid = safe_int(p.get("id"))
            t = c.execute("SELECT * FROM tweets WHERE id=? AND user_id=?",
                          (tid, me_id)).fetchone() if tid else None
            if norm.endswith("unpin_tweet"):
                if not t or _col(me, "pinned_tweet_id", 0) != tid:
                    return self.error(403, vm("unpin_wrong"), 195)
                c.execute("UPDATE users SET pinned_tweet_id=0 WHERE id=?", (me_id,))
            elif t:
                c.execute("UPDATE users SET pinned_tweet_id=? WHERE id=?", (tid, me_id))
            else:
                return self.error(404, "No status found with that ID", 144)
            return self.send_json(tweet_obj(c, t, me_id))
        if norm == "/account/remove_profile_banner":
            if not me:
                return self.error(401, vm("auth"), 89)
            try:
                os.remove(os.path.join(DATA_DIR, "banner_%d.img" % me_id))
            except Exception:
                pass
            c.execute("UPDATE users SET banner_removed=1, banner_ver=banner_ver+1"
                      " WHERE id=?", (me_id,))
            u = c.execute("SELECT * FROM users WHERE id=?", (me_id,)).fetchone()
            return self.send_json(user_obj(c, u, me_id))
        if norm in ("/account/update_profile_image", "/account/update_profile_banner",
                    "/account/update_profile_background_image"):
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            kind = ("background" if "background" in norm
                    else "banner" if "banner" in norm else "avatar")
            # The client (LegacyMediaUploader) sends a file part multipart named
            # image for the photo and banner for the cover; and it may also arrive base64 in the same field.
            data = self._multipart_file(kind if kind == "banner" else "image") \
                or self._multipart_file()
            if not data:
                raw_b64 = p.get("image") or p.get("banner") or ""
                if raw_b64:
                    try:
                        import base64 as _b64
                        data = _b64.b64decode(raw_b64)
                    except Exception:
                        data = b""
            if not data:
                return self.error(403, "No image data received", 195)
            _ok, _why = validate_image_bytes(data, profile=True)
            if not _ok:
                return self.error(403, vm("image_format" if _why == "format"
                                          else "image_dims" if _why == "dimensions"
                                          else "image_truncated"), 195)
            with open(os.path.join(DATA_DIR, "%s_%d.img" % (kind, me_id)), "wb") as f:
                f.write(data)
            # Bumping the version number breaks the client cache: the image URL changes, so it appears immediately
            if kind == "background":
                c.execute("UPDATE users SET bg_ver=bg_ver+1, bg_use=1 WHERE id=?",
                          (me_id,))
            elif kind == "banner":
                c.execute("UPDATE users SET banner_ver=banner_ver+1, banner_removed=0"
                          " WHERE id=?", (me_id,))
            else:
                c.execute("UPDATE users SET avatar_ver=avatar_ver+1 WHERE id=?", (me_id,))
            u = c.execute("SELECT * FROM users WHERE id=?", (me_id,)).fetchone()
            return self.send_json(user_obj(c, u, me_id))
        if norm == "/account/update_profile":
            if not me:
                return self.error(401, vm("auth"), 89)
            if "name" in p:
                _name = strip_controls(p["name"]).strip()
                if not _name:
                    return self.error(403, vm("name_empty"), 195)
                c.execute("UPDATE users SET name=? WHERE id=?",
                          (utf16_truncate(_name, 50), me_id))
            if "description" in p:
                c.execute("UPDATE users SET description=? WHERE id=?",
                          (utf16_truncate(strip_controls(p["description"], True), 160), me_id))
            if "location" in p:
                c.execute("UPDATE users SET location=? WHERE id=?",
                          (utf16_truncate(strip_controls(p["location"]).strip(), 30), me_id))
            if p.get("location_place_id") is not None:
                c.execute("UPDATE users SET location_place_id=? WHERE id=?",
                          (str(p["location_place_id"])[:60], me_id))
            if p.get("profile_location") is not None:
                c.execute("UPDATE users SET profile_location=? WHERE id=?",
                          (utf16_truncate(strip_controls(str(p["profile_location"])).strip(), 100), me_id))
            birth = p.get("birthdate") or p.get("birth_date") or ""
            if not birth and p.get("birthdate_year"):
                birth = "%s-%s-%s" % (p.get("birthdate_year"), p.get("birthdate_month", ""),
                                       p.get("birthdate_day", ""))
            if birth:
                c.execute("UPDATE users SET birthdate=? WHERE id=?", (str(birth)[:20], me_id))
            for _bp, _bc in (("birthdate_visibility", "birthdate_visibility"),
                             ("birthdate_year_visibility", "birthdate_year_visibility")):
                if p.get(_bp):
                    c.execute("UPDATE users SET %s=? WHERE id=?" % _bc,
                              (str(p[_bp])[:30], me_id))
            if "url" in p:
                _url = strip_controls(p["url"]).strip()
                if _url:
                    if re.search(r"\s", _url) or re.match(
                            r"(?i)^(javascript|data|vbscript|file):", _url):
                        return self.error(403, vm("url_bad"), 195)
                    if not re.match(r"(?i)^https?://", _url):
                        _url = "https://" + _url
                    if not re.match(r"(?i)^https?://[^/\s]+\.[^/\s]+", _url):
                        return self.error(403, vm("url_bad"), 195)
                c.execute("UPDATE users SET url=? WHERE id=?",
                          (utf16_truncate(_url, 100), me_id))
            u = c.execute("SELECT * FROM users WHERE id=?", (me_id,)).fetchone()
            return self.send_json(user_obj(c, u, me_id))
        if norm in ("/help/settings", "/mobile/settings/guest"):
            return self.send_json({
                "geo_enabled": False, "language": DEFAULT_LANG,
                "sleep_time": {"enabled": False, "start_time": None, "end_time": None},
                "time_zone": {"name": "Riyadh", "tzinfo_name": "Asia/Riyadh", "utc_offset": 10800},
                "trend_location": [{"name": "Worldwide", "woeid": 1}],
                "allow_media_tagging": "all",
                # v14 «exactly stock»: do not enable any hidden feature ourselves.
                # activation removed v13 all of it (18 keys True + the two experiment values):
                # hal_android_hearts_and_likes (hearts; stars are the original),
                # moments_enabled + android_moments_holdback_3670 (Moments),
                # avatar_chooser_enabled + ip_android_avatar_picker_v1_3233
                # (avatar picker), screen_name_change_enabled,
                # enhanced_media_flow_swipe_photos_composer/gallery_enabled,
                # search_features_tap_ahead/reverse_bolding_enabled,
                # lollipop_transitions_enabled, video_compose_import_enabled,
                # dm_group_avatar_enabled, keys vit_* the five,
                # home_timeline_restore_with_anchor,
                # typefaces_android_in_twitter_edit_text_enable.
                # The three visible ones (hearts/Moments/avatar picker) are sent False
                # explicitly — at their original default value — so that any
                # activation saved in the client cache from v13; and the remaining keys
                # that were removed are not sent at all, so the client falls back to its original default.
                # The only ones left off are those that connect externally or break local operation:
                # - ads/commerce: ads_companion*, dynamic_video_ads_global,
                #   commerce_offers/order_history (there is no local ads/payment server).
                # - external measurement/tracking: app_event_track*, scribe_enabled,
                #   app_graph_enabled, tweet_analytics* (opens a help page/
                #   external analytics instead of a working local screen).
                # - external login verification breaks local login (white screen):
                #   native_login_verification_enabled,
                #   login_verification_push_destination_enabled,
                #   login_challenge_enabled,
                #   two_factor_challenge_in_web_view_enabled,
                #   seamful_login_enabled.
                # - external / breaks things locally: app_rating_prompt_enable (external store),
                #   geo_data_provider_enabled (external location provider),
                #   wifi_only_mode (prevents operation on the local network / mobile
                #   data even though the server is on the same phone),
                #   readability_v2_enabled (reading via an external proxy),
                #   sync_blocked_users_enabled (external sync that is dead locally).
                # - custom_timelines_*: its screens request routes that are not stored
                #   locally, so they appear dead/empty; turning them off keeps the original interface.
                # There is no contact-sync key in config in the first place.
                # v15: all activation keys local8/v13 False explicitly
                # by their literal names (not by absence), and the two experiment values
                # "unassigned" — with the app cache cleared 4040013 and enforcing it
                # the original in xv an old cache cannot revive hearts/
                # Moments or any hidden feature.
                "config": dict(
                    {k: {"value": False} for k in (
                    "hal_android_hearts_and_likes", "moments_enabled",
                    "avatar_chooser_enabled", "screen_name_change_enabled",
                    "enhanced_media_flow_swipe_photos_composer_enabled",
                    "enhanced_media_flow_swipe_photos_gallery_enabled",
                    "search_features_tap_ahead_enabled",
                    "search_features_reverse_bolding_enabled",
                    "lollipop_transitions_enabled",
                    "dm_group_avatar_enabled", "dm_rounded_ui_enabled",
                    "android_media_profile_tab_show_videos",
                    "explore_timeline_middle_tab_enabled",
                    "home_timeline_restore_with_anchor",
                    "tweet_retry_on_network_failure_enabled",
                    "typefaces_android_in_twitter_edit_text_enable",
                    "commerce_discovery_vit_collections_enabled",
                    "vit_notable_event_setting_enabled",
                    "vit_notifications_redesign_for_non_verified_users_enabled",
                    "vit_push_setting_followed_verified_for_non_verified_users_enabled",
                    "vit_unlimited_notifications_non_verified_users_enabled",
                    "vit_unlimited_profile_tweets_timeline_non_verified_users_enabled",
                    "vit_verified_followers_for_non_verified_users_enabled",
                    "app_rating_prompt_enable", "ads_companion_enabled",
                    "ads_companion_profile_button_enabled", "app_graph_enabled",
                    "app_event_track_enabled",
                    "app_event_track_production_server_enabled",
                    "scribe_enabled", "commerce_offers_enabled",
                    "commerce_order_history_enabled", "dynamic_video_ads_global",
                    "native_login_verification_enabled",
                    "login_verification_push_destination_enabled",
                    "login_challenge_enabled",
                    "two_factor_challenge_in_web_view_enabled",
                    "seamful_login_enabled",
                    "geo_data_provider_enabled", "wifi_only_mode",
                    "readability_v2_enabled", "sync_blocked_users_enabled",
                    "tweet_analytics_enabled",
                    "tweet_analytics_inline_action_enabled",
                    "custom_timelines_create_enabled",
                    "custom_timelines_curate_enabled",
                    "custom_timelines_destroy_enabled",
                    "custom_timelines_follow_enabled",
                    "custom_timelines_list_entry_point_enabled",
                    "custom_timelines_update_enabled")},
                    android_moments_holdback_3670={"value": "unassigned"},
                    ip_android_avatar_picker_v1_3233={"value": "unassigned"},
                    # v20: real upload tuning. The embedded defaults make a
                    # photo upload in 51200-byte segments (dozens of requests
                    # through a tunnel, any one failing loses the photo) and
                    # forbid importing a video from the gallery at all.
                    video_compose_import_enabled={"value": True},
                    photos_segmented_upload_maximum_segment_size={"value": 1048576},
                    videos_segmented_upload_segment_size_wifi={"value": 1048576},
                    videos_segmented_upload_segment_size_cellular={"value": 524288},
                    videos_segmented_upload_maximum_retry_per_request={"value": 5},
                    # stock 5.75 manifest defaults are true for pinned tweets
                    profile_pinned_tweet_render_enabled={"value": True},
                    profile_pinned_tweet_enable_pin_unpin={"value": True}),
                "reserved_usernames": RESERVED_USERNAMES})
        if norm == "/help/configuration":
            return self.send_json({
                "characters_reserved_per_media": 23, "max_media_per_upload": 4,
                "non_username_paths": [], "photo_size_limit": 10485760,
                "photo_sizes": {k: {"h": v, "w": v, "resize": "fit"} for k, v in
                                [("thumb", 150), ("small", 340), ("medium", 600), ("large", 1024)]},
                "short_url_length": 23, "short_url_length_https": 23})
        if norm in ("/i/config", "/i/anonymize"):
            return self.send_json({})

        # ---- rich timelines (this client) ----
        if norm in ("/search/universal", "/discover/universal"):
            q = (p.get("q") or p.get("query") or "").strip()
            modules = []
            _count = max(1, min(safe_int(p.get("count"), 20) or 20, 100))
            _cursor = safe_int(p.get("cursor") or p.get("next_cursor"))
            _rtype = (p.get("result_type") or "").lower()
            _want_users = _rtype in ("", "users", "user", "all", "mixed")
            _want_tweets = _rtype in ("", "tweets", "tweet", "statuses", "all", "mixed", "recent", "popular")
            if norm == "/discover/universal" and not q:
                tweets = self.tweets_query(c, p, me_id=me_id, social=True)
                for t in tweets:
                    o = tweet_obj(c, t, me_id)
                    if (o.get("user") or {}).get("id"):
                        modules.append({"status": {"data": o, "metadata": {}}})
                return self.send_json({"modules": modules, "metadata": {
                    "prev_cursor": "", "next_cursor": ""}})
            if not q:
                return self.send_json({"modules": [], "metadata": {
                    "cursor": "", "next_cursor": "", "refresh_interval_in_sec": 300}})
            if _want_users and not _cursor:
                _ql = q.lower().lstrip("@#")
                for u in c.execute("SELECT * FROM users WHERE COALESCE(banned,0)=0").fetchall():
                    if _ql in u["screen_name"].lower() or _ql in (u["name"] or "").lower():
                        modules.append({"user": {"data": user_obj(c, u, me_id),
                                                 "metadata": {}}})
                    if len(modules) >= 5:
                        break
            _next = ""
            if _want_tweets:
                _pp = dict(p); _pp["count"] = str(_count + 1)
                if _cursor:
                    _pp["max_id"] = str(_cursor)
                _cands = self.tweets_query(c, _pp, me_id=me_id, social=True)
                _matched = []
                for t in _cands:
                    _au = c.execute("SELECT screen_name FROM users WHERE id=?",
                                    (t["user_id"],)).fetchone()
                    if search_match(clean_media_text(t["text"], []),
                                    _au[0] if _au else "", q):
                        _matched.append(t)
                if len(_matched) > _count:
                    _next = str(_matched[_count - 1]["id"] - 1)
                    _matched = _matched[:_count]
                for t in _matched:
                    o = tweet_obj(c, t, me_id)
                    if (o.get("user") or {}).get("id"):
                        modules.append({"status": {"data": o, "metadata": {}}})
            if norm == "/discover/universal":
                return self.send_json({"modules": modules, "metadata": {
                    "prev_cursor": "", "next_cursor": _next}})
            return self.send_json({"modules": modules, "metadata": {
                "cursor": _next, "next_cursor": _next,
                "refresh_interval_in_sec": 300}})
        if norm == "/trends/timeline":
            return self.send_json({
                "data": [{"title": t, "query": t,
                          "metadata": {"id": "", "type": "trend"}}
                         for t, _n in local_trend_counts(c)],
                "metadata": {"personalized": False,
                             "location": {"name": "Worldwide",
                                          "woeid": safe_int(p.get("woeid"), 1) or 1}}})
        if norm in ("/activity/about_me", "/activity/by_friends"):
            return self.activity_route(c, p, me, me_id, norm)
        if norm == "/activity/about_me/unread":
            if not me:
                return self.error(401, vm("auth"), 89)
            _pos = c.execute("SELECT pos FROM activity_read WHERE user_id=?",
                             (me_id,)).fetchone()
            _pos = _pos[0] if _pos else 0
            _unread = self.activity_items(c, me, me_id, "about_me", p)
            _cnt = len([i for i in _unread if i["max_position"] > _pos])
            return self.send_json({"unread_count": _cnt, "count": _cnt,
                                   "act_read_pos": _pos})
        if norm in ("/timeline/home", "/timeline/user",
                    "/beta/timelines/timeline", "/timelines/custom"):
            if norm == "/timeline/user":
                if p.get("user_id") or p.get("screen_name") or p.get("id"):
                    target = self.find_user(c, p)
                    if not target or is_banned(target):
                        return self.error(404, vm("not_found_user"), 50)
                else:
                    target = me
                if not target:
                    return self.send_json(rich_timeline(c, [], me_id))
                if not can_view_author(c, me_id, target):
                    return self.send_json(rich_timeline(c, [], me_id))
                _where = "AND user_id=?"
                if str(p.get("exclude_pinned_tweets") or "").lower() in ("true", "1"):
                    _where += " AND id<>%d" % (_col(target, "pinned_tweet_id", 0) or 0)
                tweets = self.tweets_query(c, p, _where, (target["id"],),
                                           me_id=me_id, social=False)
                tweets = [t for t in tweets if can_view_tweet(c, me_id, t)]
            elif norm == "/timeline/home":
                tweets = self.tweets_query(c, p, me_id=me_id, social=True,
                                           home=bool(me_id))
            else:
                tweets = self.tweets_query(c, p, me_id=me_id, social=True)
            self._result_count = len(tweets)
            return self.send_json(rich_timeline(
                c, tweets, me_id,
                up_cursor=max(0, safe_int(p.get("up_cursor"))),
                down_cursor=max(0, safe_int(p.get("down_cursor")))))

        # ---- classic timelines ----
        if norm in ("/statuses/home_timeline", "/statuses/mentions_timeline",
                    "/statuses/user_timeline", "/statuses/media_timeline",
                    "/statuses/retweets_of_me", "/favorites/list", "/lists/statuses"):
            _inc_my_rt = str(p.get("include_my_retweet") or "").lower() in ("true", "1")
            if norm == "/statuses/mentions_timeline":
                if not me:
                    return self.error(401, vm("auth"), 89)
                _muted = muted_ids(c, me_id)
                _cands = self.tweets_query(c, dict(p, count="200"),
                                           me_id=me_id, social=True)
                tweets = []
                for t in _cands:
                    if t["user_id"] in (me_id,) or t["user_id"] in _muted:
                        continue
                    if t["retweet_of"]:
                        continue
                    _ents = entities_for(clean_media_text(t["text"], []), c)
                    if any(mn["id"] == me_id for mn in _ents["user_mentions"]):
                        tweets.append(t)
                tweets = tweets[:max(1, min(safe_int(p.get("count"), 50) or 50, 200))]
            elif norm == "/statuses/retweets_of_me":
                if not me:
                    return self.error(401, vm("auth"), 89)
                _count = max(1, min(safe_int(p.get("count"), 50) or 50, 200))
                _max = safe_int(p.get("max_id")); _since = safe_int(p.get("since_id"))
                tweets = [t for t in c.execute(
                    "SELECT t.* FROM tweets t JOIN tweets o ON t.retweet_of=o.id"
                    " JOIN users au ON au.id=t.user_id AND COALESCE(au.banned,0)=0"
                    " WHERE o.user_id=? AND (?=0 OR t.id<=?) AND (?=0 OR t.id>?)"
                    " ORDER BY t.id DESC LIMIT 200",
                    (me_id, _max, _max, _since, _since)).fetchall()
                    if can_view_tweet(c, me_id, t)][: _count]
            elif norm in ("/statuses/user_timeline", "/statuses/media_timeline"):
                if p.get("user_id") or p.get("screen_name") or p.get("id"):
                    target = self.find_user(c, p)
                    if not target or is_banned(target):
                        return self.error(404, vm("not_found_user"), 50)
                else:
                    target = me
                if not target:
                    return self.send_json([])
                if not can_view_author(c, me_id, target):
                    return self.send_json([])
                if norm.endswith("media_timeline"):
                    _cands = self.tweets_query(c, dict(p, count="200"),
                                               "AND user_id=?", (target["id"],))
                    tweets = []
                    for t in _cands:
                        _has = bool((t["media_ids"] or "").strip())
                        if not _has and t["retweet_of"]:
                            _o = c.execute("SELECT media_ids FROM tweets WHERE id=?",
                                           (t["retweet_of"],)).fetchone()
                            _has = bool(_o and (_o[0] or "").strip())
                        if not _has and _col(t, "quoted_status_id", 0):
                            _o = c.execute("SELECT media_ids FROM tweets WHERE id=?",
                                           (t["quoted_status_id"],)).fetchone()
                            _has = bool(_o and (_o[0] or "").strip())
                        if _has and can_view_tweet(c, me_id, t):
                            tweets.append(t)
                    tweets = tweets[:max(1, min(safe_int(p.get("count"), 50) or 50, 200))]
                else:
                    _where = "AND user_id=?"
                    if str(p.get("exclude_replies") or "").lower() in ("true", "1"):
                        _where += " AND COALESCE(in_reply_to_status_id,0)=0"
                    if str(p.get("include_rts") or "true").lower() in ("false", "0"):
                        _where += " AND COALESCE(retweet_of,0)=0"
                    if str(p.get("exclude_pinned_tweets") or "").lower() in ("true", "1"):
                        _where += " AND id<>%d" % (_col(target, "pinned_tweet_id", 0) or 0)
                    tweets = [t for t in self.tweets_query(
                        c, p, _where, (target["id"],)) if can_view_tweet(c, me_id, t)]
            elif norm == "/favorites/list":
                if p.get("user_id") or p.get("screen_name") or p.get("id"):
                    target = self.find_user(c, p)
                    if not target or is_banned(target):
                        return self.error(404, vm("not_found_user"), 50)
                else:
                    target = me
                if not target:
                    return self.send_json([])
                if target["id"] != me_id and _col(target, "protected", 0) \
                        and not follows(c, me_id, target["id"]):
                    return self.send_json([])
                _count = max(1, min(safe_int(p.get("count"), 50) or 50, 200))
                _max = safe_int(p.get("max_id")); _since = safe_int(p.get("since_id"))
                tweets = [t for t in c.execute(
                    "SELECT t.* FROM tweets t JOIN favorites f ON f.tweet_id=t.id"
                    " JOIN users au ON au.id=t.user_id AND COALESCE(au.banned,0)=0"
                    " WHERE f.user_id=? AND (?=0 OR t.id<=?) AND (?=0 OR t.id>?)"
                    " ORDER BY COALESCE(f.created_at,0) DESC, t.id DESC LIMIT 400",
                    (target["id"], _max, _max, _since, _since)).fetchall()
                    if can_view_tweet(c, me_id, t)][: _count]
            elif norm == "/lists/statuses":
                _lst = self.find_list(c, p)
                if not _lst:
                    return self.error(404, vm("not_found_list"), 34)
                if not self.list_visible(c, _lst, me_id):
                    return self.error(403, vm("list_private"), 34)
                _count = max(1, min(safe_int(p.get("count"), 50) or 50, 200))
                _max = safe_int(p.get("max_id")); _since = safe_int(p.get("since_id"))
                tweets = [t for t in c.execute(
                    "SELECT t.* FROM tweets t JOIN list_members m ON m.user_id=t.user_id"
                    " JOIN users au ON au.id=t.user_id AND COALESCE(au.banned,0)=0"
                    " WHERE m.list_id=? AND (?=0 OR t.id<=?) AND (?=0 OR t.id>?)"
                    " ORDER BY t.id DESC LIMIT 400",
                    (_lst["id"], _max, _max, _since, _since)).fetchall()
                    if can_view_tweet(c, me_id, t)][: _count]
            else:
                tweets = self.tweets_query(c, p, me_id=me_id, social=True,
                                           home=bool(me_id))
            return self.send_json([tweet_obj(c, t, me_id,
                                             include_my_retweet=_inc_my_rt)
                                   for t in tweets])

        # ---- Tweets ----
        if norm == "/statuses/update":
            if not me:
                return self.error(401, vm("auth"), 89)
            text = (p.get("status") or "").strip()
            media_ids = []
            _requested_media = re.findall(r"\d+", p.get("media_ids") or "")
            if len(_requested_media) > 4:
                return self.error(403, vm("media_many"), 195)
            for x in _requested_media:
                _mr = media_row(c, x)
                if _mr is not None and (_mr["owner_id"] or 0) not in (0, me_id):
                    return self.error(403, vm("media_other"), 195)
                if _mr is None or not _mr["finalized"]:
                    return self.error(403, vm("media_mixed"), 195)
                if x not in media_ids:
                    media_ids.append(x)
            # quote from app: trailing status URL in text
            quote = safe_int(p.get("quoted_status_id") or p.get("quote_status_id"))
            _qurl, _qtext = extract_quote_url(text)
            if _qurl and not quote:
                quote = _qurl
                text = _qtext
            elif _qurl and _qurl == quote:
                text = _qtext
            reply = safe_int(p.get("in_reply_to_status_id"))
            reply_t = c.execute("SELECT * FROM tweets WHERE id=?", (reply,)).fetchone() if reply else None
            if reply and not reply_t:
                return self.error(403, vm("reply_missing"), 144)
            if quote:
                _qt = c.execute("SELECT * FROM tweets WHERE id=?", (quote,)).fetchone()
                if not _qt:
                    return self.error(403, vm("quote_missing"), 144)
                if not can_view_tweet(c, me_id, _qt):
                    return self.error(403, vm("protected"), 179)
            gate = posting_gate(c, text, media=bool(media_ids), me=me)
            if gate:
                return self.error(gate[0], gate[1], gate[2])
            if not text and not media_ids:
                return self.error(403, "Missing status text", 170)
            _clean = clean_media_text(text, media_ids)
            _dup = c.execute(
                "SELECT id FROM tweets WHERE user_id=? AND text=? AND created_at>=?"
                " AND COALESCE(retweet_of,0)=0",
                (me_id, _clean[:1000], int(time.time()) - 3600)).fetchone()
            if _dup and _clean:
                return self.error(403, vm("duplicate"), 187)
            # media tags: respect allow_media_tagging (ignored if not allowed)
            _tags = []
            for _tid in re.findall(r"\d+", p.get("media_tags") or p.get("tagged_user_ids") or ""):
                _tu = c.execute("SELECT * FROM users WHERE id=?",
                                (safe_int(_tid),)).fetchone()
                if _tu and media_tag_allowed(c, me_id, _tu):
                    _tags.append(str(_tu["id"]))
            _lat = _long = 0.0
            try:
                _lat = float(p.get("lat") or 0); _long = float(p.get("long") or p.get("lng") or 0)
            except Exception:
                _lat = _long = 0.0
            tid = next_id(c, "tweet", 700000000000000001)
            c.execute("INSERT INTO tweets(id,user_id,text,created_at,in_reply_to_status_id,"
                      "in_reply_to_user_id,media_ids,quoted_status_id,possibly_sensitive,"
                      "geo_lat,geo_long,place_id,place_name,lang,media_tags)"
                      " VALUES(?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
                      (tid, me_id, _clean[:1000], int(time.time()), reply,
                       reply_t["user_id"] if reply_t else 0, ",".join(media_ids[:4]),
                       quote,
                       1 if str(p.get("possibly_sensitive") or "").lower() in ("true", "1") else 0,
                       _lat, _long, str(p.get("place_id") or "")[:60],
                       str(p.get("place_name") or "")[:100],
                       detect_lang(_clean), ",".join(_tags)))
            t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
            return self.send_json(tweet_obj(c, t, me_id))
        m = re.match(r"^/statuses/(destroy|retweet|unretweet)/(\d+)$", norm) or \
            (re.match(r"^/statuses/(unretweet)$", norm) if safe_int(p.get("id")) else None) or \
            (re.match(r"^/statuses/(unretweet)$", norm) if safe_int(p.get("id")) else None) or \
            (re.match(r"^/statuses/(unretweet)$", norm) if safe_int(p.get("id")) else None) or \
            (re.match(r"^/statuses/(unretweet)$", norm) if safe_int(p.get("id")) else None)
        if m or norm in ("/statuses/destroy", "/statuses/retweet"):
            tid = int(m.group(2)) if m else safe_int(p.get("id"))
            action = m.group(1) if m else norm.split("/")[-1]
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
            if not t:
                return self.error(404, "No status found with that ID", 144)
            if action == "destroy" and t["user_id"] == me_id:
                c.execute("DELETE FROM tweets WHERE retweet_of=?", (tid,))
                c.execute("UPDATE users SET pinned_tweet_id=0 WHERE pinned_tweet_id=?", (tid,))
            if action == "destroy" and t["user_id"] != me_id:
                # used to respond 200 with fake success while the tweet remained
                return self.error(403, "You cannot delete another user's status", 179)
            if action != "destroy":
                au = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
                if au and is_banned(au):
                    return self.error(404, "No status found with that ID", 144)
                if not can_view_tweet(c, me_id, t):
                    return self.error(403, vm("protected"), 179)
                # retweet of a retweet resolves to the original
                if action == "retweet" and t["retweet_of"]:
                    _orig = c.execute("SELECT * FROM tweets WHERE id=?",
                                      (t["retweet_of"],)).fetchone()
                    if _orig:
                        t = _orig; tid = t["id"]
            if action == "unretweet" and me:
                c.execute("DELETE FROM tweets WHERE user_id=? AND retweet_of=?", (me_id, tid))
            elif action == "destroy" and me and t["user_id"] == me_id:
                _gone_media = [x for x in (t["media_ids"] or "").split(",") if x.strip()]
                c.execute("DELETE FROM tweets WHERE id=?", (tid,))
                c.execute("DELETE FROM favorites WHERE tweet_id=?", (tid,))
                for _mid in _gone_media:
                    _ref = c.execute(
                        "SELECT 1 FROM tweets WHERE media_ids LIKE ?"
                        " OR media_ids LIKE ? OR media_ids LIKE ? OR media_ids=?",
                        (_mid + ",%", "%," + _mid + ",%", "%," + _mid, _mid)).fetchone()
                    _dmref = c.execute(
                        "SELECT 1 FROM dms WHERE media_ids LIKE ? OR media_ids=?",
                        ("%" + _mid + "%", _mid)).fetchone()
                    if not _ref and not _dmref:
                        _mr = c.execute("SELECT ext FROM media WHERE id=?",
                                        (safe_int(_mid),)).fetchone()
                        c.execute("DELETE FROM media WHERE id=?", (safe_int(_mid),))
                        for _e in ([_mr[0]] if _mr else []) + ["jpg", "png", "gif", "mp4", "webp", "mov", "heic"]:
                            try:
                                os.remove(media_file_path(_mid, _e))
                            except Exception:
                                pass
            elif action == "retweet" and me:
                _existing_rt = c.execute(
                    "SELECT * FROM tweets WHERE user_id=? AND retweet_of=?",
                    (me_id, tid)).fetchone()
                if _existing_rt:
                    # a duplicate retweet (double tap / repeated request) returns the existing one
                    return self.send_json(tweet_obj(c, _existing_rt, me_id))
                gate = posting_gate(c, "", me=me)
                if gate:
                    return self.error(gate[0], gate[1], gate[2])
                new_id = next_id(c, "tweet", 700000000000000001)
                c.execute("INSERT INTO tweets(id,user_id,text,created_at,retweet_of)"
                          " VALUES(?,?,?,?,?)",
                          (new_id, me_id, "RT @%s: %s" % (
                              c.execute("SELECT screen_name FROM users WHERE id=?",
                                        (t["user_id"],)).fetchone()[0], t["text"]),
                           int(time.time()), tid))
                t = c.execute("SELECT * FROM tweets WHERE id=?", (new_id,)).fetchone()
            return self.send_json(tweet_obj(c, t, me_id))
        if norm == "/statuses/show":
            t = c.execute("SELECT * FROM tweets WHERE id=?", (safe_int(p.get("id")),)).fetchone()
            if t:
                au = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
                if au and is_banned(au):
                    t = None
            if not t:
                return self.error(404, "No status found with that ID", 144)
            if not can_view_tweet(c, me_id, t):
                return self.error(403, vm("protected"), 179)
            return self.send_json(tweet_obj(
                c, t, me_id,
                include_my_retweet=str(p.get("include_my_retweet") or "").lower() in ("true", "1")))
        if norm == "/statuses/lookup":
            ids = [int(x) for x in re.findall(r"\d+", p.get("id") or "")]
            out = []
            for tid in ids:
                t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                if t:
                    au = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
                    if not (au and is_banned(au)) and can_view_tweet(c, me_id, t):
                        out.append(tweet_obj(c, t, me_id))
            return self.send_json(out)
        if norm in ("/favorites/create", "/favorites/destroy"):
            tid = safe_int(p.get("id"))
            t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
            if t:
                au = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
                if au and is_banned(au):
                    t = None
            if not t or not me:
                return self.error(404, "No status found with that ID", 144)
            if norm.endswith("create") and not can_view_tweet(c, me_id, t):
                return self.error(403, vm("protected"), 179)
            if norm.endswith("create"):
                c.execute("INSERT OR IGNORE INTO favorites(user_id,tweet_id,created_at)"
                          " VALUES(?,?,?)", (me_id, tid, int(time.time())))
            else:
                c.execute("DELETE FROM favorites WHERE user_id=? AND tweet_id=?", (me_id, tid))
            return self.send_json(tweet_obj(c, t, me_id))

        # ---- Search and trends ----
        if norm in ("/search/tweets", "/search"):
            q = (p.get("q") or p.get("query") or "").strip()
            _count = max(1, min(safe_int(p.get("count"), 20) or 20, 100))
            tweets = []
            if q:
                _pp = dict(p); _pp["count"] = "200"
                for t in self.tweets_query(c, _pp, me_id=me_id, social=True):
                    _au = c.execute("SELECT screen_name FROM users WHERE id=?",
                                    (t["user_id"],)).fetchone()
                    if search_match(clean_media_text(t["text"], []),
                                    _au[0] if _au else "", q):
                        tweets.append(t)
                    if len(tweets) > _count:
                        break
            _next = ""
            if len(tweets) > _count:
                _next = "?max_id=%d&q=%s" % (tweets[_count - 1]["id"] - 1,
                                             _urlquote(q, safe=""))
                tweets = tweets[:_count]
            _since = safe_int(p.get("since_id"))
            return self.send_json({
                "statuses": [tweet_obj(c, t, me_id) for t in tweets],
                "search_metadata": {"completed_in": 0.01,
                                    "max_id": tweets[0]["id"] if tweets else 0,
                                    "max_id_str": str(tweets[0]["id"]) if tweets else "0",
                                    "query": q, "count": len(tweets),
                                    "since_id": _since, "since_id_str": str(_since),
                                    "next_results": _next,
                                    "refresh_url": ("?since_id=%d&q=%s" % (
                                        tweets[0]["id"] if tweets else _since,
                                        _urlquote(q, safe="")))}})
        if norm == "/search/typeahead":
            q = (p.get("q") or "").strip().lstrip("@#").lower()
            if not q:
                return self.send_json({"users": [], "topics": [],
                                       "hashtags": [], "oneclick": [],
                                       "events": [], "num_results": 0})
            limit = max(1, min(safe_int(p.get("count"), 10) or 10, 20))
            _rtype = (p.get("result_type") or "").lower()
            users = []
            if _rtype in ("", "users", "user", "all"):
                users = [user_obj(c, u, me_id) for u in c.execute("SELECT * FROM users").fetchall()
                         if not is_banned(u) and (q in u["screen_name"].lower()
                                                  or q in (u["name"] or "").lower())][:limit]
            tag_names = []
            if _rtype in ("", "topics", "hashtags", "all"):
                tag_names = [t for t, _n in local_trend_counts(c, 50)
                             if q in t.lower().lstrip("#")][:limit]
            oneclick = []
            if me:
                for r in c.execute("SELECT * FROM saved_searches WHERE user_id=?"
                                   " ORDER BY position, id", (me_id,)).fetchall():
                    if q in (r["query"] or "").lower():
                        oneclick.append({"query": r["query"], "name": r["query"]})
            topics = [{"topic": t.lstrip("#")} for t in tag_names]
            hashtags = [{"hashtag": t} for t in tag_names]
            return self.send_json({"users": users, "topics": topics,
                                   "hashtags": hashtags, "oneclick": oneclick,
                                   "events": [],
                                   "num_results": len(users) + len(topics)
                                   + len(hashtags) + len(oneclick)})
        if norm in ("/trends/place", "/trends/plus"):
            _woeid = safe_int(p.get("id") or p.get("woeid"), 1) or 1
            trends = [{"name": t, "url": "%s/search?q=%s" % (public_base(), _urlquote(t, safe="")),
                       "promoted_content": None, "query": t, "tweet_volume": n}
                      for t, n, _f in _trend_data(c)]
            if norm == "/trends/plus":
                # parser trends/plus in the client (search/s) is not a timeline parser:
                # expects {modules:[{"trend":{name,target:{query},...}}],
                # metadata:{timestamp,refresh_interval_millis,woeid}}.
                # responding in the rich timeline format left it with no modules/metadata
                # so the search/discover screen hung on opening.
                modules = []
                for i, (t, n, _first) in enumerate(_trend_data(c)):
                    modules.append({"trend": {
                        "name": t, "description": "", "meta_description": "",
                        "id": 0, "rank": i + 1,
                        # context.tweet_count.count the client reads it without checking
                        "context": {
                            "trend_start_millis": int(_first * 1000),
                            "tweet_count": {"count": n,
                                            "duration_minutes": 60},
                            "related_queries": [],
                        },
                        "target": {"query": t, "pinned_tweets": []},
                    }})
                return self.send_json({
                    "modules": modules,
                    "metadata": {
                        "timestamp": int(time.time() * 1000),
                        "refresh_interval_millis": 300000,
                        "context_mode": "full",
                        "woeid": {"name": "Worldwide", "id": _woeid},
                    }})
            return self.send_json([{"trends": trends, "as_of": tw_date(int(time.time())),
                                    "created_at": tw_date(int(time.time())),
                                    "locations": [{"name": "Worldwide", "woeid": _woeid}]}])
        if norm in ("/trends/available", "/trends/closest"):
            loc = {"name": "Worldwide", "placeType": {"code": 19, "name": "Supername"},
                   "url": public_base(), "parentid": 0, "country": "",
                   "woeid": 1, "countryCode": None}
            return self.send_json([loc] if norm.endswith("available") else loc)

        # ---- Users and following ----
        if norm == "/users/show":
            u = self.find_user(c, p)
            if u and is_banned(u):
                u = None
            if not u:
                return self.error(404, "User not found", 50)
            return self.send_json(user_obj(c, u, me_id))
        if norm in ("/users/lookup", "/users/search"):
            if norm == "/users/search":
                q = (p.get("q") or "").lower()
                rows = [u for u in c.execute("SELECT * FROM users").fetchall()
                        if not is_banned(u) and (q in u["screen_name"].lower() or q in u["name"].lower())]
            else:
                rows = []
                for sn in (p.get("screen_name") or "").split(","):
                    if sn.strip():
                        u = c.execute("SELECT * FROM users WHERE screen_name=? COLLATE NOCASE",
                                      (sn.strip().lstrip("@"),)).fetchone()
                        if u: rows.append(u)
                for uid in re.findall(r"\d+", p.get("user_id") or ""):
                    u = c.execute("SELECT * FROM users WHERE id=?", (int(uid),)).fetchone()
                    if u: rows.append(u)
            rows = [u for u in rows if not is_banned(u)]
            if norm == "/users/search":
                _count = max(1, min(safe_int(p.get("count"), 20) or 20, 100))
                _page = max(1, safe_int(p.get("page"), 1) or 1)
                rows = rows[(_page - 1) * _count:_page * _count]
            return self.send_json([user_obj(c, u, me_id) for u in rows])
        if norm in ("/friends/list", "/followers/list", "/friends/ids", "/followers/ids",
                    "/followers/vit/list"):
            if p.get("user_id") or p.get("screen_name") or p.get("id"):
                target = self.find_user(c, p)
                if not target or is_banned(target):
                    return self.error(404, vm("not_found_user"), 50)
            else:
                target = me
            if not target:
                return self.send_json(cursor_obj([], 0))
            if norm.startswith("/friends"):
                rows = c.execute("SELECT u.* FROM users u JOIN follows f ON f.followee_id=u.id"
                                 " WHERE f.follower_id=? AND COALESCE(u.banned,0)=0"
                                 " ORDER BY u.id", (target["id"],)).fetchall()
            else:
                rows = c.execute("SELECT u.* FROM users u JOIN follows f ON f.follower_id=u.id"
                                 " WHERE f.followee_id=? AND COALESCE(u.banned,0)=0"
                                 " ORDER BY u.id", (target["id"],)).fetchall()
            page, nxt = paginate_users(c, rows, p, me_id)
            if norm.endswith("/ids"):
                return self.send_json({"ids": [u["id"] for u in page],
                                       "next_cursor": nxt, "next_cursor_str": str(nxt),
                                       "previous_cursor": 0, "previous_cursor_str": "0"})
            return self.send_json(cursor_obj(
                [user_obj(c, u, me_id) for u in page], nxt))
        if norm in ("/friendships/create", "/friendships/destroy"):
            target = self.find_user(c, p)
            if not me:
                return self.error(401, vm("auth"), 89)
            if not target:
                return self.error(404, vm("not_found_user"), 50)
            if target["id"] == me_id:
                return self.error(403, vm("self"), 195)
            if norm.endswith("create"):
                if is_banned(target):
                    return self.error(403, vm("banned_user"), 64)
                _ab, _ba = blocked_pair(c, me_id, target["id"])
                if _ab or _ba:
                    return self.error(403, vm("blocked"), 179)
                if _col(target, "protected", 0) and not follows(c, me_id, target["id"]):
                    c.execute("INSERT OR IGNORE INTO follow_requests"
                              "(requester_id,target_id,created_at) VALUES(?,?,?)",
                              (me_id, target["id"], int(time.time())))
                else:
                    c.execute("INSERT OR IGNORE INTO follows(follower_id,followee_id)"
                              " VALUES(?,?)", (me_id, target["id"]))
            else:
                c.execute("DELETE FROM follows WHERE follower_id=? AND followee_id=?",
                          (me_id, target["id"]))
                c.execute("DELETE FROM follow_requests WHERE requester_id=?"
                          " AND target_id=?", (me_id, target["id"]))
            target = c.execute("SELECT * FROM users WHERE id=?",
                               (target["id"],)).fetchone()
            return self.send_json(user_obj(c, target, me_id))
        if norm == "/friendships/show":
            target = self.find_user(c, p)
            # source_id/target_id are explicit in this client; otherwise, me ← the target
            target = self.find_user(c, p)
            def _by_sn(sn):
                return c.execute("SELECT * FROM users WHERE screen_name=? COLLATE NOCASE",
                                 ((sn or "").lstrip("@"),)).fetchone() if sn else None
            src = (c.execute("SELECT * FROM users WHERE id=?",
                             (safe_int(p.get("source_id")),)).fetchone()
                   if p.get("source_id") else _by_sn(p.get("source_screen_name")) or me)
            tgt = (c.execute("SELECT * FROM users WHERE id=?",
                             (safe_int(p.get("target_id")),)).fetchone()
                   if p.get("target_id") else _by_sn(p.get("target_screen_name")) or target)
            def _rel(a, b):
                if not a or not b:
                    return {"id": 0, "id_str": "0", "screen_name": "",
                            "following": False, "followed_by": False}
                f = c.execute("SELECT * FROM follows WHERE follower_id=? AND followee_id=?",
                              (a["id"], b["id"])).fetchone()
                return {"id": a["id"], "id_str": str(a["id"]),
                        "screen_name": a["screen_name"], "verified": bool(a["verified"]),
                        "following": f is not None,
                        "followed_by": c.execute(
                            "SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?",
                            (b["id"], a["id"])).fetchone() is not None,
                        "can_dm": dm_allowed(c, a["id"], b),
                        "follow_request_sent": follow_requested(c, a["id"], b["id"]),
                        "blocked_by": c.execute(
                            "SELECT 1 FROM blocks WHERE user_id=? AND target_id=?",
                            (b["id"], a["id"])).fetchone() is not None,
                        "blocking": c.execute(
                            "SELECT 1 FROM blocks WHERE user_id=? AND target_id=?",
                            (a["id"], b["id"])).fetchone() is not None,
                        "muting": c.execute(
                            "SELECT 1 FROM mutes WHERE user_id=? AND target_id=?",
                            (a["id"], b["id"])).fetchone() is not None,
                        "want_retweets": bool(f["want_retweets"]) if f and "want_retweets" in f.keys() else True,
                        "all_replies": False, "marked_spam": False,
                        "notifications_enabled": bool(f["notifications"]) if f and "notifications" in f.keys() else False}
            return self.send_json({"relationship": {"target": _rel(tgt, src),
                                                    "source": _rel(src, tgt)}})
        if norm == "/friendships/lookup":
            out = []
            _lookup_ids = [safe_int(x) for x in re.findall(r"\d+", p.get("user_id") or "")]
            for _sn in (p.get("screen_name") or "").split(","):
                if _sn.strip():
                    _u = c.execute("SELECT id FROM users WHERE screen_name=? COLLATE NOCASE",
                                   (_sn.strip().lstrip("@"),)).fetchone()
                    if _u:
                        _lookup_ids.append(_u[0])
            for uid in _lookup_ids:
                u = c.execute("SELECT * FROM users WHERE id=?", (safe_int(uid),)).fetchone()
                if not u or is_banned(u):
                    continue
                conns = []
                if me and c.execute("SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?",
                                    (me_id, u["id"])).fetchone():
                    conns.append("following")
                if me and c.execute("SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?",
                                    (u["id"], me_id)).fetchone():
                    conns.append("followed_by")
                if me and c.execute("SELECT 1 FROM blocks WHERE user_id=? AND target_id=?",
                                    (me_id, u["id"])).fetchone():
                    conns.append("blocking")
                if me and c.execute("SELECT 1 FROM mutes WHERE user_id=? AND target_id=?",
                                    (me_id, u["id"])).fetchone():
                    conns.append("muting")
                if not conns:
                    conns.append("none")
                out.append({"name": u["name"], "screen_name": u["screen_name"],
                            "id": u["id"], "id_str": str(u["id"]), "verified": bool(u["verified"]), "connections": conns})
            return self.send_json(out)
        if norm.startswith("/users/recommendations") or norm.startswith("/suggestions"):
            # suggest only people they do not follow yet; returning the same followed accounts makes
            # the screen refresh endlessly. Empty = no new suggestions.
            rows = c.execute(
                "SELECT * FROM users WHERE COALESCE(banned,0)=0 AND id<>? AND id NOT IN"
                " (SELECT followee_id FROM follows WHERE follower_id=?)",
                (me_id or 0, me_id or 0)).fetchall()
            return self.send_json([user_obj(c, u, me_id) for u in rows])
        if norm == "/contacts/upload_and_match":
            # We never store contacts or log them; an empty response in the format of
            # the lists the parser reads, so the client finishes its pages and ends.
            return self.send_json({"users": [], "matches": [], "num_users": 0,
                                   "count": 0})
        if norm == "/prompts/suggest":
            return self.send_json({})

        # ---- Lists, messages, and more ----
        if norm == "/lists/create":
            if not me:
                return self.error(401, vm("auth"), 89)
            _name = strip_controls(p.get("name") or "").strip()
            if not _name or _utf16_len(_name) > 25:
                return self.error(403, vm("list_name"), 195)
            _mode = (p.get("mode") or "public").lower()
            if _mode not in ("public", "private"):
                return self.error(403, vm("list_mode"), 195)
            _slug = slugify(_name) or "list"
            _base, _i = _slug, 2
            while c.execute("SELECT 1 FROM lists WHERE owner_id=? AND slug=?",
                            (me_id, _slug)).fetchone():
                _slug = "%s-%d" % (_base, _i); _i += 1
            lid = next_id(c, "list", 5001)
            c.execute("INSERT INTO lists(id,owner_id,name,description,mode,created_at,slug)"
                      " VALUES(?,?,?,?,?,?,?)",
                      (lid, me_id, _name, (p.get("description") or "")[:100],
                       _mode, int(time.time()), _slug))
            lst = c.execute("SELECT * FROM lists WHERE id=?", (lid,)).fetchone()
            return self.send_json(self.list_obj(c, lst, me_id))
        if norm in ("/lists/list", "/lists/ownerships", "/lists/memberships",
                    "/lists/subscriptions", "/memberships", "/ownerships", "/subscriptions"):
            if p.get("user_id") or p.get("screen_name"):
                target = self.find_user(c, p)
                if not target:
                    return self.error(404, vm("not_found_user"), 50)
            else:
                target = me
            if not target:
                rows = []
            elif norm.endswith("memberships"):
                rows = c.execute("SELECT l.* FROM lists l JOIN list_members m ON m.list_id=l.id"
                                 " WHERE m.user_id=? ORDER BY l.id", (target["id"],)).fetchall()
            elif norm.endswith("subscriptions"):
                rows = c.execute("SELECT l.* FROM lists l JOIN list_subscribers m ON m.list_id=l.id"
                                 " WHERE m.user_id=? ORDER BY l.id", (target["id"],)).fetchall()
            else:
                rows = c.execute("SELECT * FROM lists WHERE owner_id=? ORDER BY id",
                                 (target["id"],)).fetchall()
            rows = [r for r in rows if self.list_visible(c, r, me_id)]
            if norm == "/lists/list":
                return self.send_json([self.list_obj(c, r, me_id) for r in rows])
            _count = max(1, min(safe_int(p.get("count"), 100) or 100, 200))
            _cursor = safe_int(p.get("cursor"))
            _start = _cursor if _cursor > 0 else 0
            _page = rows[_start:_start + _count]
            _nxt = _start + _count if _start + _count < len(rows) else 0
            return self.send_json({"lists": [self.list_obj(c, r, me_id) for r in _page],
                                   "next_cursor": _nxt, "next_cursor_str": str(_nxt),
                                   "previous_cursor": 0, "previous_cursor_str": "0"})
        if norm in ("/lists/update", "/lists/destroy", "/lists/show"):
            lst = self.find_list(c, p)
            if not lst:
                return self.error(404, vm("not_found_list"), 34)
            lid = lst["id"]
            if norm == "/lists/show" and not self.list_visible(c, lst, me_id):
                return self.error(403, vm("list_private"), 34)
            if norm in ("/lists/update", "/lists/destroy") and (not me or lst["owner_id"] != me_id):
                return self.error(403, vm("list_private"), 34)
            if norm == "/lists/destroy":
                _obj = self.list_obj(c, lst, me_id)
                c.execute("DELETE FROM list_members WHERE list_id=?", (lid,))
                c.execute("DELETE FROM list_subscribers WHERE list_id=?", (lid,))
                c.execute("DELETE FROM lists WHERE id=?", (lid,))
                _obj["member_count"] = 0; _obj["subscriber_count"] = 0
                return self.send_json(_obj)
            if norm == "/lists/update":
                if p.get("name") is not None:
                    _name = strip_controls(p["name"]).strip()
                    if not _name or _utf16_len(_name) > 25:
                        return self.error(403, vm("list_name"), 195)
                    _slug = slugify(_name) or _col(lst, "slug", "") or "list"
                    _base, _i = _slug, 2
                    while c.execute("SELECT 1 FROM lists WHERE owner_id=? AND slug=?"
                                    " AND id<>?", (me_id, _slug, lid)).fetchone():
                        _slug = "%s-%d" % (_base, _i); _i += 1
                    c.execute("UPDATE lists SET name=?, slug=? WHERE id=?",
                              (_name, _slug, lid))
                if p.get("description") is not None:
                    c.execute("UPDATE lists SET description=? WHERE id=?",
                              (p["description"][:100], lid))
                if p.get("mode") is not None:
                    _mode = str(p["mode"]).lower()
                    if _mode not in ("public", "private"):
                        return self.error(403, vm("list_mode"), 195)
                    c.execute("UPDATE lists SET mode=? WHERE id=?", (_mode, lid))
                lst = c.execute("SELECT * FROM lists WHERE id=?", (lid,)).fetchone()
            return self.send_json(self.list_obj(c, lst, me_id))
        if norm in ("/lists/members/create", "/lists/members/destroy",
                    "/lists/members/show", "/lists/members", "/lists/subscribers",
                    "/lists/subscribers/create", "/lists/subscribers/destroy",
                    "/lists/subscribers/show", "/lists/members/create_all",
                    "/lists/members/destroy_all"):
            _lst = self.find_list(c, p)
            if not _lst:
                return self.error(404, vm("not_found_list"), 34)
            lid = _lst["id"]
            target = self.find_user(c, p)
            table = "list_subscribers" if "/subscribers" in norm else "list_members"
            if norm.endswith(("/create", "/destroy", "/create_all", "/destroy_all")):
                if not me:
                    return self.error(401, vm("auth"), 89)
                if table == "list_members" and _lst["owner_id"] != me_id:
                    return self.error(403, vm("list_private"), 34)
                if table == "list_subscribers" and not self.list_visible(c, _lst, me_id):
                    return self.error(403, vm("list_private"), 34)
            elif not self.list_visible(c, _lst, me_id):
                return self.error(403, vm("list_private"), 34)
            if norm.endswith(("/create_all", "/destroy_all")):
                _ids = [safe_int(x) for x in re.findall(r"\d+", p.get("user_id") or "")]
                for _sn in (p.get("screen_name") or "").split(","):
                    if _sn.strip():
                        _u = c.execute("SELECT id FROM users WHERE screen_name=?"
                                       " COLLATE NOCASE", (_sn.strip().lstrip("@"),)).fetchone()
                        if _u:
                            _ids.append(_u[0])
                for _uid in _ids:
                    if c.execute("SELECT 1 FROM users WHERE id=?", (_uid,)).fetchone():
                        if norm.endswith("/create_all"):
                            c.execute("INSERT OR IGNORE INTO %s(list_id,user_id)"
                                      " VALUES(?,?)" % table, (lid, _uid))
                        else:
                            c.execute("DELETE FROM %s WHERE list_id=? AND user_id=?"
                                      % table, (lid, _uid))
                return self.send_json(self.list_obj(c, _lst, me_id))
            actor = target if table == "list_members" else me
            if norm.endswith("/create"):
                if not actor:
                    return self.error(404, vm("not_found_user"), 50)
                c.execute("INSERT OR IGNORE INTO %s(list_id,user_id) VALUES(?,?)"
                          % table, (lid, actor["id"]))
                return self.send_json(self.list_obj(c, _lst, me_id))
            if norm.endswith("/destroy"):
                if actor:
                    c.execute("DELETE FROM %s WHERE list_id=? AND user_id=?"
                              % table, (lid, actor["id"]))
                return self.send_json(self.list_obj(c, _lst, me_id))
            if norm.endswith("/show"):
                if not target:
                    return self.error(404, vm("not_found_user"), 50)
                if not c.execute("SELECT 1 FROM %s WHERE list_id=? AND user_id=?"
                                 % table, (lid, target["id"])).fetchone():
                    return self.error(404, vm("not_found_user"), 50)
                return self.send_json(user_obj(c, target, me_id))
            rows = c.execute("SELECT u.* FROM users u JOIN %s m ON m.user_id=u.id"
                             " WHERE m.list_id=? AND COALESCE(u.banned,0)=0"
                             " ORDER BY u.id" % table, (lid,)).fetchall()
            page, nxt = paginate_users(c, rows, p, me_id)
            return self.send_json(cursor_obj(
                [user_obj(c, u, me_id) for u in page], nxt))
        if norm in ("/direct_messages", "/direct_messages/sent"):
            if not me:
                return self.error(401, vm("auth"), 89)
            _rows, _more = self.dm_visible_rows(c, me_id, p=dict(p, count="200"))
            if norm == "/direct_messages/sent":
                _rows = [d for d in _rows if d["sender_id"] == me_id]
            else:
                _rows = [d for d in _rows if d["recipient_id"] == me_id
                         or (self.dm_conv_of(d) not in
                             ("%d-%d" % tuple(sorted((d["sender_id"], d["recipient_id"]))))
                             and d["sender_id"] != me_id)]
            _count = max(1, min(safe_int(p.get("count"), 20) or 20, 200))
            _max = safe_int(p.get("max_id")); _since = safe_int(p.get("since_id"))
            _rows = [d for d in _rows if (not _max or d["id"] <= _max)
                     and (not _since or d["id"] > _since)][: _count]
            def _classic(d):
                _e = self.dm_entry(c, d, me_id)["message"]["message_data"]
                _su = c.execute("SELECT * FROM users WHERE id=?",
                                (d["sender_id"],)).fetchone()
                _ru = c.execute("SELECT * FROM users WHERE id=?",
                                (d["recipient_id"],)).fetchone()
                return {"id": d["id"], "id_str": str(d["id"]),
                        "text": _e["text"], "entities": _e["entities"],
                        "created_at": tw_date(d["created_at"]),
                        "sender_id": d["sender_id"],
                        "recipient_id": d["recipient_id"],
                        "sender_id_str": str(d["sender_id"]),
                        "recipient_id_str": str(d["recipient_id"]),
                        "sender": user_obj(c, _su, me_id) if _su else {},
                        "recipient": user_obj(c, _ru, me_id) if _ru else {}}
            return self.send_json([_classic(d) for d in _rows])
        if norm in ("/dm/new", "/direct_messages/new"):
            if not me:
                return self.error(401, vm("auth"), 89)
            text = (p.get("text") or "").strip()
            recipients = [safe_int(x) for x in re.findall(
                r"\d+", p.get("recipient_ids") or p.get("recipient_id")
                or p.get("user_id") or "")]
            conv_id = (p.get("conversation_id") or "").strip()
            if conv_id and not recipients:
                recipients = [i for i in self.dm_participant_ids(c, conv_id)
                              if i != me_id]
                if me_id not in self.dm_participant_ids(c, conv_id):
                    return self.error(403, vm("dm_conv"), 32)
            if not recipients and p.get("screen_name"):
                t = self.find_user(c, p)
                recipients = [t["id"]] if t else []
            recipients = [r for r in dict.fromkeys(recipients) if r]
            if recipients == [me_id]:
                return self.error(403, vm("dm_self"), 195)
            recipients = [r for r in recipients if r != me_id]
            dm_media = []
            _dm_requested = re.findall(r"\d+", p.get("media_ids")
                                       or p.get("media_id") or "")
            for x in _dm_requested:
                _mr = media_row(c, x)
                if _mr is not None and (_mr["owner_id"] or 0) not in (0, me_id):
                    return self.error(403, vm("media_other"), 195)
                if _mr is None or not _mr["finalized"]:
                    return self.error(403, vm("media_mixed"), 195)
                if x not in dm_media:
                    dm_media.append(x)
            _tweet_id = safe_int(p.get("tweet_id") or p.get("shared_tweet_id"))
            if _tweet_id and not c.execute("SELECT 1 FROM tweets WHERE id=?",
                                           (_tweet_id,)).fetchone():
                return self.error(404, "No status found with that ID", 144)
            if (not text and not dm_media and not _tweet_id) or not recipients:
                return self.error(403, "Missing text or recipient", 32)
            for rid in recipients:
                ru = c.execute("SELECT * FROM users WHERE id=?", (rid,)).fetchone()
                if not ru or is_banned(ru):
                    return self.error(403, vm("not_found_user"), 34)
                if not conv_id and not dm_allowed(c, me_id, ru):
                    return self.error(403, vm("dm_none"), 179)
            if conv_id:
                _cid = conv_id
            elif len(recipients) > 1:
                _cid = str(next_id(c, "dmconv", 600000000000000001))
                c.execute("INSERT OR REPLACE INTO dm_conversations"
                          "(id,name,created_by,created_at,sort_ts) VALUES(?,?,?,?,?)",
                          (_cid, "", me_id, int(time.time()), int(time.time())))
                for _uid in [me_id] + recipients:
                    c.execute("INSERT OR IGNORE INTO dm_participants"
                              "(conv_id,user_id) VALUES(?,?)", (_cid, _uid))
            else:
                _cid = "%d-%d" % tuple(sorted((me_id, recipients[0])))
            did = next_id(c, "dm", 900000000000000001)
            c.execute("INSERT INTO dms(id,sender_id,recipient_id,text,created_at,"
                      "media_ids,conversation_id,attachment_tweet_id,request_id)"
                      " VALUES(?,?,?,?,?,?,?,?,?)",
                      (did, me_id, recipients[0] if len(recipients) == 1 else 0,
                       clean_media_text(text, dm_media)[:1000], int(time.time()),
                       ",".join(dm_media[:4]), _cid, _tweet_id,
                       str(p.get("request_id") or "")[:60]))
            c.execute("DELETE FROM dm_hidden WHERE conv_id=?", (_cid,))
            row = c.execute("SELECT * FROM dms WHERE id=?", (did,)).fetchone()
            if norm == "/direct_messages/new":
                _e = self.dm_entry(c, row, me_id)["message"]["message_data"]
                _ru = c.execute("SELECT * FROM users WHERE id=?",
                                (recipients[0],)).fetchone()
                return self.send_json({
                    "id": did, "id_str": str(did), "text": _e["text"],
                    "entities": _e["entities"],
                    "created_at": tw_date(row["created_at"]),
                    "sender_id": me_id, "recipient_id": recipients[0],
                    "sender_id_str": str(me_id),
                    "recipient_id_str": str(recipients[0]),
                    "sender": user_obj(c, me, me_id),
                    "recipient": user_obj(c, _ru, me_id) if _ru else {}})
            _payload = self.dm_payload(c, me_id, [row])
            if p.get("request_id"):
                _payload["request_id"] = str(p["request_id"])
            return self.send_json(_payload)
        if norm in ("/dm/user_inbox", "/dm/user_updates"):
            if not me:
                return self.error(401, vm("auth"), 89)
            _pp = dict(p)
            if norm == "/dm/user_updates" and p.get("cursor"):
                _pp["max_id"] = p["cursor"]
            rows, _more = self.dm_visible_rows(c, me_id, p=_pp)
            return self.send_json(self.dm_payload(
                c, me_id, rows, has_more=_more, envelope="user_inbox"))
        if norm == "/dm/conversation":
            if not me:
                return self.error(401, vm("auth"), 89)
            conv_id = (p.get("conversation_id") or "").strip()
            if not conv_id:
                return self.error(403, vm("dm_conv"), 32)
            parts = self.dm_participant_ids(c, conv_id)
            if me_id not in parts:
                return self.error(403, vm("dm_conv"), 32)
            rows, _more = self.dm_visible_rows(c, me_id, conv_id=conv_id, p=p)
            return self.send_json(self.dm_payload(
                c, me_id, rows, has_more=_more, envelope="conversation"))
        if norm == "/dm/permissions":
            if not me:
                return self.error(401, vm("auth"), 89)
            _ids = [safe_int(x) for x in re.findall(r"\d+", p.get("user_id") or "")]
            _sns = [x.strip().lstrip("@") for x in
                    (p.get("screen_name") or "").split(",") if x.strip()]
            _users, _id_keys, _sn_keys = {}, {}, {}
            for _uid in _ids:
                _u = c.execute("SELECT * FROM users WHERE id=?", (_uid,)).fetchone()
                if _u:
                    _can = dm_allowed(c, me_id, _u)
                    _users[str(_uid)] = {"can_dm": _can,
                                         "can_dm_group": _can}
                    _id_keys[str(_uid)] = _can
            for _sn in _sns:
                _u = c.execute("SELECT * FROM users WHERE screen_name=?"
                               " COLLATE NOCASE", (_sn,)).fetchone()
                if _u:
                    _can = dm_allowed(c, me_id, _u)
                    _users[str(_u["id"])] = {"can_dm": _can,
                                             "can_dm_group": _can}
                    _sn_keys[_u["screen_name"]] = _can
            return self.send_json({"permissions": {
                "id_keys": _id_keys, "screen_name_keys": _sn_keys,
                "users": _users}})
        if norm in ("/dm/conversation/delete", "/dm/destroy",
                    "/direct_messages/destroy"):
            if not me:
                return self.error(401, vm("auth"), 89)
            _mid = safe_int(p.get("dm_id") or p.get("id"))
            if norm.endswith("/destroy") and _mid:
                c.execute("INSERT OR IGNORE INTO dm_hidden_msgs(user_id,dm_id)"
                          " VALUES(?,?)", (me_id, _mid))
            else:
                conv_id = (p.get("conversation_id") or "").strip()
                if conv_id:
                    c.execute("INSERT OR IGNORE INTO dm_hidden(user_id,conv_id)"
                              " VALUES(?,?)", (me_id, conv_id))
            return self.send_json(self.dm_payload(c, me_id, []))
        if norm.startswith("/dm/") and any(k in norm for k in (
                "mark_read", "update_last_seen", "update_name",
                "add_participants", "enable_notifications",
                "disable_notifications", "report_spam")):
            if not me:
                return self.error(401, vm("auth"), 89)
            conv_id = (p.get("conversation_id") or "").strip()
            if "report_spam" in norm:
                _target = self.find_user(c, p)
                if _target and _target["id"] != me_id:
                    self.do_block(c, me_id, _target["id"])
                return self.send_json(self.dm_payload(c, me_id, []))
            if "update_last_seen" in norm or "mark_read" in norm:
                _ev = safe_int(p.get("last_seen_event_id")
                               or p.get("event_id") or p.get("id"))
                if _ev:
                    c.execute("UPDATE users SET dm_last_seen=MAX(COALESCE(dm_last_seen,0),?)"
                              " WHERE id=?", (_ev, me_id))
                    if conv_id:
                        c.execute("INSERT OR IGNORE INTO dm_participants"
                                  "(conv_id,user_id) VALUES(?,?)", (conv_id, me_id))
                        c.execute("UPDATE dm_participants SET last_read_event_id=?"
                                  " WHERE conv_id=? AND user_id=?",
                                  (_ev, conv_id, me_id))
                rows, _more = self.dm_visible_rows(c, me_id, p=p)
                return self.send_json(self.dm_payload(
                    c, me_id, rows, has_more=_more, envelope="user_inbox"))
            if not conv_id or me_id not in self.dm_participant_ids(c, conv_id):
                return self.error(403, vm("dm_conv"), 32)
            if "update_name" in norm:
                c.execute("INSERT OR IGNORE INTO dm_conversations(id,created_by)"
                          " VALUES(?,?)", (conv_id, me_id))
                c.execute("UPDATE dm_conversations SET name=? WHERE id=?",
                          (strip_controls(p.get("name") or "").strip()[:50], conv_id))
            elif "add_participants" in norm:
                _new = [safe_int(x) for x in re.findall(
                    r"\d+", p.get("user_id") or p.get("recipient_ids") or "")]
                # promote a 1-1 into a group conversation row
                c.execute("INSERT OR IGNORE INTO dm_conversations(id,created_by)"
                          " VALUES(?,?)", (conv_id, me_id))
                for _uid in self.dm_participant_ids(c, conv_id) + _new:
                    if c.execute("SELECT 1 FROM users WHERE id=?",
                                 (_uid,)).fetchone():
                        c.execute("INSERT OR IGNORE INTO dm_participants"
                                  "(conv_id,user_id) VALUES(?,?)", (conv_id, _uid))
            elif "notifications" in norm:
                c.execute("INSERT OR IGNORE INTO dm_participants(conv_id,user_id)"
                          " VALUES(?,?)", (conv_id, me_id))
                c.execute("UPDATE dm_participants SET notifications_disabled=?"
                          " WHERE conv_id=? AND user_id=?",
                          (1 if "disable" in norm else 0, conv_id, me_id))
            rows, _more = self.dm_visible_rows(c, me_id, conv_id=conv_id, p=p)
            return self.send_json(self.dm_payload(
                c, me_id, rows, has_more=_more, envelope="conversation"))
        if norm.startswith("/dm/") or norm.startswith("/direct_messages"):
            if not me:
                return self.error(401, vm("auth"), 89)
            return self.send_json(self.dm_payload(c, me_id, []))
        if norm in ("/media/upload", "/statuses/update_with_media"):
            # this client's protocol is chunked by headers, not by parameters:
            # X-SessionPhase: INIT|APPEND|FINALIZE + X-MediaId +
            # X-SegmentIndex + X-TotalBytes + X-Media-Type (for video).
            # and also supports command=INIT/APPEND/FINALIZE and simple upload.
            if not me:
                # upload was open without login (it fills up hosting space)
                return self.error(401, "Could not authenticate you", 89)
            phase = (self.headers.get("X-SessionPhase")
                     or p.get("command") or "").upper()
            if phase in ("", "INIT"):
                gate = posting_gate(c, p.get("status") or "", media=True, me=me)
                if gate:
                    return self.error(gate[0], gate[1], gate[2])
            def finalize_media(mid):
                seg_dir = os.path.join(DATA_DIR, "media_%d.segs" % mid)
                if os.path.isdir(seg_dir):
                    _names = sorted(os.listdir(seg_dir), key=lambda x: safe_int(x, -1))
                    _idx = [safe_int(x, -1) for x in _names]
                    if _idx and _idx != list(range(len(_idx))):
                        return None
                data = b""
                tail = b""
                assembled = 0
                tmp_path = os.path.join(DATA_DIR, "media_%d.uploading" % mid)
                if os.path.isdir(seg_dir):
                    with open(tmp_path, "wb") as out:
                        for fn in sorted(os.listdir(seg_dir),
                                         key=lambda x: safe_int(x)):
                            with open(os.path.join(seg_dir, fn), "rb") as f:
                                while True:
                                    block = f.read(262144)
                                    if not block:
                                        break
                                    out.write(block); assembled += len(block)
                                    if len(data) < 1048576:
                                        data += block[:1048576-len(data)]
                                    # camera MP4s keep moov/tkhd at the end
                                    tail = (tail + block)[-2097152:]
                if assembled:
                    typ, ctype, ext, w, h, dur = sniff_media(data + tail)
                    _vok, _vwhy = validate_image_bytes(data + tail) \
                        if typ in ("photo", "animated_gif") else (True, "")
                    if ctype == "image/heic" or not _vok:
                        try: os.remove(tmp_path)
                        except OSError: pass
                        return ("HEIC" if ctype == "image/heic" else None)
                    if ctype == "application/octet-stream":
                        try: os.remove(tmp_path)
                        except OSError: pass
                        return None
                    os.replace(tmp_path, media_file_path(mid, ext))
                if assembled:
                    c.execute("INSERT OR REPLACE INTO media(id,owner_id,type,content_type,ext,"
                              "size,w,h,duration_ms,created_at,finalized) VALUES(?,?,?,?,?,?,?,?,?,?,1)",
                              (mid, me_id or 0, typ, ctype, ext, assembled, w, h, dur,
                               int(time.time())))
                row = media_row(c, mid)
                if not row or not row["finalized"] or not row["size"]:
                    return None
                # Segments are temporary once assembled; do not let them
                # double storage or enter every automatic backup.
                shutil.rmtree(os.path.join(DATA_DIR, "media_%d.segs" % mid), ignore_errors=True)
                resp = {"media_id": mid, "media_id_string": str(mid),
                        "size": row["size"] if row else len(data),
                        "expires_after_secs": 86400,
                        "processing_info": {"state": "succeeded", "progress_percent": 100}}
                if row and row["type"] == "video":
                    resp["video"] = {"video_type": row["content_type"]}
                elif row:
                    resp["image"] = {"image_type": row["content_type"],
                                     "w": row["w"] or 600, "h": row["h"] or 400}
                return resp
            if phase == "INIT":
                _total = safe_int(self.headers.get("X-TotalBytes") or p.get("total_bytes"))
                if _total < 0 or _total > int(os.environ.get("TW_MAX_MEDIA_MB", "100")) * 1024 * 1024:
                    return self.error(413, "Media file too large", 32)
                mid = next_id(c, "media", 800000000000000001)
                mtype = (self.headers.get("X-Media-Type") or p.get("media_type")
                         or p.get("media_category") or "")
                typ = "video" if "video" in mtype else \
                      "animated_gif" if "gif" in mtype else "photo"
                os.makedirs(os.path.join(DATA_DIR, "media_%d.segs" % mid), exist_ok=True)
                c.execute("INSERT OR REPLACE INTO media(id,owner_id,type,content_type,ext,"
                          "size,created_at,finalized) VALUES(?,?,?,?,?,?,?,0)",
                          (mid, me_id or 0, typ,
                           "video/mp4" if typ == "video" else "image/jpeg",
                           "mp4" if typ == "video" else "jpg",
                           safe_int(self.headers.get("X-TotalBytes")
                                    or p.get("total_bytes")), int(time.time())))
                # v20: the real upload API answers INIT with 202 Accepted;
                # this client treats anything else as a failed upload.
                return self.send_json({"media_id": mid, "media_id_string": str(mid),
                                       "expires_after_secs": 86400}, 202)
            if phase == "APPEND":
                mid = safe_int(self.headers.get("X-MediaId") or p.get("media_id"))
                _own = c.execute("SELECT owner_id FROM media WHERE id=?",
                                 (mid,)).fetchone()
                if _own is not None and (_own[0] or 0) not in (0, me_id):
                    return self.error(403, "Media belongs to another account", 32)
                seg = safe_int(self.headers.get("X-SegmentIndex")
                               or p.get("segment_index"), -1)
                data = self._multipart_file("media") or self._multipart_file()
                if not mid or seg < 0 or seg > 10000 or not data:
                    return self.error(400, "Missing media segment data", 32)
                if _own is None:
                    return self.error(404, "Media upload not found", 34)
                _fin = c.execute("SELECT finalized FROM media WHERE id=?", (mid,)).fetchone()
                if _fin and _fin[0]:
                    return self.error(403, "Media already finalized", 32)
                seg_dir = os.path.join(DATA_DIR, "media_%d.segs" % mid)
                _existing = 0
                if os.path.isdir(seg_dir):
                    _existing = sum(os.path.getsize(os.path.join(seg_dir, _f))
                                    for _f in os.listdir(seg_dir)
                                    if _f != "%06d" % seg)
                if _existing + len(data) > int(os.environ.get("TW_MAX_MEDIA_MB", "100")) * 1024 * 1024:
                    return self.error(413, "Media file too large", 32)
                os.makedirs(seg_dir, exist_ok=True)
                with open(os.path.join(seg_dir, "%06d" % seg), "wb") as f:
                    f.write(data)
                # APPEND answers 204 No Content in the real upload API.
                self._status = 204
                self.send_response(204)
                self.send_header("Content-Length", "0")
                self.end_headers()
                return
            if phase == "STATUS":
                mid = safe_int(self.headers.get("X-MediaId") or p.get("media_id"))
                _row = media_row(c, mid) if mid else None
                if _row is None:
                    return self.error(404, "Media not found", 34)
                if _row is not None and _row["finalized"]:
                    return self.send_json({"media_id": mid, "media_id_string": str(mid),
                                           "processing_info": {"state": "succeeded",
                                                               "progress_percent": 100}})
                return self.send_json({"media_id": mid, "media_id_string": str(mid),
                                       "processing_info": {"state": "pending",
                                                           "progress_percent": 50,
                                                           "check_after_secs": 1}})
            if phase == "FINALIZE":
                mid = safe_int(self.headers.get("X-MediaId") or p.get("media_id"))
                _own = c.execute("SELECT owner_id FROM media WHERE id=?",
                                 (mid,)).fetchone()
                if _own is not None and (_own[0] or 0) not in (0, me_id):
                    return self.error(403, "Media belongs to another account", 32)
                _existing = media_row(c, mid) if mid else None
                if _existing is not None and _existing["finalized"] and _existing["size"]:
                    return self.send_json(
                        {"media_id": mid, "media_id_string": str(mid),
                         "size": _existing["size"], "expires_after_secs": 86400,
                         "processing_info": {"state": "succeeded",
                                             "progress_percent": 100}}, 201)
                _resp = finalize_media(mid)
                if _resp == "HEIC":
                    return self.error(400, vm("heic"), 32)
                if _resp is None:
                    return self.error(400, "Incomplete or unsupported media upload", 32)
                # FINALIZE answers 201 Created in the real upload API.
                return self.send_json(_resp, 201)
            # simple upload: a file part media or media_data base64
            mid = next_id(c, "media", 800000000000000001)
            data = self._multipart_file("media") or self._multipart_file()
            if not data and p.get("media_data"):
                try:
                    import base64 as _b64
                    data = _b64.b64decode(p["media_data"])
                except Exception:
                    data = b""
            if data:
                seg_dir = os.path.join(DATA_DIR, "media_%d.segs" % mid)
                os.makedirs(seg_dir, exist_ok=True)
                with open(os.path.join(seg_dir, "000000"), "wb") as f:
                    f.write(data)
            resp = finalize_media(mid)
            if resp == "HEIC":
                return self.error(400, vm("heic"), 32)
            if resp is None:
                return self.error(400, "Incomplete or unsupported media upload", 32)
            if norm == "/statuses/update_with_media" and me and data:
                text = (p.get("status") or "").strip()
                _gate = posting_gate(c, text, media=True, me=me)
                if _gate:
                    return self.error(_gate[0], _gate[1], _gate[2])
                tid = next_id(c, "tweet", 700000000000000001)
                c.execute("INSERT INTO tweets(id,user_id,text,created_at,media_ids)"
                          " VALUES(?,?,?,?,?)", (tid, me_id, clean_media_text(text, [str(mid)])[:1000],
                                                 int(time.time()), str(mid)))
                t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                return self.send_json(tweet_obj(c, t, me_id))
            # Non-segmented upload uses the same client parser as INIT:
            # 200 makes it parse guest_token and lose the media id;
            # 202 Accepted is the only status that yields media_id_string.
            return self.send_json(resp, 202)
        if norm in ("/users/report_spam", "/statuses/report_spam"):
            if not me:
                return self.error(401, vm("auth"), 89)
            target = self.find_user(c, p)
            if norm == "/statuses/report_spam" and not target:
                _t = c.execute("SELECT user_id FROM tweets WHERE id=?",
                               (safe_int(p.get("id")),)).fetchone()
                if _t:
                    target = c.execute("SELECT * FROM users WHERE id=?",
                                       (_t[0],)).fetchone()
            if target and target["id"] != me_id and str(
                    p.get("perform_block") or "").lower() in ("true", "1"):
                self.do_block(c, me_id, target["id"])
            return self.send_json(user_obj(c, target, me_id) if target else {})
        if norm in ("/blocks/create", "/blocks/destroy", "/mutes/users/create",
                    "/mutes/users/destroy"):
            target = self.find_user(c, p)
            if not me:
                return self.error(401, vm("auth"), 89)
            if not target:
                return self.error(404, vm("not_found_user"), 50)
            if target["id"] == me_id:
                return self.error(403, vm("self"), 195)
            table = "blocks" if norm.startswith("/blocks") else "mutes"
            if norm.endswith("/create"):
                if table == "blocks":
                    self.do_block(c, me_id, target["id"])
                else:
                    c.execute("INSERT OR IGNORE INTO mutes(user_id,target_id)"
                              " VALUES(?,?)", (me_id, target["id"]))
            else:
                c.execute("DELETE FROM %s WHERE user_id=? AND target_id=?" % table,
                          (me_id, target["id"]))
            target = c.execute("SELECT * FROM users WHERE id=?",
                               (target["id"],)).fetchone()
            return self.send_json(user_obj(c, target, me_id))
        if norm in ("/blocks/list", "/mutes/users/list", "/blocks/ids", "/mutes/users/ids"):
            table = "blocks" if norm.startswith("/blocks") else "mutes"
            rows = c.execute("SELECT u.* FROM users u JOIN %s b ON b.target_id=u.id"
                             " WHERE b.user_id=? ORDER BY u.id" % table,
                             (me_id,)).fetchall() if me else []
            page, nxt = paginate_users(c, rows, p, me_id)
            if norm.endswith("/ids"):
                return self.send_json({"ids": [u["id"] for u in page],
                                       "next_cursor": nxt,
                                       "next_cursor_str": str(nxt),
                                       "previous_cursor": 0,
                                       "previous_cursor_str": "0"})
            return self.send_json(cursor_obj(
                [user_obj(c, u, me_id) for u in page], nxt))
            return self.send_json({"users": [user_obj(c, u, me_id) for u in rows],
                                   "next_cursor": 0, "next_cursor_str": "0",
                                   "previous_cursor": 0, "previous_cursor_str": "0"})
        if norm in ("/friendships/incoming", "/friendships/outgoing",
                    "/friendships/no_retweets/ids"):
            if not me:
                return self.error(401, vm("auth"), 89)
            if norm.endswith("incoming"):
                _ids = [r[0] for r in c.execute(
                    "SELECT requester_id FROM follow_requests WHERE target_id=?"
                    " ORDER BY created_at, requester_id", (me_id,))]
            elif norm.endswith("outgoing"):
                _ids = [r[0] for r in c.execute(
                    "SELECT target_id FROM follow_requests WHERE requester_id=?"
                    " ORDER BY created_at, target_id", (me_id,))]
            else:
                _ids = [r[0] for r in c.execute(
                    "SELECT followee_id FROM follows WHERE follower_id=?"
                    " AND COALESCE(want_retweets,1)=0 ORDER BY followee_id",
                    (me_id,))]
            _count = max(1, min(safe_int(p.get("count"), 100) or 100, 200))
            _cursor = safe_int(p.get("cursor"))
            _start = _cursor if _cursor > 0 else 0
            _page = _ids[_start:_start + _count]
            _nxt = _start + _count if _start + _count < len(_ids) else 0
            return self.send_json({"ids": _page, "next_cursor": _nxt,
                                   "next_cursor_str": str(_nxt),
                                   "previous_cursor": 0,
                                   "previous_cursor_str": "0"})
        if norm in ("/friendships/update", "/friendships/accept",
                    "/friendships/deny", "/friendships/cancel"):
            target = self.find_user(c, p)
            if not me:
                return self.error(401, vm("auth"), 89)
            if not target:
                return self.error(404, vm("not_found_user"), 50)
            if norm.endswith("/accept"):
                if follow_requested(c, target["id"], me_id):
                    c.execute("DELETE FROM follow_requests WHERE requester_id=?"
                              " AND target_id=?", (target["id"], me_id))
                    c.execute("INSERT OR IGNORE INTO follows(follower_id,followee_id)"
                              " VALUES(?,?)", (target["id"], me_id))
            elif norm.endswith("/deny"):
                c.execute("DELETE FROM follow_requests WHERE requester_id=?"
                          " AND target_id=?", (target["id"], me_id))
            elif norm.endswith("/cancel"):
                c.execute("DELETE FROM follow_requests WHERE requester_id=?"
                          " AND target_id=?", (me_id, target["id"]))
            elif norm.endswith("/update"):
                if "retweets" in p:
                    c.execute("UPDATE follows SET want_retweets=? WHERE follower_id=?"
                              " AND followee_id=?",
                              (1 if str(p["retweets"]).lower() in ("true", "1") else 0,
                               me_id, target["id"]))
                if "device" in p:
                    c.execute("UPDATE follows SET notifications=? WHERE follower_id=?"
                              " AND followee_id=?",
                              (1 if str(p["device"]).lower() in ("true", "1") else 0,
                               me_id, target["id"]))
            return self.send_json(user_obj(c, target, me_id))
        if norm in ("/friendships/create_all", "/friendships/destroy_all"):
            out = []
            for uid in re.findall(r"\d+", p.get("user_id") or ""):
                t = c.execute("SELECT * FROM users WHERE id=?", (safe_int(uid),)).fetchone()
                if me and t and t["id"] != me_id:
                    if norm.endswith("create_all"):
                        _ab, _ba = blocked_pair(c, me_id, t["id"])
                        if is_banned(t) or _ab or _ba:
                            continue
                        if _col(t, "protected", 0) and not follows(c, me_id, t["id"]):
                            c.execute("INSERT OR IGNORE INTO follow_requests"
                                      "(requester_id,target_id,created_at) VALUES(?,?,?)",
                                      (me_id, t["id"], int(time.time())))
                        else:
                            c.execute("INSERT OR IGNORE INTO follows(follower_id,followee_id) VALUES(?,?)", (me_id, t["id"]))
                    else:
                        c.execute("DELETE FROM follows WHERE follower_id=? AND followee_id=?",
                                  (me_id, t["id"]))
                    out.append(user_obj(c, t, me_id))
            return self.send_json(out)
        if norm in ("/users/extended_profile", "/business_profiles/show"):
            if p.get("user_id") or p.get("screen_name") or p.get("id"):
                u = self.find_user(c, p)
                if not u or is_banned(u):
                    return self.error(404, vm("not_found_user"), 50)
            else:
                u = me
            if not u:
                return self.error(404, vm("not_found_user"), 50)
            return self.send_json({"id": u["id"], "id_str": str(u["id"]),
                                   "birthdate": birthdate_obj(u)})
        if norm == "/users/email_phone_info":
            return self.send_json({"email": (me["email"] if me else "") or "",
                                   "phone_number": (me["phone"] if me else "") or ""})
        if norm == "/translations/show":
            t = c.execute("SELECT * FROM tweets WHERE id=?",
                          (safe_int(p.get("id")),)).fetchone()
            return self.send_json({"translation": t["text"] if t else "",
                                   "translated_text": t["text"] if t else ""})
        if norm == "/conversation/show":
            fid = safe_int(p.get("id") or p.get("root_tweet_id"))
            focal = c.execute("SELECT * FROM tweets WHERE id=?", (fid,)).fetchone()
            if not focal:
                return self.send_json([])
            if not can_view_tweet(c, me_id, focal):
                return self.error(403, vm("protected"), 179)
            chain, seen, cur = [], set(), focal
            while cur is not None and cur["in_reply_to_status_id"] \
                    and cur["in_reply_to_status_id"] not in seen:
                seen.add(cur["in_reply_to_status_id"])
                cur = c.execute("SELECT * FROM tweets WHERE id=?",
                                (cur["in_reply_to_status_id"],)).fetchone()
                if cur is not None and can_view_tweet(c, me_id, cur):
                    chain.append(cur)
            chain.reverse()
            # all descendants recursively, chronological, newest kept
            descendants, frontier, dseen = [], [fid], {fid}
            while frontier:
                _ph = ",".join("?" * len(frontier))
                _kids = c.execute(
                    "SELECT t.* FROM tweets t JOIN users u ON u.id=t.user_id"
                    " WHERE t.in_reply_to_status_id IN (%s)"
                    " AND COALESCE(u.banned,0)=0 ORDER BY t.id ASC" % _ph,
                    frontier).fetchall()
                frontier = []
                for _k in _kids:
                    if _k["id"] in dseen:
                        continue
                    dseen.add(_k["id"])
                    frontier.append(_k["id"])
                    if can_view_tweet(c, me_id, _k):
                        descendants.append(_k)
            descendants.sort(key=lambda t: t["id"])
            _count = max(1, min(safe_int(p.get("count"), 100) or 100, 500))
            rows = chain + descendants
            if len(rows) > _count:
                # keep ancestors + the newest replies
                rows = chain + descendants[-max(0, _count - len(chain)):]
            return self.send_json([tweet_obj(c, r, me_id) for r in rows])
        if norm == "/conversation/suggestions/show":
            aid = safe_int(p.get("author_id"))
            rows = c.execute(
                "SELECT t.* FROM tweets t JOIN users u ON u.id=t.user_id"
                " WHERE COALESCE(u.banned,0)=0 AND t.retweet_of=0"
                + (" AND t.user_id=?" if aid else "")
                + " ORDER BY t.id DESC LIMIT 20",
                (aid,) if aid else ()).fetchall()
            return self.send_json(rich_timeline(c, rows, me_id))
        if norm.startswith("/statuses/related_results/") or norm == "/statuses/related_results/show":
            _tid = safe_int(p.get("id") or norm.rsplit("/", 1)[-1])
            _t = c.execute("SELECT * FROM tweets WHERE id=?", (_tid,)).fetchone()
            if not _t or not can_view_tweet(c, me_id, _t):
                return self.send_json([])
            _rows = [t for t in c.execute(
                "SELECT * FROM tweets WHERE id<>? AND retweet_of=0"
                " AND (user_id=? OR in_reply_to_status_id=?"
                " OR in_reply_to_user_id=?) ORDER BY id DESC LIMIT 50",
                (_tid, _t["user_id"], _tid, _t["user_id"])).fetchall()
                if can_view_tweet(c, me_id, t)]
            return self.send_json([tweet_obj(c, t, me_id) for t in _rows[:20]])
        if norm.startswith("/statuses/retweets/") or norm == "/statuses/retweets":
            _tid = safe_int(p.get("id") or norm.rsplit("/", 1)[-1])
            _count = max(1, min(safe_int(p.get("count"), 100) or 100, 200))
            rows = [t for t in c.execute(
                "SELECT * FROM tweets WHERE retweet_of=? ORDER BY id DESC LIMIT 400",
                (_tid,)).fetchall() if can_view_tweet(c, me_id, t)][: _count]
            return self.send_json([tweet_obj(c, r, me_id) for r in rows])
        if norm == "/statuses/retweeters/ids":
            _tid = safe_int(p.get("id"))
            ids = [r[0] for r in c.execute(
                "SELECT user_id FROM tweets WHERE retweet_of=? ORDER BY id DESC LIMIT 100",
                (_tid,)).fetchall()]
            return self.send_json({"ids": ids, "next_cursor": 0, "next_cursor_str": "0",
                                   "previous_cursor": 0, "previous_cursor_str": "0"})
        if norm.startswith("/moments/") or norm.startswith("/news/") \
                or norm in ("/interests", "/suggestions",
                            "/storystream/stories", "/stations/tweets"):
            return self.send_json(rich_timeline(c, self.tweets_query(c, p), me_id))
        if norm in ("/beta/timelines/list", "/timelines/custom/list"):
            return self.send_json({"timelines": []})
        if norm.startswith("/beta/timelines/") or norm.startswith("/timelines/"):
            return self.send_json(rich_timeline(c, self.tweets_query(c, p), me_id))
        if norm == "/saved_searches/create":
            if not me:
                return self.error(401, vm("auth"), 89)
            q = (p.get("query") or "").strip()
            if not q:
                return self.error(403, vm("saved_empty"), 195)
            _existing = c.execute(
                "SELECT * FROM saved_searches WHERE user_id=? AND query=? COLLATE NOCASE",
                (me_id, q)).fetchone()
            if _existing:
                return self.send_json({"id": _existing["id"],
                                       "id_str": str(_existing["id"]),
                                       "name": _existing["query"],
                                       "query": _existing["query"],
                                       "position": _col(_existing, "position", 0) or 0,
                                       "created_at": tw_date(_existing["created_at"])})
            _pos = c.execute("SELECT COALESCE(MAX(position),-1)+1 FROM saved_searches"
                             " WHERE user_id=?", (me_id,)).fetchone()[0]
            sid = next_id(c, "saved_search", 3001)
            c.execute("INSERT INTO saved_searches(id,user_id,query,created_at,position)"
                      " VALUES(?,?,?,?,?)", (sid, me_id, q, int(time.time()), _pos))
            return self.send_json({"id": sid, "id_str": str(sid), "name": q,
                                   "query": q, "position": _pos,
                                   "created_at": tw_date(int(time.time()))})
        if norm.startswith("/saved_searches/destroy"):
            if not me:
                return self.error(401, vm("auth"), 89)
            sid = safe_int(p.get("id")) or safe_int(norm.rsplit("/", 1)[-1])
            row = c.execute("SELECT * FROM saved_searches WHERE id=? AND user_id=?",
                            (sid, me_id)).fetchone()
            if not row:
                return self.error(404, "Saved search not found", 34)
            c.execute("DELETE FROM saved_searches WHERE id=? AND user_id=?",
                      (sid, me_id))
            return self.send_json({"id": sid, "id_str": str(sid),
                                   "name": row["query"], "query": row["query"],
                                   "position": _col(row, "position", 0) or 0,
                                   "created_at": tw_date(row["created_at"])})
        if norm in ("/saved_searches/list",):
            rows = c.execute("SELECT * FROM saved_searches WHERE user_id=?"
                             " ORDER BY position, id", (me_id,)).fetchall() if me else []
            return self.send_json([{"id": r["id"], "id_str": str(r["id"]),
                                    "name": r["query"], "query": r["query"],
                                    "position": _col(r, "position", 0) or 0,
                                    "created_at": tw_date(r["created_at"])}
                                   for r in rows])
        if norm == "/help/languages":
            return self.send_json([{"code": "ar", "name": "Arabic", "status": "production"},
                                   {"code": "en", "name": "English", "status": "production"}])
        if norm in ("/help/privacy", "/help/tos"):
            return self.send_json({"privacy": "Local server: your data stays on this device.",
                                   "tos": "Local server: your data stays on this device."})
        if norm in ("/geo/places", "/geo/reverse_geocode", "/geo/search", "/geo/place_page"):
            return self.send_json({"result": {"places": []}, "query": {"type": "search"}})
        if norm == "/contacts/uploaded_by":
            return self.send_json({"users": [], "matches": [], "num_users": 0, "count": 0})
        if norm in ("/graph/app/optout/status", "/graph/app/optout/update"):
            if norm.endswith("/update"):
                _val = str(p.get("status") or "opted_out")
                if me:
                    c.execute("UPDATE users SET graph_optout=? WHERE id=?",
                              (_val, me_id))
                else:
                    c.execute("INSERT OR REPLACE INTO settings(k,v)"
                              " VALUES('graph_optout',?)", (_val,))
            if me:
                _me2 = c.execute("SELECT graph_optout FROM users WHERE id=?",
                                 (me_id,)).fetchone()
                val = (_me2[0] if _me2 else "") or "opted_out"
            else:
                val = get_setting(c, "graph_optout") or "opted_out"
            return self.send_json({"status": val,
                                   "opted_out": val != "opted_in"})
        if "/push_destinations" in norm or norm.startswith("/device/"):
            if not me and "/push_destinations" in norm:
                return self.error(401, vm("auth"), 89)
            _stored = {}
            if me:
                _row = c.execute("SELECT notif_settings FROM users WHERE id=?",
                                 (me_id,)).fetchone()
                try:
                    _stored = json.loads(_row[0] or "{}") if _row else {}
                except Exception:
                    _stored = {}
            if self.command == "POST" and me:
                for _k, _v in p.items():
                    if _k.startswith("notif_") or _k in (
                            "push_enabled", "mentions", "follows", "retweets",
                            "favorites", "dms"):
                        _stored[_k] = _v
                c.execute("UPDATE users SET notif_settings=? WHERE id=?",
                          (json.dumps(_stored), me_id))
            _out = {"success": True, "status": "success",
                    "push_destinations": [_stored] if _stored else []}
            _out.update(_stored)
            return self.send_json(_out)
        if "login_challenge" in norm or norm.endswith("/login_verification/challenge"):
            return self.send_bytes(
                ("<html dir=ltr lang=en><meta charset=utf-8><title>Local login</title>"
                 "<h2>there is no identity verification locally</h2><p>Go back to the login screen and sign in "
                 "with your username or email and local password. If you forgot it, set "
                 "a new one from <a href=/admin>Admin panel</a>.</p></html>").encode("utf-8"),
                "text/html; charset=utf-8")
        if norm.startswith("/account/login_verification"):
            # two-step verification is disabled locally (password recovery is through admin)
            return self.send_json({"enrolled": False, "enabled": False,
                                   "login_verification_enabled": False})
        if norm == "/users/lookup/map":
            out = {}
            for key in ("user_id", "email", "phone"):
                for val in (p.get(key) or "").split(","):
                    val = val.strip()
                    if not val:
                        continue
                    if key == "user_id":
                        u = c.execute("SELECT * FROM users WHERE id=?", (safe_int(val),)).fetchone()
                    elif key == "email":
                        u = c.execute("SELECT * FROM users WHERE email=? COLLATE NOCASE AND email<>''",
                                      (val,)).fetchone()
                    else:
                        u = c.execute("SELECT * FROM users WHERE phone=? AND phone<>''",
                                      (val,)).fetchone()
                    if u and not is_banned(u):
                        out[val] = user_obj(c, u, me_id)
            return self.send_json(out)
        if norm in ("/interests/suggestions", "/users/suggestions"):
            rows = c.execute(
                "SELECT * FROM users WHERE COALESCE(banned,0)=0 AND id<>? AND id NOT IN"
                " (SELECT followee_id FROM follows WHERE follower_id=?)",
                (me_id or 0, me_id or 0)).fetchall()
            return self.send_json({"users": [user_obj(c, u, me_id) for u in rows],
                                   "name": ""})
        if norm in ("/moments/subscribe", "/moments/unsubscribe"):
            return self.send_json({"success": True})
        if norm == "/statuses/activity/summary":
            tid = safe_int(p.get("id"))
            _t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
            if not _t or not can_view_tweet(c, me_id, _t):
                return self.error(404, "No status found with that ID", 144)
            _fav_users = [c.execute("SELECT * FROM users WHERE id=?", (r[0],)).fetchone()
                          for r in c.execute(
                              "SELECT user_id FROM favorites WHERE tweet_id=?"
                              " ORDER BY COALESCE(created_at,0) DESC LIMIT 20",
                              (tid,))]
            _rt_users = [c.execute("SELECT * FROM users WHERE id=?", (r[0],)).fetchone()
                         for r in c.execute(
                             "SELECT user_id FROM tweets WHERE retweet_of=?"
                             " ORDER BY id DESC LIMIT 20", (tid,))]
            fav = c.execute("SELECT COUNT(*) FROM favorites WHERE tweet_id=?",
                            (tid,)).fetchone()[0] + (_col(_t, "admin_fav_base", 0) or 0)
            rt = c.execute("SELECT COUNT(*) FROM tweets WHERE retweet_of=?",
                           (tid,)).fetchone()[0] + (_col(_t, "admin_rt_base", 0) or 0)
            return self.send_json({
                "favorite_count": fav, "favoriters_count": fav,
                "retweet_count": rt, "retweeters_count": rt,
                "favoriters": [user_obj(c, u, me_id) for u in _fav_users if u],
                "retweeters": [user_obj(c, u, me_id) for u in _rt_users if u],
                "reply_count": c.execute(
                    "SELECT COUNT(*) FROM tweets WHERE in_reply_to_status_id=?",
                    (tid,)).fetchone()[0]})
        if norm in ("/media/tags/delete", "/media/metadata/create"):
            if not me:
                return self.error(401, vm("auth"), 89)
            mid = safe_int(p.get("media_id"))
            _mr = c.execute("SELECT * FROM media WHERE id=?", (mid,)).fetchone() if mid else None
            if norm.endswith("metadata/create"):
                if not _mr:
                    return self.error(404, "Media not found", 34)
                if (_mr["owner_id"] or 0) not in (0, me_id):
                    return self.error(403, vm("media_other"), 195)
                _alt = p.get("alt_text") or ""
                try:
                    _parsed = json.loads(_alt)
                    if isinstance(_parsed, dict):
                        _alt = str(_parsed.get("text") or "")
                except Exception:
                    pass
                c.execute("UPDATE media SET alt_text=? WHERE id=?",
                          (_alt[:420], mid))
            return self.send_json({"success": True, "media_id": mid,
                                   "media_id_string": str(mid)})
        if norm.startswith("/device/") or norm.startswith("/contacts/") \
                or norm.startswith("/blocks/") or norm.startswith("/mutes/") \
                or norm.startswith("/account/") or norm.startswith("/friendships/") \
                or norm.startswith("/lists/"):
            if norm.endswith("/list"):
                return self.send_json({"users": [], "next_cursor": 0, "next_cursor_str": "0",
                                       "previous_cursor": 0, "previous_cursor_str": "0"})
            if norm.startswith("/account/"):
                return self.error(404, "Unknown account endpoint", 34)
            return self.send_json(user_obj(c, me, me_id) if me else {})

        # ---- anything else: log it and respond with empty success ----
        self.log_unknown(self.command, path, p)
        if norm.rsplit("/", 1)[-1] in ("list", "timeline", "ids"):
            return self.send_json([])
        return self.send_json({})


# ---- v16: entry point WSGI for permanent hosting (PythonAnywhere/alwaysdata) ----
_wsgi_ready = [False]
def application(environ, start_response):
    """WSGI: the same Handler and the same data, with no dedicated port.
    Set in the hosting: TW_HOSTED=1 andTW_ADMIN_PASSWORD strong and
    TW_PUBLIC_BASE_URL=https://username.pythonanywhere.com and
    TW_LOCAL_DATA_DIR for a persistent data folder inside your account."""
    global HOSTED
    HOSTED = True
    if not _wsgi_ready[0]:
        init_db()
        _wsgi_ready[0] = True
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    if length < 0 or length > MAX_BODY:
        payload = b'{"errors":[{"message":"Request body too large","code":32}]}'
        start_response("413 Payload Too Large", [("Content-Type", "application/json"), ("Content-Length", str(len(payload)))])
        return [payload]
    body = environ["wsgi.input"].read(length) if length > 0 else b""
    path = environ.get("PATH_INFO") or "/"
    qs = environ.get("QUERY_STRING") or ""
    h = Handler.__new__(Handler)
    h.command = environ.get("REQUEST_METHOD") or "GET"
    h.path = path + ("?" + qs if qs else "")
    h.request_version = "HTTP/1.1"
    h.requestline = "%s %s HTTP/1.1" % (h.command, h.path)
    h.close_connection = True
    h.client_address = (environ.get("REMOTE_ADDR") or "127.0.0.1", 0)
    h.server = None
    h.rfile = io.BytesIO(body)
    h.wfile = io.BytesIO()
    h._headers_buffer = []
    headers = {}
    for k, v in environ.items():
        if k.startswith("HTTP_"):
            headers[k[5:].replace("_", "-").title()] = v
    if environ.get("CONTENT_TYPE"):
        headers["Content-Type"] = environ["CONTENT_TYPE"]
    headers.setdefault("X-Forwarded-Proto", environ.get("wsgi.url_scheme") or "https")
    if environ.get("HTTP_HOST"):
        headers.setdefault("Host", environ["HTTP_HOST"])
    if length:
        headers["Content-Length"] = str(len(body))
    import email.message
    msg = email.message.Message()
    for k, v in headers.items():
        msg[k] = v
    h.headers = msg
    h.handle_req()
    raw = h.wfile.getvalue()
    head, _, payload = raw.partition(b"\r\n\r\n")
    lines = head.decode("iso-8859-1").split("\r\n")
    status = lines[0].split(" ", 1)[1] if " " in lines[0] else "200 OK"
    resp_headers = []
    for line in lines[1:]:
        if ": " in line:
            k, v = line.split(": ", 1)
            if k.lower() != "content-length":
                resp_headers.append((k, v))
    resp_headers.append(("Content-Length", str(len(payload))))
    start_response(status, resp_headers)
    return [payload]

def main():
    global HOST_LABEL
    ap = argparse.ArgumentParser(description="Twitter 5.75 local server (Termux)")
    ap.add_argument("--host", default=os.environ.get("TW_LOCAL_HOST", "127.0.0.1"))
    ap.add_argument("--port", type=int, default=int(os.environ.get("TW_LOCAL_PORT", "8765")))
    ap.add_argument("--reset-admin-password", action="store_true",
                    help="Clear the admin panel password (it is set again at first login /admin)")
    ap.add_argument("--backup-now", action="store_true",
                    help="Create the backup next to the server now, then exit")
    args = ap.parse_args()
    HOST_LABEL = "127.0.0.1:%d" % args.port
    init_db()
    if args.reset_admin_password:
        with LOCK, db() as c:
            c.execute("DELETE FROM settings WHERE k='admin_pw_hash'")
        print("✅ The admin password has been cleared. Start the server and open "
              "http://127.0.0.1:%d/admin to set a new password." % args.port)
        return
    if args.backup_now:
        with LOCK:
            path = write_backup_file()
        print("💾 Backup: %s" % (path or "failed"))
        return
    # an instant copy at startup: migrate the user's current data to a file
    # visible next to the server from the first time it is run v6.
    with LOCK:
        _bp = write_backup_file()
    try:
        srv = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as e:
        # The most common reason the signup error persists after an update: an old server is still
        # running and bound to the port, so the new one fails silently and the app talks to the old one
        # which does not know oauth2/token so it responds {} without a token.
        print("=" * 60)
        print("❌ Could not start the server %s: port %d already in use (%s)." %
              (SERVER_VERSION, args.port, e))
        print("probably an old server is still running in Termux. Stop it first:")
        print("  pkill -f twitter_local_server_en.py")
        print("then run this file again, and make sure the banner says server %s." % SERVER_VERSION)
        print("=" * 60, flush=True)
        sys.exit(1)
    print("=" * 60)
    print("Local Twitter server server %s running on http://%s:%d" %
          (SERVER_VERSION, args.host, args.port))
    print("to check from the browser: http://127.0.0.1:%d/health  (it should say %s)" %
          (args.port, SERVER_VERSION))
    print("Data is stored in: %s" % DATA_DIR)
    print("💾 automatic backup (everything) next to the server: %s" % (_bp or BACKUP_PATH))
    print("🛠 Admin panel in the browser: http://127.0.0.1:%d/admin" % args.port)
    print("Every request from the app will appear here line by line (without passwords/tokens).")
    print("Open the modified Twitter app: register a new account or sign in directly with any local name/password.")
    print("⚠️ Do not use your real account password. To stop: Ctrl+C")
    print("=" * 60, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nThe local server has stopped.")

if __name__ == "__main__":
    main()
