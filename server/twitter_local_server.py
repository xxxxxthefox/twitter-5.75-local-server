#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
سيرفر تويتر محلي لإحياء تطبيق Twitter 5.75.0 (2015) على نفس الهاتف عبر Termux.
- مكتبة بايثون القياسية فقط (بدون pip).
- يعمل افتراضيًا على 127.0.0.1:8765 ولا يتصل بأي سيرفر خارجي إطلاقًا.
- الحسابات محلية: أول دخول بأي اسم مستخدم/كلمة مرور محلية ينشئ الحساب.
  ⚠️ لا تستخدم كلمة مرور حسابك الحقيقي في أي خدمة.
- التخزين SQLite بجانب هذا الملف، والطلبات المجهولة تُسجَّل في unknown_requests.log
التشغيل:  python twitter_local_server.py [--host 127.0.0.1] [--port 8765]
إصدار السيرفر: v18 (يظهر في بانر التشغيل وصفحة /health؛ إن لم ترَ v18 فأنت
تشغّل ملفًا قديمًا أو سيرفرًا قديمًا ما زال مربوطًا بالمنفذ 8765).
من v5: لا حسابات بذرة/ترحيبية إطلاقًا؛ وعند أول تشغيل على قاعدة قديمة
تُحذف الحسابات البذرة الأربعة وكل آثارها تلقائيًا مع الحفاظ الكامل على
حساب المستخدم ومحتواه.
من v6: نسخة احتياطية تلقائية واحدة (twitter75-backup.zip) بجانب ملف
السيرفر فيها كل شيء (حسابات/تغريدات/وسائط/رسائل/قوائم/إعدادات)،
ولوحة إدارة عربية بالمتصفح على http://127.0.0.1:8765/admin (توثيق،
حظر/فك حظر، تعديل، حذف، نسخ احتياطي/استعادة). إعادة تعيين كلمة
مرور الإدارة: python twitter_local_server.py --reset-admin-password
من v7: تنفيذ تدفق الدخول الفعلي /auth/1/xauth_password.json (كان الرد
العام الفارغ يُفسَّر كطلب «توثيق هويتك» ثم يفشل access_token بـ401)،
وحذف جميع الحسابات من لوحة الإدارة بتأكيد مزدوج.
من v8: مواءمة شاملة مع التطبيق local3 — حفظ إعدادات الحساب وتغيير
اسم المستخدم فعليًا، تثبيت تغريدة، علاقات/قوائم اشتراك/رسائل بوسائط
وحذف محادثات، GIF سليم، وصفحات مساعدة/خصوصية محلية للروابط.
من v9: إغلاق مسار «قم بتوثيق هويتك» نهائيًا مع تطبيق local4 — رد دخول
صريح بلا أي حقول تحدٍّ، وإطفاء مفاتيح login_challenge/two_factor في
help/settings، وصفحة محلية عاملة لأي رابط تحدٍّ قديم بدل صفحة بيضاء.
من v10: إصلاح ظهور التغريدات وتعليق البحث — قراءة مؤشرات الخط الغني
الفعلية up_cursor/down_cursor (NEWER/OLDER/GAP) بدل إعادة أحدث صفحة
دائمًا، وجمع مؤلّفي الريتويت/الاقتباس المتداخل في خريطة users، ورد
trends/plus بصيغة وحدات الترند {modules,metadata} التي ينتظرها محلّل
العميل بدل صيغة الخط الزمني الغني التي كانت تعلّق شاشة البحث.
من v11: entity_id في كل مدخل خط وid=0 للترند مع rank.
من v12: توكن OAuth مجهول/ملغى لا يمرّ صامتًا كضيف في طلبات القراءة؛
يرد 401 بالرمز 89 (الرمز الوحيد الذي يجعل العميل يسجّل الخروج فعليًا
عند verify_credentials)، وسجل Termux يبيّن حالة التوكن وuser_id دون
قيمة التوكن. يقترن بتطبيق local6 الذي ينظّف الجلسة مرة واحدة.
من v13: مميزات أدمن موسّعة — تعيين لايكات/ريتويت منشور وأعداد
متابِعين معروضة (قاعدة أدمن + تفاعل حقيقي)، تعديل/تثبيت/نشر باسم
حساب وجدولة، تغيير يوزر/إيميل من اللوحة، إعدادات نشر عامة (إغلاق
تسجيل/منع نشر أو وسائط/وضع صيانة/حد طول/كلمات محظورة)، بحث تغريدات
وإحصائيات أوسع وسجل إجراءات أدمن.
من v14: «أصلي بالضبط» — أُلغي تفعيل الميزات المخفية الذي أضافه v13
في config رد /help/settings (لا قلوب/لحظات/منتقي أفاتار ولا أي ميزة
مخفية من عندنا؛ النجوم كما في الأصلي)، وبقي فقط إطفاء ما يتصل
خارجيًا أو يكسر العمل محليًا (موثّق عند كل مجموعة مفاتيح أدناه).
كل مميزات أدمن v13 وبيانات المستخدم باقية كما هي دون أي تغيير.
من v15: إكمال إطفاء الميزات المخفية صراحةً في config — كل مفاتيح
تفعيل local8/v13 تُرسل False باسمها الحرفي وقيمتا تجربة اللحظات/
منتقي الأفاتار "unassigned"، لأن جلب config عند العميل مخنوق بساعة
(feature_timestamp_) فبقي كاش v13 ظاهرًا رغم v14. يقترن بتطبيق
4040013 الذي يمسح كاش المفاتيح مرة واحدة ويفرض الأصلي في الكود.
من v16: وضعا تشغيل من نفس الكود — محلي Termux كما هو تمامًا، ووضع
استضافة WSGI دائمة (PythonAnywhere/alwaysdata المجاني) عبر application
في هذا الملف وserver/wsgi.py. في وضع الاستضافة: التسجيل مغلق
افتراضيًا، والأدمن لا يُفتح إلا بكلمة مرور TW_ADMIN_PASSWORD قوية
(12+ حرفًا) أو هاش موجود، وحدود معدل وحجم طلب ومساحة، وكوكي آمن.
من v17: نقطة عامة آمنة GET /server-info لشاشة الخوادم في التطبيق
(الاسم/الوصف/الإصدار/عدد الحسابات والتغريدات/حالة التسجيل والصيانة
فقط، بلا مسارات أو إيميلات أو بيانات أدمن وبلا تتبّع متصلين).
الاسم والوصف من إعدادات الأدمن، ومتغيرا البيئة TW_SERVER_NAME و
TW_SERVER_DESCRIPTION إن ضُبطا يتقدمان على الأدمن. وإصلاحات تدقيق:
خصوصية محادثات الرسائل (المشاركون فقط)، رفع الوسائط وإرفاقها
للمالك المسجّل فقط، بحث حرفي بلا أحرف LIKE البديلة، لا ريتويت
مكرر ولا نجاح وهمي لحذف/ريتويت بلا صلاحية، وحساب بلا كلمة مرور
محفوظة لا يُفتح بأي كلمة مرور (يُعاد تعيينه من الأدمن).
من v18: /server-info يحمل بصمة تطبيق صريحة (app=twitter75-local
وapi=1) حتى تتحقق شاشة الخوادم في التطبيق 4040015 أن الرابط
خادم تويتر محلي فعلًا لا أي موقع يرد 200، وHEAD على /health
و/server-info بلا جسم. بقية السلوك والأمان كما v17 تمامًا.
"""
SERVER_VERSION = "v18"
import argparse, hashlib, hmac, html, io, json, os, re, secrets, shutil
import sqlite3, struct, sys, threading, time, zipfile, zlib
from datetime import datetime, timezone
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from urllib.parse import urlparse, parse_qs, unquote_plus, quote as _urlquote

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
def _data_dir():
    """مكان آمن للبيانات: إن كان السيرفر في التخزين المشترك (Download) فـSQLite
    هناك غير موثوق (FUSE/أقفال)، فنحفظ في مجلد Termux المنزلي تلقائيًا."""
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
# v6: نسخة احتياطية واحدة بجانب ملف السيرفر نفسه (حتى لو كان في
# Download) ليقدر المستخدم ينسخها. كتابة ملف zip واحد متسلسلة وذرّية
# آمنة على التخزين المشترك، بعكس SQLite الحيّ بأقفاله فتبقى قاعدة
# العمل في DATA_DIR الموثوق والنسخة مرآة محدّثة بعد كل تغيير.
BACKUP_PATH = os.path.join(BASE_DIR, "twitter75-backup.zip")
LOCK = threading.RLock()
ADMIN_SESSIONS = {}  # token -> {"exp": ts, "csrf": str} (ذاكرة فقط)
_backup_timer = [None]
HOST_LABEL = "127.0.0.1:8765"  # يُحدَّث عند التشغيل لبناء روابط الصور
# ---- v16: وضع الاستضافة الدائمة (WSGI) ----
HOSTED = os.environ.get("TW_HOSTED", "").strip().lower() in ("1", "true", "yes", "on")
PUBLIC_BASE = os.environ.get("TW_PUBLIC_BASE_URL", "").rstrip("/")
MAX_BODY = int(os.environ.get("TW_MAX_BODY_MB", "15" if HOSTED else "25")) * 1024 * 1024
MAX_STORAGE = int(os.environ.get("TW_MAX_STORAGE_MB", "400")) * 1024 * 1024
_RATE = {}
_RATE_LOCK = threading.Lock()
def public_base():
    return PUBLIC_BASE or ("http://" + HOST_LABEL)
def admin_env_password():
    pw = os.environ.get("TW_ADMIN_PASSWORD", "")
    return pw if len(pw) >= 12 else ""
def registration_open(c):
    v = get_setting(c, "registration_open")
    if v is not None:
        return str(v).strip().lower() in ("1", "true", "yes", "on")
    if os.environ.get("TW_REGISTRATION_OPEN"):
        return os.environ["TW_REGISTRATION_OPEN"].strip().lower() in ("1", "true", "yes", "on")
    return not HOSTED  # على الإنترنت: مغلق حتى يفتحه صاحب السيرفر

DEFAULT_SERVER_NAME = "خادم تويتر المحلي"
DEFAULT_SERVER_DESCRIPTION = ("خادم لتطبيق تويتر 5.75 — الحسابات والتغريدات "
                              "محفوظة على هذا الخادم فقط.")
def clean_server_text(v, limit):
    # سطر واحد نظيف: بلا أحرف تحكم/أسطر جديدة، وبحد طول صريح
    v = re.sub(r"[\x00-\x1f\x7f]+", " ", str(v or ""))
    return re.sub(r"\s+", " ", v).strip()[:limit]
def server_identity(c):
    """(name, description) المعروضان في /server-info.
    الأولوية: متغيرا البيئة TW_SERVER_NAME/TW_SERVER_DESCRIPTION
    (إن كانا غير فارغين) ثم إعدادا الأدمن server_name/server_description
    ثم الافتراضي العربي. كل قيمة تُنظَّف وتُقصّ (80/300 حرفًا)."""
    name = (clean_server_text(os.environ.get("TW_SERVER_NAME"), 80)
            or clean_server_text(get_setting(c, "server_name"), 80)
            or DEFAULT_SERVER_NAME)
    desc = (clean_server_text(os.environ.get("TW_SERVER_DESCRIPTION"), 300)
            or clean_server_text(get_setting(c, "server_description"), 300)
            or DEFAULT_SERVER_DESCRIPTION)
    return name, desc
def server_info_obj(c):
    """رد GET /server-info العام: معلومات عرض فقط لشاشة الخوادم.
    لا مسارات ملفات ولا إيميلات ولا أي بيانات أدمن/جلسات، ولا عدد
    «متصلين الآن» لأن السيرفر لا يتتبّع الحضور أصلًا (الجلسات لا
    تنتهي، فعدّها سيكون رقمًا مضلّلًا). registration_open هي الحالة
    الفعلية: مغلقة أثناء الصيانة ولو كان مفتاح التسجيل مفتوحًا."""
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
    """نمط LIKE حرفي: علامتا % و_ والشرطة المائلة العكسية في نص
    البحث أحرف عادية لا بدائل. يُستخدم مع ESCAPE في الاستعلام. بدونه كان بحث «%» يرجع
    كل التغريدات، وبحث «_» يطابق أي حرف (ويوزرات فيها _ أصلًا)."""
    return "%" + (q or "").replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"
def data_dir_bytes():
    total = 0
    for root, _dirs, files in os.walk(DATA_DIR):
        for fn in files:
            try: total += os.path.getsize(os.path.join(root, fn))
            except OSError: pass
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
        # ترحيل قواعد قديمة: أعمدة الإيميل/الهاتف/الوسائط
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
        # v8: إعدادات حساب حقيقية يرسلها العميل في account/settings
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
        # v13: أعداد معروضة يعيّنها الأدمن (قاعدة تُضاف للتفاعل الحقيقي)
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
        # v5: لا بذرة أبدًا. على قاعدة قديمة تُحذف الحسابات البذرة
        # الأربعة وآثارها مرة واحدة (idempotent) دون لمس حساب المستخدم.
        remove_seed_accounts(c)

# الحسابات البذرة التي كانت تُزرع في v1–v4 فقط، لأغراض الحذف/التنظيف.
# التعريف صارم: نفس الـID ونفس اسم المستخدم وبدون كلمة مرور (pw_hash
# فارغ)، حتى لا يُحذف أي حساب حقيقي أنشأه المستخدم ولو تشابه الاسم
# (حسابات المستخدم تبدأ من ID 2001 ولها كلمة مرور دائمًا).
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
    """حذف الحسابات البذرة الأربعة وكل آثارها من قاعدة موجودة.

    يُحفظ حساب المستخدم ومحتواه كاملًا: تغريداته (حتى ردوده على تغريدة
    بذرة تبقى مع تصفير مرجع الرد)، وسائطه، قوائمه، رسائله لغير البذرة.
    تُحذف فقط: حسابات البذرة، تغريداتها، ريتويت المستخدم لها، مفضلاته
    لها، متابَعات من/إليها، رسائل من/إليها، عضويتها في القوائم وقوائمها،
    حظر/كتم من/إليها، جلساتها، بحوثها المحفوظة ووسائطها وملفات صورها.
    العدّادات تُحسب حيًا من البيانات في user_obj فتصح تلقائيًا بعد الحذف.
    آمن للتكرار: إن لم توجد بذرة لا يفعل شيئًا."""
    seed_ids = [uid for uid, sn in SEED_ACCOUNTS
                if c.execute("SELECT 1 FROM users WHERE id=? AND screen_name=?"
                             " COLLATE NOCASE AND COALESCE(pw_hash,'')=''",
                             (uid, sn)).fetchone()]
    if not seed_ids:
        return []
    ph = ",".join("?" * len(seed_ids))
    seed_tweets = [r[0] for r in c.execute(
        "SELECT id FROM tweets WHERE user_id IN (%s)" % ph, seed_ids)]
    # ريتويت (من أي حساب) لتغريدة بذرة يختفي مع أصله
    rt_tweets = []
    if seed_tweets:
        tph = ",".join("?" * len(seed_tweets))
        rt_tweets = [r[0] for r in c.execute(
            "SELECT id FROM tweets WHERE retweet_of IN (%s)" % tph, seed_tweets)]
    gone_tweets = seed_tweets + rt_tweets
    if gone_tweets:
        gph = ",".join("?" * len(gone_tweets))
        c.execute("DELETE FROM favorites WHERE tweet_id IN (%s)" % gph, gone_tweets)
        # ردود المستخدم على تغريدة محذوفة تبقى؛ يُصفَّر المرجع فقط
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
    # وسائط البذرة (لم تكن ترفع شيئًا عمليًا) وملفات صورها إن وجدت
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
    print("🧹 v5: حُذفت الحسابات البذرة الأربعة وآثارها (%s)؛"
          " حسابك ومحتواك كما هما." %
          ", ".join("@" + sn for uid, sn in SEED_ACCOUNTS if uid in seed_ids),
          flush=True)
    return seed_ids

# ---------- v6: نسخة احتياطية + إدارة ----------
def _data_files():
    out = []
    try:
        for fn in sorted(os.listdir(DATA_DIR)):
            if re.match(r"^(media_\d+\.\w+|avatar_\d+\.img|banner_\d+\.img)$", fn):
                out.append(fn)
    except Exception:
        pass
    return out

def make_backup_bytes():
    """zip فيه قاعدة البيانات (لقطة متسقة عبر sqlite backup API) وكل
    ملفات الوسائط/الأفاتار/الغلاف + manifest. يُستدعى تحت LOCK."""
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
    """كتابة ذرّية للنسخة بجانب ملف السيرفر. يرجع المسار أو None."""
    try:
        data = make_backup_bytes()
    except Exception as e:
        print("⚠️ تعذّرت النسخة الاحتياطية: %r" % e, flush=True)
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
    print("⚠️ تعذّرت كتابة النسخة الاحتياطية بجانب السيرفر وفي مجلد البيانات.",
          flush=True)
    return None

def schedule_backup():
    """بعد أي تغيير: نسخة احتياطية بعد ثانيتين، مدمجة إن تكررت التغييرات."""
    def run():
        with LOCK:
            write_backup_file()
    old = _backup_timer[0]
    if old:
        old.cancel()
    t = threading.Timer(2.0, run)
    t.daemon = True
    _backup_timer[0] = t
    t.start()

def restore_backup_bytes(data):
    """استعادة نسخة احتياطية. تُستدعى تحت LOCK وخارج أي اتصال مفتوح
    بالقاعدة الحالية. يرجع (ok, رسالة). كلمة مرور الإدارة الحالية تبقى
    كما هي حتى لا يُقفل المستخدم خارج لوحته بعد الاستعادة."""
    try:
        z = zipfile.ZipFile(io.BytesIO(data))
    except Exception:
        return False, "الملف ليس نسخة احتياطية صالحة (zip)."
    names = z.namelist()
    if "twitter_local.db" not in names:
        return False, "النسخة لا تحتوي قاعدة البيانات."
    for n in names:
        if n.startswith("/") or ".." in n.split("/"):
            return False, "النسخة تحتوي مسارات غير آمنة."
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
            return False, "قاعدة البيانات في النسخة تالفة أو ليست لهذا السيرفر."
    except Exception as e:
        return False, "تعذّر فحص النسخة: %s" % e
    # احفظ كلمة مرور الإدارة الحالية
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
    # استبدل ملفات الوسائط ثم القاعدة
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
    init_db()  # ترحيل/تنظيف بذرة إن كانت النسخة قديمة
    if admin_hash:
        with LOCK, db() as c:
            c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('admin_pw_hash',?)",
                      (admin_hash,))
    return True, "تمت الاستعادة بنجاح."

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
    """نشر المجدولة المستحقة (كسول: عند أي طلب). يرجع عدد المنشورة."""
    now = int(time.time())
    rows = c.execute("SELECT * FROM scheduled_tweets WHERE publish_at<=?"
                     " ORDER BY publish_at", (now,)).fetchall()
    n = 0
    for r in rows:
        u = c.execute("SELECT id FROM users WHERE id=? AND COALESCE(banned,0)=0",
                      (r["user_id"],)).fetchone()
        if u:
            tid = next_id(c, "tweet", 700000000000000001)
            c.execute("INSERT INTO tweets(id,user_id,text,created_at,media_ids)"
                      " VALUES(?,?,?,?,?)",
                      (tid, r["user_id"], r["text"], now, r["media_ids"] or ""))
            n += 1
        c.execute("DELETE FROM scheduled_tweets WHERE id=?", (r["id"],))
    return n

def posting_gate(c, text="", media=False, me=None):
    """إعدادات النشر العامة + تقييد حساب مؤقت (أدمن v13).
    يرجع (code,msg,err) أو None."""
    now = int(time.time())
    if me is not None:
        ru = me["restrict_until"] if "restrict_until" in me.keys() else 0
        if ru and ru > now:
            return (403, "النشر مقيّد على حسابك مؤقتًا حتى %s.%s" % (
                time.strftime("%Y-%m-%d %H:%M", time.localtime(ru)),
                (" السبب: " + me["restrict_reason"]) if me["restrict_reason"] else ""), 261)
        mu = me["media_restrict_until"] if "media_restrict_until" in me.keys() else 0
        if media and mu and mu > now:
            return (403, "رفع الوسائط مقيّد على حسابك مؤقتًا حتى %s.%s" % (
                time.strftime("%Y-%m-%d %H:%M", time.localtime(mu)),
                (" السبب: " + me["restrict_reason"]) if me["restrict_reason"] else ""), 261)
    if cfg_bool(c, "maintenance_mode", False):
        msg = (get_setting(c, "maintenance_msg") or "").strip() or \
            "الخادم المحلي في وضع الصيانة مؤقتًا. حاول لاحقًا."
        return (403, msg, 261)
    if not cfg_bool(c, "posting_open", True):
        return (403, "النشر متوقف مؤقتًا من إدارة السيرفر المحلي.", 261)
    if media and HOSTED and data_dir_bytes() > MAX_STORAGE:
        return (507, "امتلأت مساحة الاستضافة المجانية تقريبًا؛ احذف وسائط قديمة أو نزّل النسخة الاحتياطية وخفّف البيانات.", 261)
    if media and not cfg_bool(c, "media_open", True):
        return (403, "رفع الوسائط متوقف مؤقتًا من إدارة السيرفر المحلي.", 261)
    maxlen = cfg_int(c, "max_tweet_len", 0)
    if maxlen > 0 and len(text or "") > maxlen:
        return (403, "تجاوزت حد طول التغريدة المسموح (%d حرفًا)." % maxlen, 186)
    words = [w.strip().lower() for w in re.split(
        r"[,\n]", get_setting(c, "banned_words") or "") if w.strip()]
    low = (text or "").lower()
    for w in words:
        if w in low:
            return (403, "تحتوي التغريدة كلمة محظورة في هذا السيرفر المحلي.", 261)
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
    when = ("حتى %s" % time.strftime("%Y-%m-%d %H:%M", time.localtime(until))) \
        if until else "دائمًا"
    return ("حسابك المحلي محظور %s من إدارة السيرفر.%s فك الحظر من لوحة "
            "الإدارة: http://127.0.0.1:8765/admin"
            % (when, (" السبب: " + reason + ".") if reason else ""))

def expire_bans(c):
    """فك تلقائي للحظر المؤقت المنتهي (يُستدعى عند أي طلب)."""
    now = int(time.time())
    rows = c.execute("SELECT id,screen_name FROM users WHERE COALESCE(banned,0)=1"
                     " AND COALESCE(ban_until,0)>0 AND ban_until<=?",
                     (now,)).fetchall()
    for r in rows:
        c.execute("UPDATE users SET banned=0, ban_until=0, ban_reason=''"
                  " WHERE id=?", (r["id"],))
        admin_log_add(c, "ban_expired",
                      "انتهت مدة حظر @%s وفُك تلقائيًا." % r["screen_name"])
    return len(rows)

def delete_user_cascade(c, uid):
    """حذف حساب وكل آثاره (إدارة). ردود الآخرين عليه تبقى بلا مرجع."""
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
        for e in ("jpg", "png", "gif", "mp4", "webp", "bin", "img"):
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
                "DELETE FROM scheduled_tweets WHERE user_id=?"):
        c.execute(sql, (uid, uid) if sql.count("?") == 2 else (uid,))
    c.execute("DELETE FROM users WHERE id=?", (uid,))
    for kind in ("avatar", "banner"):
        try:
            os.remove(os.path.join(DATA_DIR, "%s_%d.img" % (kind, uid)))
        except Exception:
            pass

def delete_all_accounts(c):
    """حذف جميع الحسابات وكل محتواها (إدارة v7).

    يبقى: كلمة مرور الإدارة وبقية settings، وعدّادات الـIDs (counters)
    حتى لا يُعاد استخدام ID محذوف فتلتبس جلسة/توكن قديم بحساب جديد.
    يُستدعى داخل معاملة؛ النسخة الاحتياطية تُكتب فورًا بعد الالتزام
    من المستدعي حتى لا ترجع الحسابات من نسخة قديمة دون قصد."""
    n = c.execute("SELECT COUNT(*) FROM users").fetchone()[0]
    for table in ("favorites", "follows", "sessions", "dms", "list_members",
                  "list_subscribers", "scheduled_tweets",
                  "lists", "blocks", "mutes", "saved_searches", "tweets",
                  "media", "users"):
        c.execute("DELETE FROM %s" % table)
    # ملفات الوسائط والأفاتار والغلاف ومقاطع الرفع غير المكتمل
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

# ---------- كائنات JSON بصيغة API 1.1 ----------
def user_obj(c, u, me_id=None):
    uid = u["id"]
    # v13: العدد المعروض = قاعدة يعيّنها الأدمن + العلاقات الحقيقية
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
    img = "%s/img/avatar/%d%s.png" % (public_base(), uid, "_v%d" % aver if aver else "")
    banner = "%s/img/banner/%d%s.png" % (public_base(), uid, "_v%d" % bver if bver else "")
    user_url = (u["url"] if "url" in u.keys() else "") or ""
    media_count = c.execute("SELECT COUNT(*) FROM tweets WHERE user_id=? AND media_ids<>''",
                            (uid,)).fetchone()[0]
    listed = c.execute("SELECT COUNT(*) FROM list_members WHERE user_id=?",
                       (uid,)).fetchone()[0]
    protected = bool(u["protected"]) if "protected" in u.keys() else False
    pinned = u["pinned_tweet_id"] if "pinned_tweet_id" in u.keys() else 0
    return {
        "id": uid, "id_str": str(uid), "name": u["name"], "screen_name": u["screen_name"],
        "location": u["location"] or "", "description": u["description"] or "",
        "url": user_url or None, "url_https": user_url or None,
        "entities": {"description": {"urls": []},
                     "url": {"urls": ([{"url": user_url, "expanded_url": user_url,
                                        "display_url": user_url, "indices": [0, len(user_url)]}]
                                      if user_url else [])}},
        "protected": protected, "followers_count": followers, "friends_count": friends,
        "listed_count": listed, "created_at": tw_date(u["created_at"]),
        "favourites_count": favs, "utc_offset": 10800, "time_zone": "Riyadh",
        "geo_enabled": bool(u["geo_enabled"]) if "geo_enabled" in u.keys() else False, "verified": bool(u["verified"]), "statuses_count": statuses,
        "media_count": media_count, "lang": "ar", "contributors_enabled": False,
        "is_translator": False, "is_translation_enabled": False,
        "profile_background_color": "1DA1F2", "profile_background_image_url": None,
        "profile_background_image_url_https": None, "profile_background_tile": False,
        "profile_image_url": img, "profile_image_url_https": img,
        "profile_banner_url": banner,
        "profile_link_color": "1DA1F2", "profile_sidebar_border_color": "C0DEED",
        "profile_sidebar_fill_color": "DDEEF6", "profile_text_color": "333333",
        "profile_use_background_image": True, "has_extended_profile": False,
        "default_profile": False, "default_profile_image": not bool(aver),
        "following": following, "follow_request_sent": False, "notifications": False,
        "followed_by": followed_by, "blocking": blocking, "blocked_by": False,
        "muting": muting, "can_dm": True, "can_media_tag": True,
        "want_retweets": True, "advertiser_account_type": "none",
        "pinned_tweet_ids": [pinned] if pinned else [], "fast_followers_count": 0,
    }

def safe_int(v, default=0):
    # IDs كبيرة (>2^53): لا تمرّرها عبر float أبدًا حتى لا تفقد الدقة
    try:
        return int(str(v).strip())
    except Exception:
        try:
            return int(float(str(v).strip()))
        except Exception:
            return default

def entities_for(text, c=None):
    hashtags, mentions = [], []
    for m in re.finditer(r"#([^\s#]+)", text):
        hashtags.append({"text": m.group(1), "indices": [m.start(), m.end()]})
    for m in re.finditer(r"@([A-Za-z0-9_]{1,30})", text):
        mu = c.execute("SELECT id,name FROM users WHERE screen_name=? COLLATE NOCASE",
                       (m.group(1),)).fetchone() if c else None
        mentions.append({"screen_name": m.group(1),
                         "name": mu["name"] if mu else m.group(1),
                         "id": mu["id"] if mu else 0,
                         "id_str": str(mu["id"]) if mu else "0",
                         "indices": [m.start(), m.end()]})
    return {"hashtags": hashtags, "symbols": [], "user_mentions": mentions, "urls": []}

def tweet_obj(c, t, me_id=None):
    u = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
    # v13: المعروض = قاعدة الأدمن + التفاعل الحقيقي، فاللايك الحقيقي
    # يزيد فوق الرقم المعيّن ولا يُلغيه.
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
    obj = {
        "id": t["id"], "id_str": str(t["id"]), "text": t["text"],
        "created_at": tw_date(t["created_at"]),
        "source": '<a href="http://127.0.0.1" rel="nofollow">Twitter Local</a>',
        "truncated": False,
        "in_reply_to_status_id": t["in_reply_to_status_id"] or None,
        "in_reply_to_status_id_str": str(t["in_reply_to_status_id"]) if t["in_reply_to_status_id"] else None,
        "in_reply_to_user_id": t["in_reply_to_user_id"] or None,
        "in_reply_to_user_id_str": str(t["in_reply_to_user_id"]) if t["in_reply_to_user_id"] else None,
        "in_reply_to_screen_name": reply_user["screen_name"] if reply_user else None,
        "user": user_obj(c, u, me_id) if u else {},
        "geo": None, "coordinates": None, "place": None, "contributors": None,
        "is_quote_status": False, "retweet_count": rt_count, "favorite_count": fav_count,
        "entities": entities_for(t["text"], c), "favorited": favorited,
        "retweeted": retweeted, "possibly_sensitive": False, "lang": "ar",
    }
    if "quoted_status_id" in t.keys() and t["quoted_status_id"]:
        orig = c.execute("SELECT * FROM tweets WHERE id=?",
                         (t["quoted_status_id"],)).fetchone()
        if orig:
            obj["is_quote_status"] = True
            obj["quoted_status_id"] = orig["id"]
            obj["quoted_status_id_str"] = str(orig["id"])
            obj["quoted_status"] = tweet_obj(c, orig, me_id)
    if t["retweet_of"]:
        orig = c.execute("SELECT * FROM tweets WHERE id=?", (t["retweet_of"],)).fetchone()
        if orig:
            obj["retweeted_status"] = tweet_obj(c, orig, me_id)
    media_ids = []
    try:
        media_ids = [x for x in (t["media_ids"] or "").split(",") if x.strip()]
    except Exception:
        pass
    if media_ids:
        media = [media_entity(c, mid) for mid in media_ids[:4]]
        obj["entities"]["media"] = media
        obj["extended_entities"] = {"media": media}
    return obj

def rich_timeline(c, tweets, me_id, up_cursor=0, down_cursor=0):
    """صيغة timeline/home و timeline/user في هذا العميل:
    twitter_objects{tweets,users} + response{timeline:[{tweet:{id,sort_index}}],cursor}
    العميل يُسقط أي مدخل مؤلّفه (أو مؤلّف اقتباسه/ريتويته المتداخل)
    غير موجود في خريطة users، لذا نجمع كل المؤلّفين تكراريًا،
    ونستبعد التغريدة إن غاب مؤلّفها، ونحذف المتداخل إن غاب مؤلّفه."""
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
        # entity_id إلزامي فعليًا عند محلّل العميل (aj.d): بدونه يُسقَط
        # كل مدخل وتبقى القائمة فارغة مهما كان الرد سليمًا.
        entries.append({"tweet": {"id": str(t["id"]), "sort_index": str(t["id"])},
                        "sort_index": str(t["id"]),
                        "entity_id": {"type": "tweet", "ids": [str(t["id"])]}})
    # رد فارغ: أعِد مؤشر الطلب نفسه حتى لا يحفظ العميل "0" ويعيدها
    top = str(kept[0]["id"]) if kept else (str(up_cursor) if up_cursor else "")
    bottom = str(kept[-1]["id"]) if kept else (str(down_cursor) if down_cursor else "")
    return {"twitter_objects": {"tweets": tobj, "users": uobj},
            "response": {"timeline": entries,
                         "cursor": {"top": top, "bottom": bottom}}}

def make_png(seed, w=96, h=96):
    """PNG ملوّن مولّد محليًا (بدون مكتبات صور)."""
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


# ---------- وسائط: تعرّف النوع والأبعاد من البايتات نفسها ----------
def sniff_media(data):
    """يرجع (type, content_type, ext, w, h, duration_ms) من ترويسة الملف."""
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
        return ("photo", "image/jpeg", "jpg", w, h, 0)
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
            # آخر 8 بايتات من صندوق tkhd: العرض/الارتفاع بصيغة 16.16
            size = struct.unpack(">I", data[tk-4:tk])[0] if tk >= 4 else 0
            if 0 < size <= len(data) - (tk-4):
                end = tk - 4 + size
                ww, hh = struct.unpack(">II", data[end-8:end])
                if ww and hh:
                    w, h = ww >> 16, hh >> 16
                    break
            tk = data.find(b"tkhd", tk+4)
        return ("video", "video/mp4", "mp4", w, h, dur)
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return ("photo", "image/webp", "webp", 0, 0, 0)
    return ("photo", "application/octet-stream", "bin", 0, 0, 0)

def media_file_path(mid, ext=None):
    if ext:
        return os.path.join(DATA_DIR, "media_%s.%s" % (mid, ext))
    for e in ("jpg", "png", "gif", "mp4", "webp", "bin", "img"):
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

def media_entity(c, mid):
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
    ent = {"id": safe_int(mid), "id_str": str(mid), "indices": [0, 0],
           "media_url": thumb, "media_url_https": thumb,
           "url": file_url, "url_https": file_url,
           "display_url": "pic.local/%s" % mid, "expanded_url": file_url,
           "type": typ,
           "ext_alt_text": (row["alt_text"] if row and "alt_text" in row.keys() else "") or None,
           "sizes": {"thumb": {"w": 150, "h": max(1, int(150*h/w)) if w else 150, "resize": "crop"},
                     "small": scaled(340), "medium": scaled(600), "large": scaled(1024)}}
    if typ in ("video", "animated_gif"):
        import math as _math
        g = _math.gcd(w, h) or 1
        ent["video_info"] = {
            "aspect_ratio": [w//g, h//g], "duration_millis": dur,
            "variants": [{"bitrate": 832000,
                          "content_type": "video/mp4" if typ == "video" else "image/gif",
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

def local_trends(c, limit=10):
    """ترندات حقيقية من هاشتاغات التغريدات الموجودة فقط (v5: لا قائمة
    وهمية). بلا هاشتاغات = قائمة فارغة بصيغة صحيحة."""
    counts = {}
    for (text,) in c.execute(
            "SELECT t.text FROM tweets t JOIN users u ON u.id=t.user_id"
            " WHERE COALESCE(u.banned,0)=0 ORDER BY t.id DESC LIMIT 500"):
        for tag in re.findall(r"#([^\s#]+)", text or ""):
            name = "#" + tag
            counts[name] = counts.get(name, 0) + 1
    return sorted(counts, key=lambda t: (-counts[t], t))[:limit]

def local_trend_counts(c, limit=10):
    counts = {}
    for (text,) in c.execute(
            "SELECT t.text FROM tweets t JOIN users u ON u.id=t.user_id"
            " WHERE COALESCE(u.banned,0)=0 ORDER BY t.id DESC LIMIT 500"):
        for tag in re.findall(r"#([^\s#]+)", text or ""):
            name = "#" + tag
            counts[name] = counts.get(name, 0) + 1
    return sorted(counts.items(), key=lambda kv: (-kv[1], kv[0]))[:limit]

class Handler(BaseHTTPRequestHandler):
    protocol_version = "HTTP/1.1"
    server_version = "TwitterLocal/" + SERVER_VERSION

    def log_message(self, fmt, *args):
        # لا نطبع سطر الطلب الخام (قد يحمل باراميترات حساسة في الرابط)؛
        # الطباعة التشخيصية المنقّحة تتم في handle_req بعد الرد.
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
        # تشخيص آمن: حالة التوكن وuser_id فقط، لا قيمة التوكن أبدًا.
        if diag and "oauth" in kinds:
            kind += ":" + diag
        return kind

    # ---- أدوات ----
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
        # دعم Range: مشغّل الفيديو في العميل يطلب أجزاء من الملف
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

    def error(self, code, message, err_code=32):
        self.send_json({"errors": [{"message": message, "code": err_code}]}, code)

    def _read_body(self):
        # العميل (HttpURLConnection) قد يرسل جسمًا مجزّأً (chunked) لبعض
        # الكيانات؛ BaseHTTPRequestHandler لا يفكّه تلقائيًا فنتعامل معه هنا.
        if "chunked" in (self.headers.get("Transfer-Encoding") or "").lower():
            chunks, total = [], 0
            while total <= MAX_BODY:
                line = self.rfile.readline(65536).strip()
                try:
                    size = int(line.split(b";")[0], 16)
                except Exception:
                    break
                if size <= 0:
                    # ترويسات ختامية حتى سطر فارغ
                    while True:
                        t = self.rfile.readline(65536)
                        if t in (b"\r\n", b"\n", b""):
                            break
                    break
                chunks.append(self.rfile.read(size))
                total += size
                self.rfile.readline(65536)  # CRLF بعد كل قطعة
            return b"".join(chunks)
        length = min(safe_int(self.headers.get("Content-Length"), 0), MAX_BODY)
        return self.rfile.read(length) if length > 0 else b""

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
                for k, v in json.loads(raw.decode("utf-8", "ignore")).items():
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
        """تفكيك multipart حقيقي: [(name, filename|None, content_type, body)].
        العميل يرسل الصورة كجزء ملف باسم image/banner/media مع filename،
        والحقول النصية أجزاء بلا filename — الخلط بينهما كان يكسر
        تغيير صورة البروفايل والغلاف."""
        if getattr(self, "_parts_cache", None) is not None:
            return self._parts_cache
        raw = getattr(self, "_raw_body", b"") or b""
        ctype = self.headers.get("Content-Type") or ""
        m = re.search(r"boundary=([^;]+)", ctype)
        parts = []
        if m and raw:
            boundary = b"--" + m.group(1).strip().strip('"').encode()
            for chunk in raw.split(boundary):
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
        """(user, diag, token): diag آمن للسجل (حالة + user_id فقط).

        التوكنات الصادرة دائمًا بصيغة <user_id>-<32 hex> ومخزّنة في
        sessions. لا نعيد إحياء توكن غائب من sessions اعتمادًا على
        البادئة: غيابه يعني إلغاءً مقصودًا (حظر/إعادة تعيين كلمة مرور/
        حذف حساب/خروج/استعادة نسخة أقدم)، وإحياؤه يكسر الإلغاء.
        البادئة تفيد التشخيص فقط: legacy-unknown:<id>."""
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
        safe = {k: ("<redacted>" if "password" in k.lower() else v) for k, v in p.items()}
        try:
            with open(LOG_PATH, "a", encoding="utf-8") as f:
                f.write("%s %s %s %s\n" % (time.strftime("%Y-%m-%d %H:%M:%S"),
                        method, path, json.dumps(safe, ensure_ascii=False)))
        except Exception:
            pass

    def tweets_query(self, c, p, where="", args=()):
        count = max(1, min(safe_int(p.get("count"), 50) or 50, 200))
        # تغريدات المحظورين مخفية من كل الخطوط والبحث
        sql = ("SELECT * FROM tweets WHERE user_id IN"
               " (SELECT id FROM users WHERE COALESCE(banned,0)=0) " + where)
        a = list(args)
        # مؤشرات الخط الغني الفعلية في هذا العميل: up_cursor (أحدث من)
        # وdown_cursor (أقدم من)، وكلاهما في طلب GAP. بدون قراءتها كان
        # كل طلب يعيد أحدث صفحة، فلا تُبلَغ التغريدات الأقدم أبدًا.
        up = safe_int(p.get("up_cursor"))
        down = safe_int(p.get("down_cursor"))
        if up > 0 and down > 0:
            # GAP: املأ بين حدّي الفجوة (down < id < up)
            sql += " AND id>? AND id<?"; a += [down, up]
        elif up > 0:
            sql += " AND id>?"; a.append(up)
        elif down > 0:
            sql += " AND id<?"; a.append(down)
        if safe_int(p.get("since_id")):
            sql += " AND id>?"; a.append(safe_int(p["since_id"]))
        max_id = safe_int(p.get("max_id")) or safe_int(p.get("cursor"))
        if max_id:
            # cursor الخط الغني = آخر id ظهر؛ التالي أقدم منه
            sql += " AND id<?" if p.get("cursor") and not p.get("max_id") else " AND id<=?"
            a.append(max_id)
        sql += " ORDER BY id DESC LIMIT ?"; a.append(count)
        return c.execute(sql, a).fetchall()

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
        c.execute("INSERT INTO users(id,screen_name,name,description,location,pw_hash,created_at,email,phone)"
                  " VALUES(?,?,?,?,?,?,?,?,?)",
                  (uid, screen_name, (name or screen_name)[:50],
                   "حساب محلي على هذا الجهاز", "", hash_pw(password),
                   int(time.time()), email or "", phone or ""))
        # v5: لا حسابات بذرة، فلا متابَعات تلقائية؛ يبدأ الحساب نظيفًا.
        return c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()

    def issue_session(self, c, u):
        token = "%d-%s" % (u["id"], secrets.token_hex(16))
        secret = secrets.token_hex(20)
        c.execute("INSERT OR REPLACE INTO sessions(token,user_id) VALUES(?,?)", (token, u["id"]))
        return token, secret

    def authenticate(self, c, identifier, password, allow_create=True):
        """تحقق دخول موحّد لكل مسارات العميل (xauth_password/access_token).

        يرجع (user, None) أو (None, (http_code, message, err_code)).
        المعرّف: اسم مستخدم (بـ@ أو بدون) أو إيميل، دون حساسية حالة
        وبلا مسافات طرفية. كلمة المرور دقيقة كما هي. حساب غير موجود
        يُنشأ عند أول دخول (سلوك السيرفر المحلي المعلن)؛ حساب موجود
        لا يقبل إلا كلمة مروره. المحذوف يُنشأ من جديد بـID جديد."""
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
            # اسم بصيغة العميل المنظّفة (حساب أُنشئ من دخول مباشر قديم)
            sn = clean_screen_name(ident)
            u = c.execute("SELECT * FROM users WHERE screen_name=? COLLATE NOCASE",
                          (sn,)).fetchone()
            if u is None:
                if not registration_open(c) or \
                        cfg_bool(c, "maintenance_mode", False):
                    return None, (403, "التسجيل مغلق مؤقتًا من إدارة "
                                  "السيرفر المحلي. الحسابات الموجودة تدخل عاديًا.", 261)
                if HOSTED and len(password) < 6:
                    # إنشاء حساب جديد على الإنترنت عبر الدخول المباشر
                    # يخضع لنفس حد التسجيل (6+)؛ المحلي كما هو تمامًا.
                    return None, (403, "Password must be at least 6 characters "
                                  "on this server.", 32)
                if not allow_create:
                    return None, (401, "Wrong username or password for this local "
                                  "account. If you forgot it, reset it from the "
                                  "admin panel: http://127.0.0.1:8765/admin", 32)
                u = self.create_local_user(
                    c, sn, ident, password,
                    email=ident if "@" in ident[1:] else "")
        elif not u["pw_hash"]:
            # حساب مستعاد/قديم بلا كلمة مرور محفوظة: لا يُفتح بأي
            # كلمة مرور (كان يمرّ صامتًا)؛ الأدمن يعيّن له واحدة.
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
        # JsonLoginResponse.a(): وجود oauth_token غير فارغ وحده يجعل
        # LoginResponse نوع 1 (دخول مباشر) ويتجاهل كل حقول التحقق.
        # نصرّح أيضًا بصفر/فراغ حقول التحدي حتى لا يبقى أي التباس عند
        # أي محلّل: رابط التحقق فارغ صراحةً فلا يُفتح أي WebView.
        return {"oauth_token": token, "oauth_token_secret": secret,
                "user_id": str(u["id"]), "screen_name": u["screen_name"],
                "x_auth_expires": "0", "kdt": secrets.token_hex(10),
                "login_verification_user_id": 0,
                "login_verification_request_id": "",
                "login_verification_request_url": "",
                "login_verification_request_type": 0,
                "login_verification_request_cause": 0}

    def dm_entry(self, c, d):
        conv = "%d-%d" % tuple(sorted((d["sender_id"], d["recipient_id"])))
        return {"message": {
            "id": str(d["id"]), "conversation_id": conv,
            "request_id": str(d["id"]), "affects_sort": True,
            "message_data": {"id": str(d["id"]), "time": str(d["created_at"] * 1000),
                             "sender_id": str(d["sender_id"]),
                             "recipient_id": str(d["recipient_id"]),
                             "text": d["text"], "entities": entities_for(d["text"], c),
                             "media": [media_entity(c, x) for x in
                                       (d["media_ids"] or "").split(",") if x.strip()]
                             if "media_ids" in d.keys() and d["media_ids"] else []}}}

    def dm_payload(self, c, me_id, rows):
        users, convs = {}, {}
        for d in rows:
            for uid in (d["sender_id"], d["recipient_id"]):
                u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone()
                if u:
                    users[str(uid)] = user_obj(c, u, me_id)
            conv = "%d-%d" % tuple(sorted((d["sender_id"], d["recipient_id"])))
            convs[conv] = {"conversation_id": conv, "type": "ONE_TO_ONE",
                           "sort_event_id": str(d["id"]),
                           "participants": [{"user_id": str(d["sender_id"])},
                                            {"user_id": str(d["recipient_id"])}]}
        entries = [self.dm_entry(c, d) for d in rows]
        timeline = {"status": "HAS_MORE",
                    "min_entry_id": str(rows[-1]["id"]) if rows else "0",
                    "max_entry_id": str(rows[0]["id"]) if rows else "0",
                    "cursor": str(rows[-1]["id"]) if rows else "0"}
        return {"inbox_timeline": timeline, "conversation_timeline": timeline,
                "inbox_timelines": {"trusted": timeline, "untrusted": timeline},
                "entries": entries, "users": users, "conversations": convs}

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
                "uri": "/%s/lists/%s" % (owner["screen_name"] if owner else "local", lst["name"]),
                "subscriber_count": subscribers, "member_count": members, "mode": lst["mode"],
                "description": lst["description"] or "", "slug": lst["name"],
                "full_name": "@%s/%s" % (owner["screen_name"] if owner else "local", lst["name"]),
                "created_at": tw_date(lst["created_at"]), "following": subscribed,
                "user": user_obj(c, owner, me_id) if owner else {}}

    # ---- المعالجة ----
    def do_GET(self): self.handle_req()
    def do_POST(self): self.handle_req()
    def do_HEAD(self): self.handle_req()
    def do_PUT(self): self.handle_req()
    def do_DELETE(self): self.handle_req()

    # ---- v6: واجهة إدارة بالمتصفح (/admin) ----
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
        return ("<!DOCTYPE html><html dir=rtl lang=ar><head><meta charset=utf-8>"
                "<meta name=viewport content='width=device-width,initial-scale=1'>"
                "<title>%s — إدارة تويتر المحلي</title><style>"
                "body{font-family:sans-serif;background:#e8f5fd;margin:0;padding:16px;color:#14171a}"
                ".card{background:#fff;border-radius:12px;padding:16px;margin:0 auto 14px;max-width:980px;"
                "box-shadow:0 1px 4px rgba(0,0,0,.12)}h1{font-size:20px}h2{font-size:16px}"
                "table{width:100%%;border-collapse:collapse;font-size:14px}"
                "td,th{padding:8px 6px;border-bottom:1px solid #e1e8ed;text-align:right;vertical-align:top}"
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
            " (حقيقي %d) 🔁 <input type=number name=rt_target value=%d min=0 style='width:90px'>"
            " (حقيقي %d) <button>تعيين الأعداد</button></form><br>"
            "<form class=inline method=post action=/admin/action>%s"
            "<input type=hidden name=action value=edit_tweet>"
            "<textarea name=text rows=2 cols=40>%s</textarea>"
            "<button class=gray>تعديل النص</button></form> "
            "<form class=inline method=post action=/admin/action>%s"
            "<input type=hidden name=action value=%s>"
            "<button class=gray>%s</button></form> "
            "<form class=inline method=post action=/admin/action "
            "onsubmit=\"return confirm('حذف هذه التغريدة؟')\">%s"
            "<input type=hidden name=action value=delete_tweet>"
            "<button class=danger>حذف</button></form>"
            % (esc(au[0] if au else "?"), tw_date(t["created_at"]),
               " · 📌 مثبّتة" if pinned else "", hid, disp_fav, real_fav,
               disp_rt, real_rt, hid, esc(t["text"] or ""), hid,
               "unpin_tweet" if pinned else "pin_tweet",
               "إلغاء التثبيت" if pinned else "📌 تثبيت", hid))

    def admin_route(self, path, p):
        # محليًا: localhost فقط. استضافة: كلمة مرور الأدمن هي البوابة.
        if not HOSTED and self.client_address[0] not in ("127.0.0.1", "::1"):
            return self.send_html(self.admin_page("ممنوع",
                "<div class=card><h1>⛔ لوحة الإدارة من نفس الجهاز فقط</h1></div>"), 403)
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
                return self.send_html(self.admin_page("ممنوع",
                    "<div class=card><h1>⛔ في وضع الاستضافة تُضبط كلمة مرور الأدمن من متغير البيئة TW_ADMIN_PASSWORD (12 حرفًا على الأقل) في إعدادات الاستضافة، لا من المتصفح.</h1></div>"), 403)
            if admin_hash:
                return self.admin_redirect("/admin")
            pw = p.get("password") or ""
            if len(pw) < 6 or pw != (p.get("confirm") or ""):
                return self.send_html(self.admin_page("إعداد الإدارة",
                    "<div class=card><div class=err>كلمة المرور 6 أحرف على الأقل ويجب أن تتطابق.</div>"
                    "<p><a href=/admin>رجوع</a></p></div>"))
            with db() as c:
                c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('admin_pw_hash',?)",
                          (hash_pw(pw),))
            schedule_backup()
            return self.admin_redirect("/admin?msg=" + _q("تم إنشاء كلمة مرور الإدارة، سجّل الدخول بها."))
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
            return self.send_html(self.admin_page("دخول الإدارة",
                "<div class=card><div class=err>كلمة مرور الإدارة غير صحيحة.</div>"
                "<p><a href=/admin>حاول مجددًا</a></p></div>"), 401)
        if HOSTED and not admin_hash and not admin_env_password():
            return self.send_html(self.admin_page("إعداد الإدارة",
                "<div class=card><h1>⛔ لوحة الإدارة مقفلة</h1>"
                "<p>في وضع الاستضافة العامة لا تُفتح اللوحة حتى تضبط "
                "<code>TW_ADMIN_PASSWORD</code> (12 حرفًا على الأقل) في متغيرات بيئة "
                "الاستضافة ثم تعيد تحميل التطبيق.</p></div>"), 403)
        if not admin_hash and not admin_env_password():
            return self.send_html(self.admin_page("إعداد الإدارة", flash +
                "<div class=card><h1>🐦 إدارة تويتر المحلي " + SERVER_VERSION + "</h1>"
                "<p>أول مرة: حدّد كلمة مرور للإدارة (خاصة باللوحة، ليست كلمة مرور حسابك).</p>"
                "<form method=post action=/admin/setup>"
                "<input type=password name=password placeholder='كلمة مرور الإدارة' required><br>"
                "<input type=password name=confirm placeholder='أعد كتابتها' required><br>"
                "<button>إنشاء ودخول اللوحة</button></form>"
                "<p class=muted>نسيتها لاحقًا؟ في Termux: "
                "<code>python twitter_local_server.py --reset-admin-password</code></p></div>"))
        if not sess:
            return self.send_html(self.admin_page("دخول الإدارة", flash +
                "<div class=card><h1>🐦 إدارة تويتر المحلي " + SERVER_VERSION + "</h1>"
                "<form method=post action=/admin/login>"
                "<input type=password name=password placeholder='كلمة مرور الإدارة' required>"
                "<button>دخول</button></form>"
                "<p class=muted>نسيتها؟ في Termux: "
                "<code>python twitter_local_server.py --reset-admin-password</code></p></div>"))
        csrf = sess["csrf"]
        def csrf_ok():
            return hmac.compare_digest(p.get("csrf") or "", csrf)
        if self.command == "POST" and not csrf_ok():
            return self.send_html(self.admin_page("خطأ",
                "<div class=card><div class=err>رمز الحماية غير صالح، أعد تحميل الصفحة.</div></div>"), 403)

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
                return self.admin_redirect("/admin?msg=" + _q("لم تُستعاد النسخة: فعّل تأكيد الاستبدال أولًا."))
            data = self._multipart_file("backup")
            if not data:
                return self.admin_redirect("/admin?msg=" + _q("لم يصل ملف النسخة الاحتياطية."))
            ok, message = restore_backup_bytes(data)
            if ok:
                schedule_backup()
            return self.admin_redirect("/admin?msg=" + _q(message))
        if path == "/admin/action" and self.command == "POST":
            action = p.get("action") or ""
            uid = safe_int(p.get("user_id"))
            tid = safe_int(p.get("tweet_id"))
            done = "تم."
            immediate_backup = False
            with db() as c:
                u = c.execute("SELECT * FROM users WHERE id=?", (uid,)).fetchone() if uid else None
                if action == "verify" and u:
                    c.execute("UPDATE users SET verified=1 WHERE id=?", (uid,))
                    done = "وُثّق @%s ✅ ستظهر الشارة في التطبيق." % u["screen_name"]
                elif action == "unverify" and u:
                    c.execute("UPDATE users SET verified=0 WHERE id=?", (uid,))
                    done = "أُلغي توثيق @%s." % u["screen_name"]
                elif action == "ban" and u:
                    hours = safe_int(p.get("duration_hours"))
                    until = int(time.time()) + hours * 3600 if hours > 0 else 0
                    reason = (p.get("reason") or "").strip()[:200]
                    c.execute("UPDATE users SET banned=1, ban_until=?, ban_reason=?"
                              " WHERE id=?", (until, reason, uid))
                    c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
                    done = ("حُظر @%s 🚫 %s%s. قُطعت جلساته ولن يدخل ولن تظهر "
                            "تغريداته أثناء الحظر."
                            % (u["screen_name"],
                               ("حتى " + time.strftime("%Y-%m-%d %H:%M",
                                time.localtime(until))) if until else "دائمًا",
                               (" — السبب: " + reason) if reason else ""))
                elif action == "unban" and u:
                    c.execute("UPDATE users SET banned=0, ban_until=0, ban_reason=''"
                              " WHERE id=?", (uid,))
                    done = "فُك حظر @%s يدويًا." % u["screen_name"]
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
                    done = ("قُيّد @%s (%s) حتى %s.%s يدخل ويقرأ عاديًا."
                            % (u["screen_name"],
                               {"posting": "نشر", "media": "وسائط"}.get(scope, "نشر ووسائط"),
                               time.strftime("%Y-%m-%d %H:%M", time.localtime(until)),
                               (" السبب: " + reason) if reason else ""))
                elif action == "unrestrict" and u:
                    c.execute("UPDATE users SET restrict_until=0,"
                              " media_restrict_until=0, restrict_reason='' WHERE id=?",
                              (uid,))
                    done = "رُفع التقييد عن @%s." % u["screen_name"]
                elif action == "edit" and u:
                    if (p.get("name") or "").strip():
                        c.execute("UPDATE users SET name=? WHERE id=?",
                                  (p["name"].strip()[:50], uid))
                    c.execute("UPDATE users SET description=?, location=?, url=? WHERE id=?",
                              ((p.get("description") or "")[:160],
                               (p.get("location") or "")[:30],
                               (p.get("url") or "").strip()[:100], uid))
                    done = "حُدّث بروفايل @%s." % u["screen_name"]
                elif action == "reset_password" and u:
                    new = p.get("new_password") or ""
                    if len(new) < 6:
                        done = "كلمة المرور الجديدة 6 أحرف على الأقل."
                    else:
                        c.execute("UPDATE users SET pw_hash=? WHERE id=?", (hash_pw(new), uid))
                        c.execute("DELETE FROM sessions WHERE user_id=?", (uid,))
                        done = "أُعيد تعيين كلمة مرور @%s." % u["screen_name"]
                elif action == "delete_user" and u:
                    if p.get("confirm") != "yes":
                        done = "لم يُحذف الحساب: التأكيد مطلوب."
                    else:
                        sn = u["screen_name"]
                        delete_user_cascade(c, uid)
                        immediate_backup = True
                        done = "حُذف حساب @%s وكل محتواه." % sn
                elif action == "delete_all_users":
                    # تأكيد مزدوج صريح: خانة تأكيد + كتابة العبارة
                    if p.get("confirm") != "yes" or \
                            (p.get("confirm_text") or "").strip() != "حذف جميع الحسابات":
                        done = ("لم يُحذف شيء: فعّل خانة التأكيد واكتب "
                                "«حذف جميع الحسابات» بالضبط.")
                    else:
                        n = delete_all_accounts(c)
                        immediate_backup = True
                        done = ("حُذفت جميع الحسابات (%d) وكل محتواها. "
                                "كلمة مرور الإدارة باقية؛ أنشئ حسابًا جديدًا "
                                "من التطبيق." % n)
                elif action == "set_counts" and tid:
                    # الأدمن يدخل العدد المعروض المستهدف؛ نحفظ قاعدة =
                    # الهدف - الحقيقي الآن، فيزيد اللايك الحقيقي فوقه.
                    t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    if t and t["retweet_of"]:
                        tid = t["retweet_of"]
                        t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    if t:
                        real_fav = c.execute("SELECT COUNT(*) FROM favorites WHERE tweet_id=?",
                                             (tid,)).fetchone()[0]
                        real_rt = c.execute("SELECT COUNT(*) FROM tweets WHERE retweet_of=?",
                                            (tid,)).fetchone()[0]
                        fav_t = max(0, min(safe_int(p.get("fav_target")), 999999999))
                        rt_t = max(0, min(safe_int(p.get("rt_target")), 999999999))
                        c.execute("UPDATE tweets SET admin_fav_base=?, admin_rt_base=?"
                                  " WHERE id=?", (fav_t - real_fav, rt_t - real_rt, tid))
                        uid = t["user_id"]
                        done = ("عُيّنت أعداد التغريدة: ❤ %d (حقيقي %d) · 🔁 %d "
                                "(حقيقي %d). التفاعل الحقيقي يزيد فوقها."
                                % (fav_t, real_fav, rt_t, real_rt))
                    else:
                        done = "التغريدة غير موجودة."
                elif action == "edit_tweet" and tid:
                    t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    new_text = (p.get("text") or "").strip()
                    if t and t["retweet_of"]:
                        done = "هذه ريتويت؛ عدّل التغريدة الأصلية."
                    elif t and (new_text or t["media_ids"]):
                        c.execute("UPDATE tweets SET text=? WHERE id=?",
                                  (new_text[:1000], tid))
                        # نصوص الريتويت نسخ جامدة: أعد بناءها
                        au = c.execute("SELECT screen_name FROM users WHERE id=?",
                                       (t["user_id"],)).fetchone()
                        c.execute("UPDATE tweets SET text=? WHERE retweet_of=?",
                                  ("RT @%s: %s" % (au[0] if au else "local", new_text), tid))
                        uid = t["user_id"]
                        done = "عُدّلت التغريدة."
                    else:
                        done = "نص فارغ أو تغريدة غير موجودة."
                elif action in ("pin_tweet", "unpin_tweet") and tid:
                    t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    if t:
                        uid = t["user_id"]
                        c.execute("UPDATE users SET pinned_tweet_id=? WHERE id=?",
                                  (tid if action == "pin_tweet" else 0, uid))
                        done = "ثُبّتت التغريدة في البروفايل." if action == "pin_tweet" \
                            else "أُلغي تثبيت التغريدة."
                elif action in ("post_as", "schedule_post") and u:
                    text = (p.get("text") or "").strip()
                    if is_banned(u):
                        done = "الحساب محظور؛ فك الحظر أولًا حتى لا تُنشر تغريدة مخفية."
                    elif not text:
                        done = "اكتب نص التغريدة أولًا."
                    elif action == "post_as":
                        new_id = next_id(c, "tweet", 700000000000000001)
                        c.execute("INSERT INTO tweets(id,user_id,text,created_at)"
                                  " VALUES(?,?,?,?)",
                                  (new_id, uid, text[:1000], int(time.time())))
                        done = "نُشرت تغريدة باسم @%s." % u["screen_name"]
                    else:
                        mins = max(1, min(safe_int(p.get("delay_minutes"), 60), 525600))
                        c.execute("INSERT INTO scheduled_tweets(user_id,text,publish_at,created_at)"
                                  " VALUES(?,?,?,?)",
                                  (uid, text[:1000], int(time.time()) + mins * 60,
                                   int(time.time())))
                        done = ("جُدولت تغريدة باسم @%s بعد %d دقيقة (تُنشر عند أول "
                                "طلب بعد موعدها، حتى لو كان السيرفر متوقفًا وقتها)."
                                % (u["screen_name"], mins))
                elif action == "cancel_schedule":
                    sid = safe_int(p.get("schedule_id"))
                    c.execute("DELETE FROM scheduled_tweets WHERE id=?", (sid,))
                    done = "أُلغيت التغريدة المجدولة."
                elif action == "set_user_counts" and u:
                    real_f = c.execute("SELECT COUNT(*) FROM follows WHERE followee_id=?",
                                       (uid,)).fetchone()[0]
                    real_g = c.execute("SELECT COUNT(*) FROM follows WHERE follower_id=?",
                                       (uid,)).fetchone()[0]
                    f_t = max(0, min(safe_int(p.get("followers_target")), 999999999))
                    g_t = max(0, min(safe_int(p.get("following_target")), 999999999))
                    c.execute("UPDATE users SET admin_followers_base=?,"
                              " admin_following_base=? WHERE id=?",
                              (f_t - real_f, g_t - real_g, uid))
                    done = ("عُيّنت أعداد @%s المعروضة: %d متابِع (حقيقي %d) · "
                            "%d متابَع (حقيقي %d)." % (u["screen_name"], f_t, real_f, g_t, real_g))
                elif action == "change_identity" and u:
                    sn = (p.get("screen_name") or "").strip().lstrip("@")
                    em = (p.get("email") or "").strip()
                    if not re.match(r"^[A-Za-z0-9_]{1,15}$", sn):
                        done = "اسم المستخدم: حروف وأرقام وشرطة سفلية فقط (1-15)."
                    elif c.execute("SELECT 1 FROM users WHERE screen_name=? COLLATE NOCASE AND id<>?",
                                   (sn, uid)).fetchone():
                        done = "اسم المستخدم @%s مستخدم بحساب آخر." % sn
                    elif em and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", em):
                        done = "صيغة الإيميل غير صحيحة."
                    elif em and c.execute("SELECT 1 FROM users WHERE email=? COLLATE NOCASE"
                                          " AND email<>'' AND id<>?", (em, uid)).fetchone():
                        done = "الإيميل مستخدم بحساب آخر."
                    else:
                        c.execute("UPDATE users SET screen_name=?, email=? WHERE id=?",
                                  (sn, em, uid))
                        done = ("حُدّثت هوية الحساب إلى @%s. الجلسة الحالية تبقى، "
                                "والدخول القادم بالاسم/الإيميل الجديد." % sn)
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
                    done = "حُفظت إعدادات النشر العامة."
                elif action == "delete_tweet" and tid:
                    t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                    if t:
                        c.execute("DELETE FROM favorites WHERE tweet_id=?", (tid,))
                        c.execute("DELETE FROM tweets WHERE id=? OR retweet_of=?", (tid, tid))
                        done = "حُذفت التغريدة."
                else:
                    done = "إجراء غير معروف أو حساب غير موجود."
                admin_log_add(c, action, done)
            if immediate_backup:
                # فورًا بعد التزام المعاملة: النسخة بجانب السيرفر تعكس
                # الحذف حتى لا تُستعاد الحسابات من نسخة قديمة دون قصد
                with LOCK:
                    write_backup_file()
            else:
                schedule_backup()
            back = p.get("back") or ""
            if not back.startswith("/admin"):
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
                    return self.send_html(self.admin_page("غير موجود",
                        "<div class=card><h1>الحساب غير موجود</h1><p><a href=/admin>رجوع</a></p></div>"), 404)
                tweets = c.execute("SELECT * FROM tweets WHERE user_id=? ORDER BY id DESC LIMIT 100",
                                   (uid,)).fetchall()
                esc = html.escape
                rows = "".join(
                    "<tr><td><b>%s</b>%s</td></tr>" %
                    (esc(t["text"] or "(وسائط فقط)"),
                     self.tweet_admin_controls(c, t, csrf, "/admin/user/%d" % uid))
                    for t in tweets) or "<tr><td>لا تغريدات بعد.</td></tr>"
                inner = flash + (
                    "<div class=card><h1><img class=av src='/img/avatar/%d.png'> %s "
                    "<span class=muted>@%s</span> %s %s</h1>"
                    "<p class=muted>%s · أُنشئ %s</p>"
                    "<p><a class=btn href=/admin>⬅ كل الحسابات</a></p></div>"
                    "<div class=card><h2>تعديل البروفايل</h2>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s><input type=hidden name=action value=edit>"
                    "<input type=hidden name=user_id value=%d>"
                    "الاسم <input name=name value=\"%s\"><br>"
                    "الوصف <textarea name=description rows=2 cols=40>%s</textarea><br>"
                    "الموقع <input name=location value=\"%s\"> الرابط <input name=url value=\"%s\"><br>"
                    "<button>حفظ التعديل</button></form>"
                    "<h2>حذف هذا الحساب</h2>"
                    "<form method=post action=/admin/action "
                    "onsubmit=\"return confirm('حذف هذا الحساب وكل محتواه نهائيًا؟')\">"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=delete_user>"
                    "<input type=hidden name=user_id value=%d>"
                    "<input type=hidden name=confirm value=yes>"
                    "<button class=danger>🗑 حذف حساب @%s نهائيًا</button></form>"
                    "<h2>إعادة تعيين كلمة المرور (استرداد الدخول)</h2>"
                    "<p class=muted>إن نسيت كلمة مرور هذا الحساب أو علقت عند "
                    "«توثيق هويتك»: عيّن كلمة جديدة هنا ثم ادخل بها من التطبيق "
                    "باسم المستخدم أو الإيميل.</p>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=reset_password>"
                    "<input type=hidden name=user_id value=%d>"
                    "<input type=password name=new_password placeholder='كلمة مرور محلية جديدة'>"
                    "<button class=gray>تعيين</button></form></div>"
                    "<div class=card><h2>تغريدات الحساب (%d)</h2><table>%s</table></div>"
                    % (uid, esc(u["name"] or ""), esc(u["screen_name"]),
                       "✅ موثّق" if u["verified"] else "", "🚫 محظور" if is_banned(u) else "",
                       esc(u["email"] or "بلا إيميل"), tw_date(u["created_at"]),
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
                    "<tr><td>%s<div class=muted>تُنشر %s</div></td><td>"
                    "<form class=inline method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=cancel_schedule>"
                    "<input type=hidden name=user_id value=%d>"
                    "<input type=hidden name=schedule_id value=%d>"
                    "<input type=hidden name=back value=\"/admin/user/%d\">"
                    "<button class=danger>إلغاء</button></form></td></tr>"
                    % (esc(r["text"]), time.strftime(
                        "%Y-%m-%d %H:%M", time.localtime(r["publish_at"])),
                       csrf, uid, r["id"], uid) for r in sched)
                inner += (
                    "<div class=card><h2>👤 الهوية والأعداد المعروضة</h2>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=change_identity>"
                    "<input type=hidden name=user_id value=%d>"
                    "اسم المستخدم @<input name=screen_name value=\"%s\"> "
                    "الإيميل <input name=email value=\"%s\"> "
                    "<button>حفظ الهوية</button></form>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=set_user_counts>"
                    "<input type=hidden name=user_id value=%d>"
                    "متابِعون معروضون <input type=number name=followers_target value=%d min=0>"
                    " (حقيقي %d) · متابَعون معروضون "
                    "<input type=number name=following_target value=%d min=0>"
                    " (حقيقي %d) <button>تعيين الأعداد</button></form>"
                    "<p class=muted>العدد المعروض = ما تعيّنه + العلاقات الحقيقية "
                    "التي تأتي بعده. قوائم المتابِعين داخل التطبيق تبقى حقيقية.</p></div>"
                    "<div class=card><h2>📣 نشر باسم هذا الحساب / جدولة</h2>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=user_id value=%d>"
                    "<textarea name=text rows=3 cols=50 placeholder='نص التغريدة'></textarea><br>"
                    "<button name=action value=post_as>نشر الآن باسم الحساب</button> "
                    "بعد <input type=number name=delay_minutes value=60 min=1 style='width:80px'> دقيقة "
                    "<button class=gray name=action value=schedule_post>جدولة</button></form>"
                    "%s</div>"
                    % (csrf, uid, esc(u["screen_name"], quote=True),
                       esc(u["email"] or "", quote=True), csrf, uid, disp_f, real_f,
                       disp_g, real_g, csrf, uid,
                       ("<h2>مجدولة معلّقة</h2><table>%s</table>" % sched_rows)
                       if sched_rows else ""))
            return self.send_html(self.admin_page("@" + u["screen_name"], inner))

        if path == "/admin/tweets" and self.command == "GET":
            q = (p.get("q") or "").strip()
            with db() as c:
                publish_due_scheduled(c)
                if q:
                    tweets = c.execute(
                        "SELECT t.* FROM tweets t JOIN users u ON u.id=t.user_id"
                        " WHERE t.text LIKE ? OR u.screen_name LIKE ?"
                        " ORDER BY t.id DESC LIMIT 100",
                        ("%" + q + "%", "%" + q.lstrip("@") + "%")).fetchall()
                else:
                    tweets = c.execute("SELECT * FROM tweets ORDER BY id DESC"
                                       " LIMIT 100").fetchall()
                esc = html.escape
                rows = "".join(
                    "<tr><td><b>%s</b>%s</td></tr>" %
                    (esc(t["text"] or "(وسائط فقط)"),
                     self.tweet_admin_controls(c, t, csrf, "/admin/tweets"))
                    for t in tweets) or "<tr><td>لا تغريدات مطابقة.</td></tr>"
                inner = flash + (
                    "<div class=card><h1>🐦 إدارة التغريدات</h1>"
                    "<p><a class=btn href=/admin>⬅ لوحة الإدارة</a></p>"
                    "<form method=get action=/admin/tweets>"
                    "<input name=q value=\"%s\" placeholder='بحث بنص أو @يوزر'>"
                    "<button>بحث</button></form>"
                    "<p class=muted>عيّن اللايكات/الريتويت المعروضة، عدّل النص، "
                    "ثبّت أو احذف. العدد المعروض = ما تعيّنه + التفاعل الحقيقي بعده.</p></div>"
                    "<div class=card><table>%s</table></div>"
                    % (esc(q, quote=True), rows))
            return self.send_html(self.admin_page("إدارة التغريدات", inner))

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
                    actions = (act("unverify", "إلغاء التوثيق", "gray") if u["verified"]
                               else act("verify", "✅ توثيق"))
                    if is_banned(u):
                        actions += act("unban", "فك الحظر الآن")
                    else:
                        actions += (
                            "<form class=inline method=post action=/admin/action>"
                            "<input type=hidden name=csrf value=%s>"
                            "<input type=hidden name=action value=ban>"
                            "<input type=hidden name=user_id value=%d>"
                            "<select name=duration_hours>"
                            "<option value=1>ساعة</option><option value=6>6 ساعات</option>"
                            "<option value=24 selected>يوم</option>"
                            "<option value=72>3 أيام</option><option value=168>أسبوع</option>"
                            "<option value=720>شهر</option><option value=0>دائم</option></select>"
                            "<input name=reason placeholder='سبب الحظر (اختياري)' size=14>"
                            "<button class=danger>🚫 حظر</button></form> "
                            "<form class=inline method=post action=/admin/action>"
                            "<input type=hidden name=csrf value=%s>"
                            "<input type=hidden name=action value=restrict>"
                            "<input type=hidden name=user_id value=%d>"
                            "<select name=scope><option value=posting>تقييد نشر</option>"
                            "<option value=media>تقييد وسائط</option>"
                            "<option value=both>نشر ووسائط</option></select>"
                            "<select name=duration_hours>"
                            "<option value=1>ساعة</option><option value=24 selected>يوم</option>"
                            "<option value=168>أسبوع</option></select>"
                            "<input name=reason placeholder='السبب' size=10>"
                            "<button class=gray>تقييد</button></form> "
                            % (csrf, uid, csrf, uid))
                    _now = int(time.time())
                    if (u["restrict_until"] if "restrict_until" in u.keys() else 0) > _now or \
                            (u["media_restrict_until"] if "media_restrict_until" in u.keys() else 0) > _now:
                        actions += act("unrestrict", "رفع التقييد")
                    actions += ("<a class=btn href=/admin/user/%d>تغريدات/تعديل</a> " % uid)
                    actions += ("<form class=inline method=post action=/admin/action "
                                "onsubmit=\"return confirm('حذف الحساب وكل محتواه نهائيًا؟')\">"
                                "<input type=hidden name=csrf value=%s>"
                                "<input type=hidden name=action value=delete_user>"
                                "<input type=hidden name=user_id value=%d>"
                                "<input type=hidden name=confirm value=yes>"
                                "<button class=danger>حذف الحساب</button></form>" % (csrf, uid))
                    rows.append(
                        "<tr><td><img class=av src='/img/avatar/%d.png'> <b>%s</b> %s %s"
                        "<div class=muted>@%s · %s</div><div class=muted>أُنشئ %s</div></td>"
                        "<td>%d تغريدة<br>%d متابِع</td><td>%s</td></tr>" %
                        (uid, esc(u["name"] or ""), "✅" if u["verified"] else "",
                         (("🚫 محظور حتى %s%s" % (
                             time.strftime("%Y-%m-%d %H:%M",
                                           time.localtime(u["ban_until"])),
                             (" — " + esc(u["ban_reason"])) if u["ban_reason"] else ""))
                          if is_banned(u) and u["ban_until"] else
                          ("🚫 محظور دائمًا%s" % (
                              (" — " + esc(u["ban_reason"])) if u["ban_reason"] else ""))
                          if is_banned(u) else
                          ("⏳ مقيّد حتى %s" % time.strftime(
                              "%Y-%m-%d %H:%M", time.localtime(max(
                                  u["restrict_until"] or 0,
                                  u["media_restrict_until"] or 0))))
                          if max(u["restrict_until"] or 0,
                                 u["media_restrict_until"] or 0) > int(time.time())
                          else ""), esc(u["screen_name"]),
                         esc(u["email"] or "بلا إيميل"), tw_date(u["created_at"]), tc, fc, actions))
                backup_info = "لا توجد بعد"
                if os.path.exists(BACKUP_PATH):
                    backup_info = "%s (%.1f KB، آخر تحديث %s)" % (
                        BACKUP_PATH, os.path.getsize(BACKUP_PATH) / 1024.0,
                        time.strftime("%Y-%m-%d %H:%M", time.localtime(os.path.getmtime(BACKUP_PATH))))
                inner = flash + (
                    "<div class=card><h1>🐦 إدارة تويتر المحلي " + SERVER_VERSION + "</h1>"
                    "<div class=stats>"
                    "<div class=stat><b>%d</b>حساب</div><div class=stat><b>%d</b>تغريدة</div>"
                    "<div class=stat><b>%d</b>وسائط</div><div class=stat><b>%d</b>رسالة</div>"
                    "<div class=stat><b>%d</b>قائمة</div><div class=stat><b>%d</b>موثّق</div>"
                    "<div class=stat><b>%d</b>محظور</div></div>"
                    "<form method=get action=/admin><input name=q value=\"%s\" "
                    "placeholder='بحث بالاسم أو اليوزر أو الإيميل'><button>بحث</button></form>"
                    "<form class=inline method=post action=/admin/logout>"
                    "<input type=hidden name=csrf value=%s><button class=gray>تسجيل خروج الإدارة</button></form>"
                    "</div>"
                    "<div class=card><h2>الحسابات</h2><table>%s</table></div>"
                    "<div class=card><h2>⚙️ إعدادات السيرفر — حذف الحسابات</h2>"
                    "<p>حذف حساب معين: زر «حذف الحساب» بجانب كل حساب في جدول "
                    "الحسابات أعلاه، أو افتح «تغريدات/تعديل» للحساب.</p>"
                    "<h2>🗑 حذف جميع الحسابات</h2>"
                    "<p class=err>يحذف كل الحسابات والتغريدات والوسائط والرسائل "
                    "والقوائم والجلسات نهائيًا، ويحدّث النسخة الاحتياطية فورًا. "
                    "تبقى كلمة مرور الإدارة وإعدادات السيرفر فقط.</p>"
                    "<form method=post action=/admin/action "
                    "onsubmit=\"return confirm('حذف جميع الحسابات وكل محتواها نهائيًا؟')\">"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=delete_all_users>"
                    "<label><input type=checkbox name=confirm value=yes> "
                    "أؤكد حذف جميع الحسابات</label><br>"
                    "<input name=confirm_text placeholder='اكتب: حذف جميع الحسابات' required> "
                    "<button class=danger>حذف جميع الحسابات نهائيًا</button></form></div>"
                    "<div class=card><h2>💾 الحفظ والنسخ الاحتياطي</h2>"
                    "<p>قاعدة العمل: <code>%s</code><br>النسخة التلقائية بجانب السيرفر: <code>%s</code></p>"
                    "<p class=muted>النسخة تُحدَّث تلقائيًا بعد كل تغيير وفيها الحسابات والتغريدات "
                    "والوسائط والرسائل والقوائم والإعدادات. انسخ ملفها لأي مكان لحفظه.</p>"
                    "<p><a class=btn href=/admin/backup>⬇ تنزيل نسخة احتياطية الآن</a></p>"
                    "<form method=post action=/admin/import enctype='multipart/form-data' "
                    "onsubmit=\"return confirm('الاستعادة تستبدل كل البيانات الحالية. متابعة؟')\">"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=file name=backup accept='.zip' required> "
                    "<label><input type=checkbox name=confirm value=yes> أؤكد الاستبدال</label> "
                    "<button class=danger>⬆ استعادة نسخة</button></form></div>"
                    % (stats["users"], stats["tweets"], stats["media"], stats["dms"],
                       stats["lists"], stats["verified"], stats["banned"],
                       esc(p.get("q") or "", quote=True), csrf,
                       "".join(rows) or "<tr><td>لا حسابات مطابقة.</td></tr>",
                       csrf, esc(DB_PATH), esc(backup_info), csrf))
            with db() as c:
                esc = html.escape
                publish_due_scheduled(c)
                def chk(k, default=True):
                    return " checked" if cfg_bool(c, k, default) else ""
                day_ago = int(time.time()) - 86400
                week_ago = int(time.time()) - 7 * 86400
                extra_stats = [
                    ("تغريدة اليوم", c.execute(
                        "SELECT COUNT(*) FROM tweets WHERE created_at>=?",
                        (day_ago,)).fetchone()[0]),
                    ("تغريدة 7 أيام", c.execute(
                        "SELECT COUNT(*) FROM tweets WHERE created_at>=?",
                        (week_ago,)).fetchone()[0]),
                    ("لايك حقيقي", c.execute(
                        "SELECT COUNT(*) FROM favorites").fetchone()[0]),
                    ("متابعة حقيقية", c.execute(
                        "SELECT COUNT(*) FROM follows").fetchone()[0]),
                    ("جلسة نشطة", c.execute(
                        "SELECT COUNT(*) FROM sessions").fetchone()[0]),
                    ("مجدولة معلّقة", c.execute(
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
                    "<tr><td>@%s: %s<div class=muted>تُنشر %s</div></td><td>"
                    "<form class=inline method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=cancel_schedule>"
                    "<input type=hidden name=schedule_id value=%d>"
                    "<button class=danger>إلغاء</button></form></td></tr>"
                    % (esc(r["screen_name"]), esc(r["text"]), time.strftime(
                        "%Y-%m-%d %H:%M", time.localtime(r["publish_at"])),
                       csrf, r["id"]) for r in sched)
                logs = c.execute("SELECT * FROM admin_log ORDER BY id DESC LIMIT 30").fetchall()
                log_rows = "".join(
                    "<tr><td class=muted>%s</td><td>%s</td><td>%s</td></tr>"
                    % (time.strftime("%m-%d %H:%M", time.localtime(r["ts"])),
                       esc(r["action"]), esc(r["detail"])) for r in logs)
                inner += (
                    "<div class=card><h2>📊 إحصائيات أوسع</h2><div class=stats>%s</div>%s"
                    "<p><a class=btn href=/admin/tweets>🐦 إدارة التغريدات واللايكات</a></p></div>"
                    "<div class=card><h2>⚙️ إعدادات النشر العامة</h2>"
                    "<form method=post action=/admin/action>"
                    "<input type=hidden name=csrf value=%s>"
                    "<input type=hidden name=action value=save_settings>"
                    "اسم الخادم (يظهر في شاشة الخوادم بالتطبيق) "
                    "<input name=server_name value=\"%s\" size=40 maxlength=80 "
                    "placeholder='خادم تويتر المحلي'><br>"
                    "وصف الخادم <input name=server_description value=\"%s\" size=60 maxlength=300 "
                    "placeholder='خادم لتطبيق تويتر 5.75'><br>"
                    "<span class=muted>%s</span><br>"
                    "<label><input type=checkbox name=registration_open value=yes%s> التسجيل مفتوح</label><br>"
                    "<label><input type=checkbox name=posting_open value=yes%s> النشر مفتوح</label><br>"
                    "<label><input type=checkbox name=media_open value=yes%s> رفع الوسائط مفتوح</label><br>"
                    "<label><input type=checkbox name=maintenance_mode value=yes%s> وضع الصيانة (يمنع التسجيل والنشر والوسائط، القراءة والدخول يعملان)</label><br>"
                    "رسالة الصيانة <input name=maintenance_msg value=\"%s\" size=50><br>"
                    "حد طول التغريدة (0 = بلا حد خاص) "
                    "<input type=number name=max_tweet_len value=%d min=0 style='width:90px'><br>"
                    "كلمات محظورة عند النشر (سطر أو فاصلة بينها)<br>"
                    "<textarea name=banned_words rows=3 cols=50>%s</textarea><br>"
                    "<button>حفظ الإعدادات</button></form></div>"
                    "%s"
                    "<div class=card><h2>🧾 سجل إجراءات الأدمن</h2><table>%s</table></div>"
                    % ("".join("<div class=stat><b>%d</b>%s</div>" % (v, k)
                               for k, v in extra_stats),
                       ("<p class=muted>الأكثر لايكًا حقيقيًا: @%s «%s» (%d)</p>"
                        % (esc(top["screen_name"]), esc((top["text"] or "")[:80]), top["n"]))
                       if top and top["n"] else "",
                       csrf,
                       esc(get_setting(c, "server_name") or "", quote=True),
                       esc(get_setting(c, "server_description") or "", quote=True),
                       ("⚠️ متغيرا البيئة TW_SERVER_NAME/TW_SERVER_DESCRIPTION "
                        "مضبوطان في الاستضافة ويتقدمان على الحقلين أعلاه في "
                        "/server-info؛ عدّلهما من إعدادات الاستضافة."
                        if (os.environ.get("TW_SERVER_NAME") or "").strip()
                        or (os.environ.get("TW_SERVER_DESCRIPTION") or "").strip()
                        else "الاسم والوصف يظهران عبر /server-info في شاشة الخوادم "
                             "بالتطبيق. فارغ = الافتراضي، ومتغيرا البيئة "
                             "TW_SERVER_NAME/TW_SERVER_DESCRIPTION إن ضُبطا "
                             "يتقدمان على هذين الحقلين."),
                       chk("registration_open"), chk("posting_open"),
                       chk("media_open"), chk("maintenance_mode", False),
                       esc(get_setting(c, "maintenance_msg") or "", quote=True),
                       cfg_int(c, "max_tweet_len", 0),
                       esc(get_setting(c, "banned_words") or ""),
                       ("<div class=card><h2>⏰ تغريدات مجدولة معلّقة</h2>"
                        "<table>%s</table></div>" % sched_rows) if sched_rows else "",
                       log_rows or "<tr><td>لا إجراءات مسجلة بعد.</td></tr>"))
            return self.send_html(self.admin_page("لوحة الإدارة", inner))
        return self.send_html(self.admin_page("غير موجود",
            "<div class=card><h1>صفحة غير موجودة</h1><p><a href=/admin>لوحة الإدارة</a></p></div>"), 404)

    def client_ip(self):
        if HOSTED:
            xff = self.headers.get("X-Forwarded-For") or ""
            if xff:
                return xff.split(",")[0].strip()
        return self.client_address[0]
    def rate_limited(self, path):
        if not HOSTED:
            return False
        now = time.time()
        if path in ("/server-info", "/server-info.json"):
            # فحص شاشة الخوادم متكرر بطبيعته: حد سخي مستقل لا يستهلك
            # حصة بقية الطلبات ولا يُخنق بها (120/دقيقة لكل IP).
            limit, window, bucket = 120, 60, "server-info"
        elif path.startswith("/admin") or path in ("/auth/1/xauth_password.json", "/oauth/access_token"):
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
    def handle_req(self):
        parsed = urlparse(self.path)
        path = parsed.path.rstrip("/") or "/"
        self._status = 0
        try:
            if self.rate_limited(path):
                self.error(429, "Too many requests. Try again later.", 88)
                return
            p = self.params()
            if path == "/admin" or path.startswith("/admin/"):
                with LOCK:
                    self.admin_route(path, p)
            else:
                with LOCK, db() as c:
                    self.route(c, path, p)
                # v6: حدّث النسخة الاحتياطية بجانب السيرفر بعد كل تغيير
                if self.command in ("POST", "PUT", "DELETE") \
                        and 200 <= (self._status or 0) < 300 \
                        and path not in ("/scribe", "/1.1/scribe", "/i/anonymize",
                                         "/oauth2/token", "/1.1/guest/activate.json",
                                         "/1.1/contacts/upload_and_match.json") \
                        and "clientlogs" not in path:
                    schedule_backup()
        except BrokenPipeError:
            pass
        except Exception as e:
            sys.stderr.write("ERROR %s %s: %r\n" % (self.command, path, e))
            try:
                self.error(500, "local server error", 131)
            except Exception:
                pass
        finally:
            # تشخيص في Termux: صورة واحدة تكفي. المسار فقط بلا query
            # وبلا أي كلمة مرور/توكن (نوع المصادقة فقط).
            extra = ""
            try:
                if path.endswith("/timeline/home.json") or \
                        path.endswith("/timeline/user.json"):
                    extra = " (up=%s down=%s count=%s results=%s)" % (
                        p.get("up_cursor", "-"), p.get("down_cursor", "-"),
                        p.get("count", "-"), getattr(self, "_result_count", "-"))
            except Exception:
                pass
            print("[%s] %s %s -> %s (auth=%s)%s" % (
                time.strftime("%H:%M:%S"), self.command, path,
                self._status or "?", self._auth_kind(), extra), flush=True)

    def route(self, c, path, p):
        expire_bans(c)
        publish_due_scheduled(c)
        # تطبيع: إزالة .json و /1.1
        norm = path
        if norm.endswith(".json"):
            norm = norm[:-5]
        if norm.startswith("/1.1/"):
            norm = norm[4:]
        me, self._auth_diag, _oauth_token = self.auth_state(c, p)
        me_id = me["id"] if me else None
        # بوابة جلسة ميتة (v12): قبلها كان التوكن المجهول يمرّ في
        # القراءة كضيف 200 فارغ (خط/بروفايل بلا تغريدات) ولا ينكشف
        # إلا عند النشر 401، والعميل لا يسجّل الخروج لأن رمز خطأنا
        # كان 32 بينما bg.smali لا يخرج إلا عند 401+الرمز 89.
        # الآن: توكن OAuth حاضر لكنه غير معروف/ملغى/محظور = 401/89
        # صريح في كل مسار غير عام، فيخرج العميل لشاشة الدخول بدل
        # حالة «داخل لكن فارغ». المسارات العامة (دخول/تسجيل/ضيف/
        # مساعدة/قياس/صور) تبقى مفتوحة حتى يتم الدخول النظيف.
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
                                      "حسابك المحلي محظور من إدارة السيرفر.", 89)
                return self.error(401, "Invalid or expired token. Log in again "
                                  "with your local username and password.", 89)

        if path in ("/server-info", "/server-info.json"):
            # عام بلا دخول لشاشة الخوادم؛ قراءة فقط.
            if self.command not in ("GET", "HEAD"):
                return self.error(405, "Method not allowed", 32)
            return self.send_json(server_info_obj(c),
                                  headers={"Cache-Control": "no-store"})
        if path in ("/", "/health"):
            return self.send_bytes(
                ("<html dir=rtl lang=ar><meta charset=utf-8>"
                 "<h2>سيرفر تويتر المحلي " + SERVER_VERSION + " يعمل ✅</h2>"
                 "<p>افتح تطبيق تويتر المعدّل وسجّل الدخول بأي اسم مستخدم وكلمة مرور محلية "
                 "(لا تستخدم كلمة مرور حسابك الحقيقي).</p>"
                 "<p><a href=/admin>🛠 لوحة الإدارة (توثيق/حظر/نسخ احتياطي)</a></p></html>").encode("utf-8"),
                "text/html; charset=utf-8")

        if path.startswith("/local/"):
            # صفحات محلية لروابط المساعدة/الخصوصية/الشروط والمشاركة التي
            # كانت تفتح مواقع تويتر الميتة (local3 يوجّهها هنا).
            if path in ("/local/ads.html", "/local/ads.js", "/local/gen_204"):
                return self.send_bytes(b"<!doctype html><title>local</title>" if path.endswith(".html") else b"",
                                       "text/html; charset=utf-8" if path.endswith(".html")
                                       else "application/javascript; charset=utf-8")
            title, body = "تويتر المحلي", "هذا التطبيق يعمل بسيرفر محلي على جهازك فقط، ولا يتصل بسيرفرات تويتر/X."
            mloc = re.match(r"^/local/status/(\d+)$", path)
            if mloc:
                t = c.execute("SELECT * FROM tweets WHERE id=?", (int(mloc.group(1)),)).fetchone()
                if t:
                    au = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
                    title = "@%s" % (au["screen_name"] if au else "local")
                    body = t["text"] or "(وسائط)"
                else:
                    title, body = "غير موجودة", "هذه التغريدة غير موجودة على السيرفر المحلي."
            elif path == "/local/privacy":
                title, body = "الخصوصية", "حساباتك وتغريداتك ووسائطك محفوظة على هذا الجهاز فقط في سيرفر Termux المحلي، ولا تُرسل لأي جهة خارجية."
            elif path == "/local/tos":
                title, body = "الشروط", "نسخة محلية للتجربة الشخصية على جهازك. لا تستخدم كلمة مرور حسابك الحقيقي."
            elif path in ("/local/help", "/local/login-challenge",
                          "/local/login_challenge", "/local/verify-login"):
                title, body = "مساعدة الدخول المحلي", ("لا يوجد تحقق هوية في هذا السيرفر المحلي. ارجع لشاشة تسجيل الدخول وادخل باسم المستخدم أو الإيميل وكلمة المرور المحلية. إن نسيتها فعيّن واحدة جديدة من لوحة الإدارة http://127.0.0.1:8765/admin ثم ادخل بها من التطبيق.")
            return self.send_bytes(
                ("<html dir=rtl lang=ar><meta charset=utf-8><title>%s</title>"
                 "<h2>%s</h2><p>%s</p><p><a href=/admin>لوحة الإدارة</a></p></html>"
                 % (html.escape(title), html.escape(title), html.escape(body))).encode("utf-8"),
                "text/html; charset=utf-8")
        m = re.match(r"^/img/(avatar|banner)/(\d+)(?:_v\d+)?(?:_(?:normal|bigger|mini))?\.(?:png|jpg|jpeg|gif)(?:/.*)?$", path)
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
            if m.group(1) == "banner":
                return self.send_bytes(make_png(uid, 600, 200), "image/png")
            return self.send_bytes(make_png(uid), "image/png")
        m = re.match(r"^/media/(\d+)(?:\.(\w+))?(/thumb)?$", path)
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

        # ---- تسجيل الدخول: المسار الفعلي لهذا العميل ----
        # شاشة الدخول ترسل POST /auth/1/xauth_password.json بباراميترات
        # x_auth_identifier + x_auth_password، ومحلّل الرد (JsonLoginResponse)
        # يقرأ oauth_token: إن غاب/فرغ فسّر الرد كطلب تحقق هوية
        # (LoginResponse نوع 2) وفتح شاشة «توثيق هويتك»، ثم أرسل
        # login_verification_* إلى /oauth/access_token بلا اسم/كلمة مرور
        # فرفضه السيرفر 401 في حلقة. الرد الصحيح هنا يمنع ذلك كله.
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
                # تحدّي تحقق قديم من رد فارغ قبل v7: لا نصدر جلسة بمجرد
                # user_id/request_id. إن كان ما كتبه المستخدم في شاشة
                # التحقق هو كلمة مروره فعلًا نقبلها؛ وإلا رسالة واضحة
                # بالرجوع للدخول العادي بدل حلقة 401 صامتة.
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
            u, err = self.authenticate(c, ident, password)
            if err:
                return self.error(err[0], err[1], err[2])
            return self.send_json(self.login_response(c, u))

        # ---- مصادقة الضيف: بدونها تظهر "Failed to obtain any auth" في التسجيل ----
        # العميل: POST /oauth2/token (grant_type=client_credentials) ثم
        # POST /1.1/guest/activate.json بـ Bearer، فيحصل على guest_token.
        if norm == "/oauth2/token":
            return self.send_json({"token_type": "bearer",
                                   "access_token": "local-app-%s" % secrets.token_hex(16)})
        if norm == "/guest/activate":
            return self.send_json({"guest_token": str(1000000000000000000 + secrets.randbelow(899999999999999999))})

        # ---- التسجيل (إنشاء حساب) ----
        if norm in ("/i/users/email_available", "/users/email_available"):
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
            username = (p.get("username") or "").strip().lstrip("@")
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
                if not c.execute("SELECT 1 FROM users WHERE screen_name=? COLLATE NOCASE",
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
            # محليًا: أي رمز يُقبل (لا SMS حقيقي) حتى يكتمل تدفق الهاتف
            return self.send_json({"valid": True, "available": True,
                                   "normalized_phone_number": p.get("phone_number") or ""})
        if norm in ("/account/create", "/mobile_client_api/signup"):
            if not registration_open(c) or \
                    cfg_bool(c, "maintenance_mode", False):
                return self.send_json(
                    {"screen_name": "التسجيل مغلق مؤقتًا من إدارة السيرفر المحلي."}, 403)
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
                # صيغة 403 التي يعرضها العميل تحت كل حقل
                return self.send_json(errors, 403)
            u = self.create_local_user(c, screen, name, password, email=email, phone=phone)
            token, secret = self.issue_session(c, u)
            return self.send_json(user_obj(c, u, u["id"]), headers={
                "x-twitter-new-account-oauth-access-token": token,
                "x-twitter-new-account-oauth-secret": secret})
        if norm in ("/account/logout", "/oauth/invalidate_token"):
            auth = self.headers.get("Authorization") or ""
            m = re.search(r'oauth_token="([^"]+)"', auth)
            if m:
                c.execute("DELETE FROM sessions WHERE token=?", (m.group(1),))
            return self.send_json({})

        # ---- قياس/تسجيل: رد ناجح فارغ حتى لا يتصل خارجيًا ولا يعلّق ----
        if norm in ("/jot/t", "/scribe", "/clientlogs", "/ton/bucket/clientlogs") \
                or path.startswith("/crashlytics") or "clientlogs" in path \
                or norm.endswith("/promoted_content/log") or norm.endswith("/prompts/record_event"):
            return self.send_json({})

        # ---- الحساب ----
        if norm == "/account/verify_credentials":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            return self.send_json(user_obj(c, me, me_id))
        if norm == "/account/settings":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            if self.command == "POST":
                # العميل (aaw) يرسل كل الإعدادات دفعة واحدة، ومنها تغيير
                # اسم المستخدم نفسه (screen_name) والحماية. v7 كان يتجاهلها.
                def _b(v):
                    return 1 if str(v).lower() in ("true", "1", "yes") else 0
                new_sn = (p.get("screen_name") or "").strip().lstrip("@")
                if new_sn and new_sn.lower() != me["screen_name"].lower():
                    if not re.match(r"^[A-Za-z0-9_]{1,15}$", new_sn):
                        return self.error(403, "Username may only contain letters, numbers and underscores.", 195)
                    if c.execute("SELECT 1 FROM users WHERE screen_name=? COLLATE NOCASE AND id<>?",
                                 (new_sn, me_id)).fetchone():
                        return self.error(403, "This username is already taken on this local server.", 195)
                    c.execute("UPDATE users SET screen_name=? WHERE id=?", (new_sn, me_id))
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
                if p.get("trend_location_woeid"):
                    c.execute("UPDATE users SET trend_location_woeid=? WHERE id=?",
                              (safe_int(p["trend_location_woeid"], 1) or 1, me_id))
                if p.get("lang") or p.get("language"):
                    c.execute("UPDATE users SET language=? WHERE id=?",
                              ((p.get("lang") or p.get("language"))[:10], me_id))
                me = c.execute("SELECT * FROM users WHERE id=?", (me_id,)).fetchone()
            def _u(col, default=0):
                return me[col] if col in me.keys() and me[col] is not None else default
            return self.send_json({
                "screen_name": me["screen_name"], "language": _u("language", "ar") or "ar",
                "protected": bool(_u("protected")), "geo_enabled": bool(_u("geo_enabled")),
                "discoverable_by_email": bool(_u("discoverable_by_email")),
                "discoverable_by_mobile_phone": bool(_u("discoverable_by_mobile_phone")),
                "display_sensitive_media": bool(_u("display_sensitive_media", 1)),
                "email_follow_enabled": bool(_u("email_follow_enabled")),
                "allow_ads_personalization": bool(_u("allow_ads_personalization")),
                "sleep_time": {"enabled": bool(_u("sleep_time_enabled")),
                               "start_time": _u("start_sleep_time", "") or None,
                               "end_time": _u("end_sleep_time", "") or None},
                "time_zone": {"name": "Riyadh", "tzinfo_name": "Asia/Riyadh", "utc_offset": 10800},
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
            return self.send_json(user_obj(c, me, me_id))
        if norm == "/account/update_email":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            email = (p.get("email") or "").strip()
            if p.get("password") and me["pw_hash"] and not check_pw(p["password"], me["pw_hash"]):
                return self.error(403, "Current password is incorrect", 32)
            if email and not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", email):
                return self.error(403, "Please enter a valid email address.", 195)
            if email and c.execute("SELECT 1 FROM users WHERE email=? COLLATE NOCASE AND id<>? AND email<>''",
                                   (email, me_id)).fetchone():
                return self.error(403, "This email is already registered on this local server.", 195)
            if email:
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
                c.execute("UPDATE users SET pinned_tweet_id=0 WHERE id=?", (me_id,))
            elif t:
                c.execute("UPDATE users SET pinned_tweet_id=? WHERE id=?", (tid, me_id))
            else:
                return self.error(404, "No status found with that ID", 144)
            return self.send_json(tweet_obj(c, t, me_id) if t else user_obj(c, me, me_id))
        if norm in ("/account/update_profile_image", "/account/update_profile_banner"):
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            kind = "banner" if "banner" in norm else "avatar"
            # العميل (LegacyMediaUploader) يرسل جزء ملف multipart باسم
            # image للصورة و banner للغلاف؛ وقد يأتي base64 في نفس الحقل.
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
            with open(os.path.join(DATA_DIR, "%s_%d.img" % (kind, me_id)), "wb") as f:
                f.write(data)
            # رفع رقم الإصدار يكسر كاش العميل: رابط الصورة يتغير فتظهر فورًا
            c.execute("UPDATE users SET %s_ver=%s_ver+1 WHERE id=?" % (kind, kind), (me_id,))
            u = c.execute("SELECT * FROM users WHERE id=?", (me_id,)).fetchone()
            return self.send_json(user_obj(c, u, me_id))
        if norm == "/account/update_profile":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            # باراميترات هذا العميل: name, url, location(+location_place_id),
            # description, birthdate_* — نحفظ كل ما يصل، والإفراغ مسموح.
            if "name" in p and p["name"].strip():
                c.execute("UPDATE users SET name=? WHERE id=?", (p["name"].strip()[:50], me_id))
            if "description" in p:
                c.execute("UPDATE users SET description=? WHERE id=?",
                          (p["description"][:160], me_id))
            if "location" in p:
                c.execute("UPDATE users SET location=? WHERE id=?",
                          (p["location"][:30], me_id))
            birth = p.get("birthdate") or p.get("birth_date") or ""
            if not birth and p.get("birthdate_year"):
                birth = "%s-%s-%s" % (p.get("birthdate_year"), p.get("birthdate_month", ""),
                                       p.get("birthdate_day", ""))
            if birth:
                c.execute("UPDATE users SET birthdate=? WHERE id=?", (str(birth)[:20], me_id))
            if "url" in p:
                c.execute("UPDATE users SET url=? WHERE id=?", (p["url"].strip()[:100], me_id))
            u = c.execute("SELECT * FROM users WHERE id=?", (me_id,)).fetchone()
            return self.send_json(user_obj(c, u, me_id))
        if norm in ("/help/settings", "/mobile/settings/guest"):
            return self.send_json({
                "geo_enabled": False, "language": "ar",
                "sleep_time": {"enabled": False, "start_time": None, "end_time": None},
                "time_zone": {"name": "Riyadh", "tzinfo_name": "Asia/Riyadh", "utc_offset": 10800},
                "trend_location": [{"name": "Worldwide", "woeid": 1}],
                "allow_media_tagging": "all",
                # v14 «أصلي بالضبط»: لا تفعيل أي ميزة مخفية من عندنا.
                # أُزيل تفعيل v13 كله (18 مفتاحًا True + قيمتا تجربة):
                # hal_android_hearts_and_likes (القلوب؛ النجوم هي الأصلي)،
                # moments_enabled + android_moments_holdback_3670 (اللحظات)،
                # avatar_chooser_enabled + ip_android_avatar_picker_v1_3233
                # (منتقي الأفاتار)، screen_name_change_enabled،
                # enhanced_media_flow_swipe_photos_composer/gallery_enabled،
                # search_features_tap_ahead/reverse_bolding_enabled،
                # lollipop_transitions_enabled، video_compose_import_enabled،
                # dm_group_avatar_enabled، مفاتيح vit_* الخمسة،
                # home_timeline_restore_with_anchor،
                # typefaces_android_in_twitter_edit_text_enable.
                # الثلاثة الظاهرة (قلوب/لحظات/منتقي أفاتار) تُرسل False
                # صراحةً — وهي قيمتها الأصلية الافتراضية — حتى يزول أي
                # تفعيل محفوظ في كاش العميل من v13؛ وبقية المفاتيح
                # المزالة لا تُرسل أصلًا فيرجع العميل لافتراضيه الأصلي.
                # المتبقّي مطفأً فقط ما يتصل خارجيًا أو يكسر العمل محليًا:
                # - إعلانات/تجارة: ads_companion*، dynamic_video_ads_global،
                #   commerce_offers/order_history (لا خادم إعلانات/دفع محلي).
                # - قياس/تتبّع خارجي: app_event_track*، scribe_enabled،
                #   app_graph_enabled، tweet_analytics* (يفتح صفحة مساعدة/
                #   تحليلات خارجية بدل شاشة محلية عاملة).
                # - تحقق دخول خارجي يكسر الدخول المحلي (شاشة بيضاء):
                #   native_login_verification_enabled،
                #   login_verification_push_destination_enabled،
                #   login_challenge_enabled،
                #   two_factor_challenge_in_web_view_enabled،
                #   seamful_login_enabled.
                # - خارجي/كاسر محليًا: app_rating_prompt_enable (متجر خارجي)،
                #   geo_data_provider_enabled (مزوّد موقع خارجي)،
                #   wifi_only_mode (يمنع العمل على الشبكة المحلية/بيانات
                #   الجوال رغم أن السيرفر على نفس الهاتف)،
                #   readability_v2_enabled (قراءة عبر وكيل خارجي)،
                #   sync_blocked_users_enabled (مزامنة خارجية ميتة محليًا).
                # - custom_timelines_*: شاشاتها تطلب مسارات غير محفوظة
                #   محليًا فتظهر ميتة/فارغة؛ إطفاؤها يبقي الواجهة الأصلية.
                # لا يوجد مفتاح مزامنة جهات اتصال في config أصلًا.
                # v15: كل مفاتيح تفعيل local8/v13 False صراحةً
                # بأسمائها الحرفية (لا غيابًا)، وقيمتا التجربة
                # "unassigned" — مع مسح كاش التطبيق 4040013 وفرضه
                # الأصلي في xv لا يستطيع كاش قديم إحياء القلوب/
                # اللحظات أو أي ميزة مخفية.
                "config": dict(
                    {k: {"value": False} for k in (
                    "hal_android_hearts_and_likes", "moments_enabled",
                    "avatar_chooser_enabled", "screen_name_change_enabled",
                    "enhanced_media_flow_swipe_photos_composer_enabled",
                    "enhanced_media_flow_swipe_photos_gallery_enabled",
                    "search_features_tap_ahead_enabled",
                    "search_features_reverse_bolding_enabled",
                    "lollipop_transitions_enabled",
                    "video_compose_import_enabled",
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
                    ip_android_avatar_picker_v1_3233={"value": "unassigned"}),
                "reserved_usernames": []})
        if norm == "/help/configuration":
            return self.send_json({
                "characters_reserved_per_media": 23, "max_media_per_upload": 4,
                "non_username_paths": [], "photo_size_limit": 3145728,
                "photo_sizes": {k: {"h": v, "w": v, "resize": "fit"} for k, v in
                                [("thumb", 150), ("small", 340), ("medium", 600), ("large", 1024)]},
                "short_url_length": 23, "short_url_length_https": 23})
        if norm in ("/i/config", "/i/anonymize"):
            return self.send_json({})

        # ---- الخطوط الزمنية الغنية (هذا العميل) ----
        if norm in ("/search/universal", "/discover/universal"):
            # محلّلا هذين المسارين ينتظران modules/metadata لا خطًا غنيًا؛
            # الصيغة الغنية كانت تجعل نتائج البحث فارغة دائمًا.
            q = (p.get("q") or p.get("query") or "").strip()
            tweets = self.tweets_query(c, p, "AND text LIKE ? ESCAPE '\\'",
                                       (like_contains(q),)) if q \
                else self.tweets_query(c, p)
            modules = []
            for t in tweets:
                o = tweet_obj(c, t, me_id)
                if (o.get("user") or {}).get("id"):
                    modules.append({"status": {"data": o, "metadata": {}}})
            if norm == "/discover/universal":
                return self.send_json({"modules": modules, "metadata": {
                    "prev_cursor": "", "next_cursor": ""}})
            return self.send_json({"modules": modules, "metadata": {
                "cursor": "", "refresh_interval_in_sec": 300}})
        if norm == "/trends/timeline":
            return self.send_json({
                "data": [{"title": t, "query": t,
                          "metadata": {"id": "", "type": "trend"}}
                         for t, _n in local_trend_counts(c)],
                "metadata": {"personalized": False,
                             "location": {"name": "Worldwide", "woeid": 1}}})
        if norm in ("/timeline/home", "/timeline/user",
                    "/activity/about_me", "/activity/by_friends",
                    "/beta/timelines/timeline", "/timelines/custom"):
            if norm == "/timeline/user":
                target = self.find_user(c, p) or me
                tweets = self.tweets_query(c, p, "AND user_id=?",
                                           (target["id"],)) if target else []
            elif norm.startswith("/activity"):
                tweets = self.tweets_query(c, p, "AND text LIKE ? ESCAPE '\\'",
                                           (like_contains("@" + me["screen_name"]),)) if me else []
            else:
                tweets = self.tweets_query(c, p)
            self._result_count = len(tweets)
            return self.send_json(rich_timeline(
                c, tweets, me_id,
                up_cursor=max(0, safe_int(p.get("up_cursor"))),
                down_cursor=max(0, safe_int(p.get("down_cursor")))))
        if norm == "/activity/about_me/unread":
            return self.send_json({"unread_count": 0})

        # ---- الخطوط الكلاسيكية ----
        if norm in ("/statuses/home_timeline", "/statuses/mentions_timeline",
                    "/statuses/user_timeline", "/statuses/media_timeline",
                    "/statuses/retweets_of_me", "/favorites/list", "/lists/statuses"):
            if norm == "/statuses/mentions_timeline":
                tweets = self.tweets_query(c, p, "AND text LIKE ? ESCAPE '\\'",
                                           (like_contains("@" + me["screen_name"]),)) if me else []
            elif norm in ("/statuses/user_timeline", "/statuses/media_timeline"):
                target = self.find_user(c, p) or me
                extra = " AND media_ids<>''" if norm.endswith("media_timeline") else ""
                tweets = self.tweets_query(c, p, "AND user_id=?" + extra,
                                           (target["id"],)) if target else []
            elif norm == "/favorites/list":
                target = self.find_user(c, p) or me
                tweets = c.execute(
                    "SELECT t.* FROM tweets t JOIN favorites f ON f.tweet_id=t.id"
                    " JOIN users au ON au.id=t.user_id AND COALESCE(au.banned,0)=0"
                    " WHERE f.user_id=? ORDER BY t.id DESC LIMIT 100",
                    (target["id"],)).fetchall() if target else []
            elif norm == "/lists/statuses" and safe_int(p.get("list_id")):
                tweets = c.execute(
                    "SELECT t.* FROM tweets t JOIN list_members m ON m.user_id=t.user_id"
                    " JOIN users au ON au.id=t.user_id AND COALESCE(au.banned,0)=0"
                    " WHERE m.list_id=? ORDER BY t.id DESC LIMIT 100",
                    (safe_int(p["list_id"]),)).fetchall()
            else:
                tweets = self.tweets_query(c, p)
            return self.send_json([tweet_obj(c, t, me_id) for t in tweets])

        # ---- التغريدات ----
        if norm == "/statuses/update":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            text = (p.get("status") or "").strip()
            media_ids = []
            for x in re.findall(r"\d+", p.get("media_ids") or ""):
                _mr = media_row(c, x)
                # وسائطي المكتملة فقط (أو قديمة بلا مالك owner=0 من
                # ملف موجود)؛ لا إرفاق وسائط حساب آخر بمعرفها.
                if _mr is not None and _mr["finalized"] \
                        and (_mr["owner_id"] or 0) in (0, me_id):
                    media_ids.append(x)
            gate = posting_gate(c, text, media=bool(media_ids), me=me)
            if gate:
                return self.error(gate[0], gate[1], gate[2])
            if not text and not media_ids:
                return self.error(403, "Missing status text", 170)
            tid = next_id(c, "tweet", 700000000000000001)
            reply = safe_int(p.get("in_reply_to_status_id"))
            reply_t = c.execute("SELECT user_id FROM tweets WHERE id=?", (reply,)).fetchone() if reply else None
            quote = safe_int(p.get("quoted_status_id") or p.get("quote_status_id"))
            c.execute("INSERT INTO tweets(id,user_id,text,created_at,in_reply_to_status_id,"
                      "in_reply_to_user_id,media_ids,quoted_status_id)"
                      " VALUES(?,?,?,?,?,?,?,?)",
                      (tid, me_id, text[:1000], int(time.time()), reply,
                       reply_t[0] if reply_t else 0, ",".join(media_ids[:4]), quote))
            t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
            return self.send_json(tweet_obj(c, t, me_id))
        m = re.match(r"^/statuses/(destroy|retweet|unretweet)/(\d+)$", norm)
        if m or norm in ("/statuses/destroy", "/statuses/retweet"):
            tid = int(m.group(2)) if m else safe_int(p.get("id"))
            action = m.group(1) if m else norm.split("/")[-1]
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
            if not t:
                return self.error(404, "No status found with that ID", 144)
            if action == "destroy" and t["user_id"] != me_id:
                # كان يرد 200 بنجاح وهمي والتغريدة باقية
                return self.error(403, "You cannot delete another user's status", 179)
            if action != "destroy":
                au = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
                if au and is_banned(au):
                    return self.error(404, "No status found with that ID", 144)
            if action == "unretweet" and me:
                c.execute("DELETE FROM tweets WHERE user_id=? AND retweet_of=?", (me_id, tid))
            elif action == "destroy" and me and t["user_id"] == me_id:
                c.execute("DELETE FROM tweets WHERE id=?", (tid,))
                c.execute("DELETE FROM favorites WHERE tweet_id=?", (tid,))
            elif action == "retweet" and me:
                _existing_rt = c.execute(
                    "SELECT * FROM tweets WHERE user_id=? AND retweet_of=?",
                    (me_id, tid)).fetchone()
                if _existing_rt:
                    # ريتويت مكرر (نقر مزدوج/إعادة طلب) يرجع الموجود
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
            return self.send_json(tweet_obj(c, t, me_id))
        if norm == "/statuses/lookup":
            ids = [int(x) for x in re.findall(r"\d+", p.get("id") or "")]
            out = []
            for tid in ids:
                t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                if t:
                    au = c.execute("SELECT * FROM users WHERE id=?", (t["user_id"],)).fetchone()
                    if not (au and is_banned(au)):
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
            if norm.endswith("create"):
                c.execute("INSERT OR IGNORE INTO favorites(user_id,tweet_id) VALUES(?,?)", (me_id, tid))
            else:
                c.execute("DELETE FROM favorites WHERE user_id=? AND tweet_id=?", (me_id, tid))
            return self.send_json(tweet_obj(c, t, me_id))

        # ---- البحث والترندات ----
        if norm in ("/search/tweets", "/search"):
            q = (p.get("q") or p.get("query") or "").strip()
            tweets = self.tweets_query(c, p, "AND text LIKE ? ESCAPE '\\'", (like_contains(q),)) if q \
                else self.tweets_query(c, p)
            return self.send_json({
                "statuses": [tweet_obj(c, t, me_id) for t in tweets],
                "search_metadata": {"completed_in": 0.01, "max_id": tweets[0]["id"] if tweets else 0,
                                    "max_id_str": str(tweets[0]["id"]) if tweets else "0",
                                    "query": q, "count": len(tweets), "since_id": 0,
                                    "since_id_str": "0", "refresh_url": ""}})
        if norm == "/search/typeahead":
            q = (p.get("q") or "").lstrip("@").lower()
            if not q:
                # طلبات prefetch الدورية بلا نص: لا ترجع كل المستخدمين
                return self.send_json({"users": [], "topics": [],
                                       "hashtags": [], "oneclick": [],
                                       "events": [], "num_results": 0})
            limit = max(1, min(safe_int(p.get("count"), 10) or 10, 20))
            users = [user_obj(c, u, me_id) for u in c.execute("SELECT * FROM users").fetchall()
                     if not is_banned(u) and (q in u["screen_name"].lower() or q in u["name"].lower())][:limit]
            tag_names = [t for t, _n in local_trend_counts(c)
                         if q in t.lower().lstrip("#")][:limit]
            return self.send_json({"users": users,
                                   "topics": [{"topic": t} for t in tag_names],
                                   "hashtags": [{"hashtag": t} for t in tag_names],
                                   "oneclick": [],
                                   "events": [], "num_results": len(users)})
        if norm in ("/trends/place", "/trends/plus"):
            trends = [{"name": t, "url": "%s/search?q=%s" % (public_base(), _urlquote(t, safe="")),
                       "promoted_content": None, "query": t, "tweet_volume": None}
                      for t in local_trends(c)]
            if norm == "/trends/plus":
                # محلّل trends/plus في العميل (search/s) ليس محلّل خط زمني:
                # ينتظر {modules:[{"trend":{name,target:{query},...}}],
                # metadata:{timestamp,refresh_interval_millis,woeid}}.
                # الرد بصيغة الخط الغني كان يتركه بلا وحدات/بيانات وصفية
                # فتعلّق شاشة البحث/الاكتشاف عند الفتح.
                modules = []
                for i, (t, n) in enumerate(local_trend_counts(c)):
                    modules.append({"trend": {
                        "name": t, "description": "", "meta_description": "",
                        "id": 0, "rank": i + 1,
                        # context.tweet_count.count يقرأها العميل بلا فحص
                        "context": {
                            "trend_start_millis": int(time.time() * 1000),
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
                        "woeid": {"name": "Worldwide", "id": 1},
                    }})
            return self.send_json([{"trends": trends, "as_of": tw_date(int(time.time())),
                                    "created_at": tw_date(int(time.time())),
                                    "locations": [{"name": "Worldwide", "woeid": 1}]}])
        if norm in ("/trends/available", "/trends/closest"):
            loc = {"name": "Worldwide", "placeType": {"code": 19, "name": "Supername"},
                   "url": public_base(), "parentid": 0, "country": "",
                   "woeid": 1, "countryCode": None}
            return self.send_json([loc] if norm.endswith("available") else loc)

        # ---- المستخدمون والمتابعة ----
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
            return self.send_json([user_obj(c, u, me_id) for u in rows if not is_banned(u)])
        if norm in ("/friends/list", "/followers/list", "/friends/ids", "/followers/ids"):
            target = self.find_user(c, p) or me
            if not target:
                return self.send_json({"users": [], "next_cursor": 0, "next_cursor_str": "0",
                                       "previous_cursor": 0, "previous_cursor_str": "0"})
            if norm.startswith("/friends"):
                rows = c.execute("SELECT u.* FROM users u JOIN follows f ON f.followee_id=u.id"
                                 " WHERE f.follower_id=? AND COALESCE(u.banned,0)=0", (target["id"],)).fetchall()
            else:
                rows = c.execute("SELECT u.* FROM users u JOIN follows f ON f.follower_id=u.id"
                                 " WHERE f.followee_id=? AND COALESCE(u.banned,0)=0", (target["id"],)).fetchall()
            if norm.endswith("/ids"):
                return self.send_json({"ids": [u["id"] for u in rows],
                                       "next_cursor": 0, "next_cursor_str": "0",
                                       "previous_cursor": 0, "previous_cursor_str": "0"})
            return self.send_json({"users": [user_obj(c, u, me_id) for u in rows],
                                   "next_cursor": 0, "next_cursor_str": "0",
                                   "previous_cursor": 0, "previous_cursor_str": "0"})
        if norm in ("/friendships/create", "/friendships/destroy"):
            target = self.find_user(c, p)
            if not target or not me:
                return self.error(404, "User not found", 50)
            if norm.endswith("create"):
                c.execute("INSERT OR IGNORE INTO follows(follower_id,followee_id) VALUES(?,?)", (me_id, target["id"]))
            else:
                c.execute("DELETE FROM follows WHERE follower_id=? AND followee_id=?",
                          (me_id, target["id"]))
            return self.send_json(user_obj(c, target, me_id))
        if norm == "/friendships/show":
            target = self.find_user(c, p)
            # source_id/target_id صريحان في هذا العميل؛ وإلا أنا ← الهدف
            src = c.execute("SELECT * FROM users WHERE id=?",
                            (safe_int(p.get("source_id")),)).fetchone() if p.get("source_id") else me
            tgt = c.execute("SELECT * FROM users WHERE id=?",
                            (safe_int(p.get("target_id")),)).fetchone() if p.get("target_id") else target
            def _rel(a, b):
                if not a or not b:
                    return {"id": 0, "id_str": "0", "screen_name": "",
                            "following": False, "followed_by": False}
                f = c.execute("SELECT * FROM follows WHERE follower_id=? AND followee_id=?",
                              (a["id"], b["id"])).fetchone()
                return {"id": a["id"], "id_str": str(a["id"]),
                        "screen_name": a["screen_name"],
                        "following": f is not None,
                        "followed_by": c.execute(
                            "SELECT 1 FROM follows WHERE follower_id=? AND followee_id=?",
                            (b["id"], a["id"])).fetchone() is not None,
                        "can_dm": True,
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
            for uid in re.findall(r"\d+", p.get("user_id") or ""):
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
                            "id": u["id"], "id_str": str(u["id"]), "connections": conns})
            return self.send_json(out)
        if norm.startswith("/users/recommendations") or norm.startswith("/suggestions"):
            # اقترح فقط من لا يتابعهم بعد؛ إعادة نفس المتابَعين تجعل
            # الشاشة تحدّث بلا نهاية. فراغ = لا اقتراحات جديدة.
            rows = c.execute(
                "SELECT * FROM users WHERE COALESCE(banned,0)=0 AND id<>? AND id NOT IN"
                " (SELECT followee_id FROM follows WHERE follower_id=?)",
                (me_id or 0, me_id or 0)).fetchall()
            return self.send_json([user_obj(c, u, me_id) for u in rows])
        if norm == "/contacts/upload_and_match":
            # لا نخزّن جهات الاتصال إطلاقًا ولا نسجّلها؛ رد فارغ بصيغة
            # القوائم التي يقرأها المحلّل حتى يكمل العميل صفحاته وينتهي.
            return self.send_json({"users": [], "matches": [], "num_users": 0,
                                   "count": 0})
        if norm == "/prompts/suggest":
            return self.send_json({})

        # ---- القوائم والرسائل وغيرها ----
        if norm == "/lists/create":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            lid = next_id(c, "list", 5001)
            c.execute("INSERT INTO lists(id,owner_id,name,description,mode,created_at)"
                      " VALUES(?,?,?,?,?,?)",
                      (lid, me_id, (p.get("name") or "قائمتي")[:25],
                       (p.get("description") or "")[:100],
                       p.get("mode") or "public", int(time.time())))
            lst = c.execute("SELECT * FROM lists WHERE id=?", (lid,)).fetchone()
            return self.send_json(self.list_obj(c, lst, me_id))
        if norm in ("/lists/list", "/lists/ownerships", "/lists/memberships",
                    "/lists/subscriptions", "/memberships", "/ownerships", "/subscriptions"):
            target = self.find_user(c, p) or me
            if not target:
                rows = []
            elif norm.endswith("memberships"):
                rows = c.execute("SELECT l.* FROM lists l JOIN list_members m ON m.list_id=l.id"
                                 " WHERE m.user_id=?", (target["id"],)).fetchall()
            elif norm.endswith("subscriptions"):
                rows = c.execute("SELECT l.* FROM lists l JOIN list_subscribers m ON m.list_id=l.id"
                                 " WHERE m.user_id=?", (target["id"],)).fetchall()
            else:
                rows = c.execute("SELECT * FROM lists WHERE owner_id=?",
                                 (target["id"],)).fetchall()
            if norm == "/lists/list":
                return self.send_json([self.list_obj(c, r, me_id) for r in rows])
            return self.send_json({"lists": [self.list_obj(c, r, me_id) for r in rows],
                                   "next_cursor": 0, "next_cursor_str": "0",
                                   "previous_cursor": 0, "previous_cursor_str": "0"})
        if norm in ("/lists/update", "/lists/destroy", "/lists/show"):
            lid = safe_int(p.get("list_id"))
            lst = c.execute("SELECT * FROM lists WHERE id=?", (lid,)).fetchone()
            if not lst:
                return self.error(404, "List not found", 34)
            if norm == "/lists/destroy" and me and lst["owner_id"] == me_id:
                c.execute("DELETE FROM lists WHERE id=?", (lid,))
                c.execute("DELETE FROM list_members WHERE list_id=?", (lid,))
            if norm == "/lists/update" and me and lst["owner_id"] == me_id:
                if p.get("name"):
                    c.execute("UPDATE lists SET name=? WHERE id=?", (p["name"][:25], lid))
                if p.get("description") is not None:
                    c.execute("UPDATE lists SET description=? WHERE id=?",
                              (p["description"][:100], lid))
                lst = c.execute("SELECT * FROM lists WHERE id=?", (lid,)).fetchone()
            return self.send_json(self.list_obj(c, lst, me_id))
        if norm in ("/lists/members/create", "/lists/members/destroy",
                    "/lists/members/show", "/lists/members", "/lists/subscribers",
                    "/lists/subscribers/create", "/lists/subscribers/destroy",
                    "/lists/subscribers/show"):
            lid = safe_int(p.get("list_id"))
            target = self.find_user(c, p)
            table = "list_subscribers" if "/subscribers" in norm else "list_members"
            # اشتراك/إلغاء اشتراك: الفاعل أنا ما لم يُحدد مستخدم صراحة
            actor = target if (p.get("user_id") or p.get("screen_name")) else me
            if norm.endswith("/create") and actor and lid:
                c.execute("INSERT OR IGNORE INTO %s(list_id,user_id) VALUES(?,?)" % table, (lid, actor["id"]))
            if norm.endswith("/destroy") and actor and lid:
                c.execute("DELETE FROM %s WHERE list_id=? AND user_id=?" % table,
                          (lid, actor["id"]))
            if norm.endswith("/show"):
                return self.send_json(user_obj(c, target, me_id) if target else {})
            rows = c.execute("SELECT u.* FROM users u JOIN %s m ON m.user_id=u.id"
                             " WHERE m.list_id=?" % table, (lid,)).fetchall()
            return self.send_json({"users": [user_obj(c, u, me_id) for u in rows],
                                   "next_cursor": 0, "next_cursor_str": "0",
                                   "previous_cursor": 0, "previous_cursor_str": "0"})
        if norm in ("/direct_messages", "/direct_messages/sent"):
            if not me:
                return self.send_json([])
            col = "recipient_id" if norm == "/direct_messages" else "sender_id"
            rows = c.execute("SELECT * FROM dms WHERE %s=? ORDER BY id DESC LIMIT 100" % col,
                             (me_id,)).fetchall()
            return self.send_json([{"id": d["id"], "id_str": str(d["id"]),
                                    "text": d["text"], "created_at": tw_date(d["created_at"]),
                                    "sender_id": d["sender_id"], "recipient_id": d["recipient_id"],
                                    "sender": user_obj(c, c.execute(
                                        "SELECT * FROM users WHERE id=?", (d["sender_id"],)).fetchone(), me_id),
                                    "recipient": user_obj(c, c.execute(
                                        "SELECT * FROM users WHERE id=?", (d["recipient_id"],)).fetchone(), me_id)}
                                   for d in rows])
        if norm in ("/dm/new", "/direct_messages/new"):
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            text = (p.get("text") or "").strip()
            recipients = [safe_int(x) for x in re.findall(r"\d+", p.get("recipient_ids") or p.get("user_id") or "")]
            if not recipients and p.get("conversation_id"):
                ids = [safe_int(x) for x in re.findall(r"\d+", p["conversation_id"])]
                recipients = [i for i in ids if i != me_id][:1]
            if not recipients and p.get("screen_name"):
                t = self.find_user(c, p)
                recipients = [t["id"]] if t else []
            dm_media = []
            for x in re.findall(r"\d+", p.get("media_ids") or ""):
                _mr = media_row(c, x)
                if _mr is not None and _mr["finalized"] \
                        and (_mr["owner_id"] or 0) in (0, me_id):
                    dm_media.append(x)
            if (not text and not dm_media) or not recipients:
                return self.error(403, "Missing text or recipient", 32)
            rows = []
            for rid in recipients:
                ru = c.execute("SELECT * FROM users WHERE id=?", (rid,)).fetchone()
                if not ru or is_banned(ru):
                    continue
                did = next_id(c, "dm", 900000000000000001)
                c.execute("INSERT INTO dms(id,sender_id,recipient_id,text,created_at,media_ids)"
                          " VALUES(?,?,?,?,?,?)", (did, me_id, rid, text[:1000],
                                                   int(time.time()), ",".join(dm_media[:4])))
                rows.append(c.execute("SELECT * FROM dms WHERE id=?", (did,)).fetchone())
            return self.send_json(self.dm_payload(c, me_id, rows))
        if norm in ("/dm/user_inbox", "/dm/user_updates"):
            if not me:
                return self.send_json(self.dm_payload(c, None, []))
            rows = c.execute("SELECT d.* FROM dms d JOIN users su ON su.id=d.sender_id"
                             " AND COALESCE(su.banned,0)=0"
                             " WHERE d.sender_id=? OR d.recipient_id=?"
                             " ORDER BY d.id DESC LIMIT 100", (me_id, me_id)).fetchall()
            return self.send_json(self.dm_payload(c, me_id, rows))
        if norm == "/dm/conversation":
            if not me:
                return self.error(401, "Could not authenticate you", 89)
            ids = [safe_int(x) for x in re.findall(r"\d+", p.get("conversation_id") or "")]
            if len(ids) >= 2 and me_id not in ids:
                # المحادثة للمشاركين فقط؛ معرفات الحسابات متسلسلة
                # فمعرفتها لا تفتح رسائل غيرك (مهم على الاستضافة).
                return self.error(403, "Not a participant in this conversation", 32)
            if len(ids) >= 2:
                rows = c.execute(
                    "SELECT * FROM dms WHERE (sender_id=? AND recipient_id=?)"
                    " OR (sender_id=? AND recipient_id=?) ORDER BY id DESC LIMIT 100",
                    (ids[0], ids[1], ids[1], ids[0])).fetchall()
            elif me:
                rows = c.execute("SELECT * FROM dms WHERE sender_id=? OR recipient_id=?"
                                 " ORDER BY id DESC LIMIT 100", (me_id, me_id)).fetchall()
            else:
                rows = []
            return self.send_json(self.dm_payload(c, me_id, rows))
        if norm == "/dm/permissions":
            return self.send_json({"permissions": {}})
        if norm in ("/dm/conversation/delete", "/dm/destroy",
                    "/direct_messages/destroy"):
            if me:
                ids = [safe_int(x) for x in re.findall(r"\d+", p.get("conversation_id") or "")]
                other = [i for i in ids if i != me_id]
                if norm.endswith("/destroy") and safe_int(p.get("dm_id") or p.get("id")):
                    c.execute("DELETE FROM dms WHERE id=? AND (sender_id=? OR recipient_id=?)",
                              (safe_int(p.get("dm_id") or p.get("id")), me_id, me_id))
                elif other:
                    c.execute("DELETE FROM dms WHERE (sender_id=? AND recipient_id=?)"
                              " OR (sender_id=? AND recipient_id=?)",
                              (me_id, other[0], other[0], me_id))
            return self.send_json(self.dm_payload(c, me_id, []))
        if norm.startswith("/dm/") and any(k in norm for k in (
                "mark_read", "update_last_seen", "update_name", "add_participants",
                "enable_notifications", "disable_notifications")):
            # محليًا: لا حالة قراءة/مجموعات بعد؛ رد بصيغة DM صحيحة بدل {}
            rows = c.execute("SELECT * FROM dms WHERE sender_id=? OR recipient_id=?"
                             " ORDER BY id DESC LIMIT 100", (me_id, me_id)).fetchall() if me else []
            return self.send_json(self.dm_payload(c, me_id, rows))
        if norm.startswith("/dm/") or norm.startswith("/direct_messages"):
            return self.send_json(self.dm_payload(c, me_id, []))
        if norm in ("/media/upload", "/statuses/update_with_media"):
            # بروتوكول هذا العميل مجزّأ بالترويسات لا بالباراميترات:
            # X-SessionPhase: INIT|APPEND|FINALIZE + X-MediaId +
            # X-SegmentIndex + X-TotalBytes + X-Media-Type (للفيديو).
            # ويدعم أيضًا command=INIT/APPEND/FINALIZE والرفع البسيط.
            if not me:
                # كان الرفع مفتوحًا بلا دخول (يملأ مساحة الاستضافة)
                return self.error(401, "Could not authenticate you", 89)
            phase = (self.headers.get("X-SessionPhase")
                     or p.get("command") or "").upper()
            if phase in ("", "INIT"):
                gate = posting_gate(c, p.get("status") or "", media=True, me=me)
                if gate:
                    return self.error(gate[0], gate[1], gate[2])
            def finalize_media(mid):
                seg_dir = os.path.join(DATA_DIR, "media_%d.segs" % mid)
                data = b""
                if os.path.isdir(seg_dir):
                    for fn in sorted(os.listdir(seg_dir),
                                     key=lambda x: safe_int(x)):
                        with open(os.path.join(seg_dir, fn), "rb") as f:
                            data += f.read()
                if data:
                    typ, ctype, ext, w, h, dur = sniff_media(data)
                    with open(media_file_path(mid, ext), "wb") as f:
                        f.write(data)
                    c.execute("INSERT OR REPLACE INTO media(id,owner_id,type,content_type,ext,"
                              "size,w,h,duration_ms,created_at,finalized) VALUES(?,?,?,?,?,?,?,?,?,?,1)",
                              (mid, me_id or 0, typ, ctype, ext, len(data), w, h, dur,
                               int(time.time())))
                row = media_row(c, mid)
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
                return self.send_json({"media_id": mid, "media_id_string": str(mid),
                                       "expires_after_secs": 86400})
            if phase == "APPEND":
                mid = safe_int(self.headers.get("X-MediaId") or p.get("media_id"))
                _own = c.execute("SELECT owner_id FROM media WHERE id=?",
                                 (mid,)).fetchone()
                if _own is not None and (_own[0] or 0) not in (0, me_id):
                    return self.error(403, "Media belongs to another account", 32)
                seg = safe_int(self.headers.get("X-SegmentIndex")
                               or p.get("segment_index"))
                data = self._multipart_file("media") or self._multipart_file()
                if mid and data:
                    seg_dir = os.path.join(DATA_DIR, "media_%d.segs" % mid)
                    os.makedirs(seg_dir, exist_ok=True)
                    with open(os.path.join(seg_dir, "%06d" % seg), "wb") as f:
                        f.write(data)
                return self.send_json({})
            if phase in ("FINALIZE", "STATUS"):
                mid = safe_int(self.headers.get("X-MediaId") or p.get("media_id"))
                _own = c.execute("SELECT owner_id FROM media WHERE id=?",
                                 (mid,)).fetchone()
                if _own is not None and (_own[0] or 0) not in (0, me_id):
                    return self.error(403, "Media belongs to another account", 32)
                return self.send_json(finalize_media(mid))
            # رفع بسيط: جزء ملف media أو media_data base64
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
            if norm == "/statuses/update_with_media" and me and data:
                text = (p.get("status") or "").strip()
                tid = next_id(c, "tweet", 700000000000000001)
                c.execute("INSERT INTO tweets(id,user_id,text,created_at,media_ids)"
                          " VALUES(?,?,?,?,?)", (tid, me_id, text[:1000],
                                                 int(time.time()), str(mid)))
                t = c.execute("SELECT * FROM tweets WHERE id=?", (tid,)).fetchone()
                return self.send_json(tweet_obj(c, t, me_id))
            return self.send_json(resp)
        if norm in ("/blocks/create", "/blocks/destroy", "/mutes/users/create",
                    "/mutes/users/destroy", "/users/report_spam", "/statuses/report_spam"):
            target = self.find_user(c, p)
            if me and target:
                table = "blocks" if norm.startswith("/blocks") else "mutes"
                if norm.endswith("/create"):
                    c.execute("INSERT OR IGNORE INTO %s(user_id,target_id) VALUES(?,?)" % table,
                              (me_id, target["id"]))
                elif norm.endswith("/destroy"):
                    c.execute("DELETE FROM %s WHERE user_id=? AND target_id=?" % table,
                              (me_id, target["id"]))
            return self.send_json(user_obj(c, target, me_id) if target else {})
        if norm in ("/blocks/list", "/mutes/users/list", "/blocks/ids", "/mutes/users/ids"):
            table = "blocks" if norm.startswith("/blocks") else "mutes"
            rows = c.execute("SELECT u.* FROM users u JOIN %s b ON b.target_id=u.id"
                             " WHERE b.user_id=?" % table, (me_id,)).fetchall() if me else []
            if norm.endswith("/ids"):
                return self.send_json({"ids": [u["id"] for u in rows], "next_cursor": 0,
                                       "next_cursor_str": "0", "previous_cursor": 0,
                                       "previous_cursor_str": "0"})
            return self.send_json({"users": [user_obj(c, u, me_id) for u in rows],
                                   "next_cursor": 0, "next_cursor_str": "0",
                                   "previous_cursor": 0, "previous_cursor_str": "0"})
        if norm in ("/friendships/incoming", "/friendships/outgoing",
                    "/friendships/no_retweets/ids"):
            return self.send_json({"ids": [], "next_cursor": 0, "next_cursor_str": "0",
                                   "previous_cursor": 0, "previous_cursor_str": "0"})
        if norm in ("/friendships/update", "/friendships/accept", "/friendships/cancel"):
            target = self.find_user(c, p)
            if me and target and norm.endswith("/update"):
                if "retweets" in p:
                    c.execute("UPDATE follows SET want_retweets=? WHERE follower_id=? AND followee_id=?",
                              (1 if str(p["retweets"]).lower() in ("true", "1") else 0,
                               me_id, target["id"]))
                if "device" in p:
                    c.execute("UPDATE follows SET notifications=? WHERE follower_id=? AND followee_id=?",
                              (1 if str(p["device"]).lower() in ("true", "1") else 0,
                               me_id, target["id"]))
            return self.send_json(user_obj(c, target, me_id) if target else {})
        if norm in ("/friendships/create_all", "/friendships/destroy_all"):
            out = []
            for uid in re.findall(r"\d+", p.get("user_id") or ""):
                t = c.execute("SELECT * FROM users WHERE id=?", (safe_int(uid),)).fetchone()
                if me and t:
                    if norm.endswith("create_all"):
                        c.execute("INSERT OR IGNORE INTO follows(follower_id,followee_id) VALUES(?,?)", (me_id, t["id"]))
                    else:
                        c.execute("DELETE FROM follows WHERE follower_id=? AND followee_id=?",
                                  (me_id, t["id"]))
                    out.append(user_obj(c, t, me_id))
            return self.send_json(out)
        if norm in ("/users/extended_profile", "/business_profiles/show"):
            u = self.find_user(c, p) or me
            return self.send_json(user_obj(c, u, me_id) if u else {})
        if norm == "/users/email_phone_info":
            return self.send_json({"email": (me["email"] if me else "") or "",
                                   "phone_number": (me["phone"] if me else "") or ""})
        if norm == "/translations/show":
            t = c.execute("SELECT * FROM tweets WHERE id=?",
                          (safe_int(p.get("id")),)).fetchone()
            return self.send_json({"translation": t["text"] if t else "",
                                   "translated_text": t["text"] if t else ""})
        if norm.startswith("/moments/") or norm.startswith("/news/") \
                or norm in ("/interests", "/suggestions",
                            "/conversation/show", "/conversation/suggestions/show",
                            "/storystream/stories", "/stations/tweets"):
            return self.send_json(rich_timeline(c, self.tweets_query(c, p), me_id))
        if norm in ("/beta/timelines/list", "/timelines/custom/list"):
            return self.send_json({"timelines": []})
        if norm.startswith("/beta/timelines/") or norm.startswith("/timelines/"):
            return self.send_json(rich_timeline(c, self.tweets_query(c, p), me_id))
        if norm == "/saved_searches/create":
            sid = next_id(c, "saved_search", 3001)
            q = p.get("query") or ""
            if me:
                c.execute("INSERT INTO saved_searches(id,user_id,query,created_at)"
                          " VALUES(?,?,?,?)", (sid, me_id, q, int(time.time())))
            return self.send_json({"id": sid, "id_str": str(sid), "name": q, "query": q,
                                   "position": 0, "created_at": tw_date(int(time.time()))})
        if norm.startswith("/saved_searches/destroy"):
            sid = safe_int(p.get("id")) or safe_int(norm.rsplit("/", 1)[-1])
            row = c.execute("SELECT * FROM saved_searches WHERE id=?", (sid,)).fetchone()
            c.execute("DELETE FROM saved_searches WHERE id=?", (sid,))
            return self.send_json({"id": sid, "id_str": str(sid),
                                   "name": row["query"] if row else "",
                                   "query": row["query"] if row else "", "position": 0,
                                   "created_at": tw_date(int(time.time()))})
        if norm in ("/saved_searches/list",):
            rows = c.execute("SELECT * FROM saved_searches WHERE user_id=?",
                             (me_id,)).fetchall() if me else []
            return self.send_json([{"id": r["id"], "id_str": str(r["id"]),
                                    "name": r["query"], "query": r["query"], "position": 0,
                                    "created_at": tw_date(r["created_at"])} for r in rows])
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
                c.execute("INSERT OR REPLACE INTO settings(k,v) VALUES('graph_optout',?)",
                          (str(p.get("status") or "opted_out"),))
            val = get_setting(c, "graph_optout") or "opted_out"
            return self.send_json({"status": val, "opted_out": val != "opted_in"})
        if norm.startswith("/device/") or "/push_destinations/" in norm \
                or norm in ("/account/push_destinations/destroy",):
            # لا دفع خارجي محليًا؛ نجاح بصيغة يقرأها العميل دون تسجيل جهاز
            return self.send_json({"success": True, "status": "success"})
        if "login_challenge" in norm or norm.endswith("/login_verification/challenge"):
            return self.send_bytes(
                ("<html dir=rtl lang=ar><meta charset=utf-8><title>الدخول المحلي</title>"
                 "<h2>لا يوجد تحقق هوية محليًا</h2><p>ارجع لشاشة تسجيل الدخول وادخل "
                 "باسم المستخدم أو الإيميل وكلمة المرور المحلية. إن نسيتها فعيّن "
                 "واحدة جديدة من <a href=/admin>لوحة الإدارة</a>.</p></html>").encode("utf-8"),
                "text/html; charset=utf-8")
        if norm.startswith("/account/login_verification"):
            # التحقق بخطوتين معطّل محليًا (استرداد كلمة المرور من الإدارة)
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
            fav = c.execute("SELECT COUNT(*) FROM favorites WHERE tweet_id=?", (tid,)).fetchone()[0] \
                + (_t["admin_fav_base"] if _t and "admin_fav_base" in _t.keys() else 0)
            rt = c.execute("SELECT COUNT(*) FROM tweets WHERE retweet_of=?", (tid,)).fetchone()[0] \
                + (_t["admin_rt_base"] if _t and "admin_rt_base" in _t.keys() else 0)
            return self.send_json({"favorite_count": fav, "retweet_count": rt,
                                   "reply_count": c.execute(
                                       "SELECT COUNT(*) FROM tweets WHERE in_reply_to_status_id=?",
                                       (tid,)).fetchone()[0]})
        if norm in ("/media/tags/delete", "/media/metadata/create"):
            mid = safe_int(p.get("media_id"))
            if norm.endswith("metadata/create") and mid:
                c.execute("UPDATE media SET alt_text=? WHERE id=?",
                          ((p.get("alt_text") or "")[:420], mid))
            return self.send_json({"success": True, "media_id": mid,
                                   "media_id_string": str(mid)})
        if norm.startswith("/device/") or norm.startswith("/contacts/") \
                or norm.startswith("/blocks/") or norm.startswith("/mutes/") \
                or norm.startswith("/account/") or norm.startswith("/friendships/") \
                or norm.startswith("/lists/"):
            if norm.endswith("/list"):
                return self.send_json({"users": [], "next_cursor": 0, "next_cursor_str": "0",
                                       "previous_cursor": 0, "previous_cursor_str": "0"})
            return self.send_json(user_obj(c, me, me_id) if me else {})

        # ---- أي شيء آخر: سجّل وردّ بنجاح فارغ ----
        self.log_unknown(self.command, path, p)
        if norm.rsplit("/", 1)[-1] in ("list", "timeline", "ids"):
            return self.send_json([])
        return self.send_json({})


# ---- v16: نقطة دخول WSGI للاستضافة الدائمة (PythonAnywhere/alwaysdata) ----
_wsgi_ready = [False]
def application(environ, start_response):
    """WSGI: نفس Handler ونفس البيانات، بلا منفذ مخصص.
    اضبط في الاستضافة: TW_HOSTED=1 وTW_ADMIN_PASSWORD قوية و
    TW_PUBLIC_BASE_URL=https://username.pythonanywhere.com و
    TW_LOCAL_DATA_DIR لمجلد بيانات دائم داخل حسابك."""
    global HOSTED, PUBLIC_BASE, HOST_LABEL
    HOSTED = True
    host = environ.get("HTTP_HOST") or "localhost"
    PUBLIC_BASE = (os.environ.get("TW_PUBLIC_BASE_URL")
                   or ("https://" + host)).rstrip("/")
    HOST_LABEL = host
    if not _wsgi_ready[0]:
        init_db()
        _wsgi_ready[0] = True
    try:
        length = int(environ.get("CONTENT_LENGTH") or 0)
    except ValueError:
        length = 0
    body = environ["wsgi.input"].read(min(length, MAX_BODY)) if length > 0 else b""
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
                    help="مسح كلمة مرور لوحة الإدارة (تُحدَّد من جديد أول دخول /admin)")
    ap.add_argument("--backup-now", action="store_true",
                    help="إنشاء النسخة الاحتياطية بجانب السيرفر الآن ثم الخروج")
    args = ap.parse_args()
    HOST_LABEL = "127.0.0.1:%d" % args.port
    init_db()
    if args.reset_admin_password:
        with LOCK, db() as c:
            c.execute("DELETE FROM settings WHERE k='admin_pw_hash'")
        print("✅ مُسحت كلمة مرور الإدارة. شغّل السيرفر وافتح "
              "http://127.0.0.1:%d/admin لتحديد كلمة جديدة." % args.port)
        return
    if args.backup_now:
        with LOCK:
            path = write_backup_file()
        print("💾 النسخة الاحتياطية: %s" % (path or "فشلت"))
        return
    # نسخة فورية عند التشغيل: ترحيل بيانات المستخدم الحالية إلى ملف
    # واضح بجانب السيرفر من أول مرة يشغّل فيها v6.
    with LOCK:
        _bp = write_backup_file()
    try:
        srv = ThreadingHTTPServer((args.host, args.port), Handler)
    except OSError as e:
        # السبب الأشهر لبقاء خطأ التسجيل بعد التحديث: سيرفر قديم ما زال
        # يعمل ومربوطًا بالمنفذ، فيفشل الجديد بصمت ويكلّم التطبيقُ القديمَ
        # الذي لا يعرف oauth2/token فيرد {} بلا توكن.
        print("=" * 60)
        print("❌ تعذّر تشغيل السيرفر %s: المنفذ %d مستخدم أصلًا (%s)." %
              (SERVER_VERSION, args.port, e))
        print("غالبًا سيرفر قديم ما زال يعمل في Termux. أوقفه أولًا:")
        print("  pkill -f twitter_local_server.py")
        print("ثم أعد تشغيل هذا الملف، وتأكد أن البانر يقول server %s." % SERVER_VERSION)
        print("=" * 60, flush=True)
        sys.exit(1)
    print("=" * 60)
    print("سيرفر تويتر المحلي server %s يعمل على http://%s:%d" %
          (SERVER_VERSION, args.host, args.port))
    print("للتحقق من المتصفح: http://127.0.0.1:%d/health  (يجب أن يقول %s)" %
          (args.port, SERVER_VERSION))
    print("البيانات محفوظة في: %s" % DATA_DIR)
    print("💾 نسخة احتياطية تلقائية (كل شيء) بجانب السيرفر: %s" % (_bp or BACKUP_PATH))
    print("🛠 لوحة الإدارة بالمتصفح: http://127.0.0.1:%d/admin" % args.port)
    print("كل طلب من التطبيق سيظهر هنا سطرًا بسطر (بدون كلمات مرور/توكنات).")
    print("افتح تطبيق تويتر المعدّل: سجّل حسابًا جديدًا أو ادخل مباشرة بأي اسم/كلمة مرور محلية.")
    print("⚠️ لا تستخدم كلمة مرور حسابك الحقيقي. للإيقاف: Ctrl+C")
    print("=" * 60, flush=True)
    try:
        srv.serve_forever()
    except KeyboardInterrupt:
        print("\nتوقف السيرفر المحلي.")

if __name__ == "__main__":
    main()
