#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
أداة بناء تطبيق تويتر 5.75 المحلي — المطوّر xxxxxthefox

تأخذ نسخة APK تويتر أندرويد 5.75.0 الأصلية التي تملكها أنت، وتطبّق عليها
تعديلات مشروع «تويتر 5.75 المحلي» الخفية فقط، فيخرج التطبيق أصليًا بالضبط
(نجوم لا قلوب، لا لحظات، لا إعدادات مطوّر) لكنه يتصل بسيرفر Termux المحلي
على 127.0.0.1:8765 بدل خوادم تويتر.

هذا المستودع لا يحتوي تطبيق تويتر ولا كوده المفكوك ولا أصوله ولا أي مفتاح
توقيع. الأداة تحمل تعديلاتنا نحن فقط (قواعد تحويل ونصوص إدخال كتبناها)،
وتعمل على ملفك أنت، وتوقّع بمفتاح تولّده محليًا عندك.

المتطلبات:
  - Python 3.8+
  - Java (لتشغيل apktool وkeytool)
  - apktool 2.7+          https://apktool.org
  - zipalign + apksigner  (من Android SDK build-tools)

الاستخدام:
  python3 build_app.py /path/to/com.twitter.android-5.75.0.apk
  python3 build_app.py original.apk -o twitter-local.apk
  python3 build_app.py original.apk --unsigned      # إخراج دون توقيع صراحة

عند التوقيع: إن لم يوجد keystore يُولَّد محليًا (twitter-local.keystore
بجانب المخرجات) بكلمة مرور تختارها أو من متغير البيئة
TWITTER_LOCAL_KEYSTORE_PASSWORD. احفظه: التحديثات اللاحقة يجب أن توقَّع
بالمفتاح نفسه لتثبّت فوق النسخة الحالية دون حذف.
"""
import argparse
import getpass
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

LOCAL = "http://127.0.0.1:8765"
LOCAL_HOST = "127.0.0.1:8765"
SCHEME = "http"  # يصير https مع --host لاستضافة دائمة
def configure_base(base):
    """--host https://username.pythonanywhere.com : توجيه التطبيق
    لسيرفر الاستضافة الدائم بدل Termux المحلي. الافتراضي محلي."""
    global LOCAL, LOCAL_HOST, SCHEME
    from urllib.parse import urlparse
    u = urlparse(base if "://" in base else "https://" + base)
    if u.scheme not in ("http", "https") or not u.netloc or u.path not in ("", "/"):
        fail("--host يجب أن يكون أصلًا فقط مثل https://username.pythonanywhere.com")
    if "twitter.com" in u.netloc or "twimg.com" in u.netloc:
        fail("--host لا يمكن أن يكون نطاق تويتر الحقيقي")
    SCHEME, LOCAL_HOST = u.scheme, u.netloc
    LOCAL = "%s://%s" % (SCHEME, LOCAL_HOST)
DEFAULT_VERSION_CODE = 4040015

# مفاتيح تفعيل مخفية تُفرض مطفأة في الكود (قيم الأصلي) حتى لا يحييها
# كاش إعدادات قديم أو رد سيرفر. القلوب واللحظات في مقدمتها.
FORCE_OFF_KEYS = [
    "android_media_profile_tab_show_videos", "avatar_chooser_enabled",
    "custom_timelines_create_enabled", "custom_timelines_curate_enabled",
    "custom_timelines_destroy_enabled", "custom_timelines_follow_enabled",
    "custom_timelines_list_entry_point_enabled", "custom_timelines_update_enabled",
    "dm_group_avatar_enabled", "dm_rounded_ui_enabled",
    "enhanced_media_flow_swipe_photos_composer_enabled",
    "enhanced_media_flow_swipe_photos_gallery_enabled",
    "explore_timeline_middle_tab_enabled", "hal_android_hearts_and_likes",
    "home_timeline_restore_with_anchor", "lollipop_transitions_enabled",
    "moments_enabled", "readability_v2_enabled", "screen_name_change_enabled",
    "search_features_reverse_bolding_enabled", "search_features_tap_ahead_enabled",
    "sync_blocked_users_enabled", "tweet_analytics_enabled",
    "tweet_retry_on_network_failure_enabled",
    "typefaces_android_in_twitter_edit_text_enable", "video_compose_import_enabled",
    "wifi_only_mode", "commerce_discovery_vit_collections_enabled",
    "vit_notable_event_setting_enabled",
    "vit_notifications_redesign_for_non_verified_users_enabled",
    "vit_push_setting_followed_verified_for_non_verified_users_enabled",
    "vit_unlimited_notifications_non_verified_users_enabled",
    "vit_unlimited_profile_tweets_timeline_non_verified_users_enabled",
    "vit_verified_followers_for_non_verified_users_enabled",
]
# قيمتا تجربة تُفرضان "unassigned" كما الأصلي (بوّابتا اللحظات ومنتقي الأفاتار)
FORCE_UNASSIGNED_KEYS = ["android_moments_holdback_3670",
                         "ip_android_avatar_picker_v1_3233"]

# مفاتيح مدمجة تُطفأ في بيان الميزات: إعلانات/تجارة/قياس/تحقق دخول/موقع
MANIFEST_OFF_KEYS = [
    "ads_companion_ads_account_permissions_enabled", "ads_companion_enabled",
    "ads_companion_profile_button_enabled", "android_email_explore_enabled",
    "app_event_track_enabled", "app_event_track_production_server_enabled",
    "app_graph_enabled", "app_rating_prompt_enable", "commerce_offers_enabled",
    "commerce_order_history_enabled", "dynamic_video_ads_global",
    "dynamic_video_ads_prefetch_on_activity_timeline",
    "dynamic_video_ads_prefetch_on_discover_timeline",
    "dynamic_video_ads_prefetch_on_home_timeline",
    "dynamic_video_ads_prefetch_on_profile_timeline",
    "dynamic_video_ads_prefetch_on_search_timeline", "geo_data_provider_enabled",
    "geo_data_provider_google_play_services_enabled",
    "geotag_precise_location_switch_enabled", "login_challenge_enabled",
    "login_verification_push_destination_enabled", "native_login_verification_enabled",
    "poi_autotagging_location", "scribe_enabled", "seamful_login_enabled",
    "thrift_logging_crash_report_enabled", "tweet_analytics_allow_promotable_user",
    "tweet_analytics_with_quick_promote_enabled",
    "two_factor_challenge_in_web_view_enabled",
]

# موارد نصية تفتح صفحات محلية بدل مساراتها الخارجية (باسم المورد)
STRING_OVERRIDES = {
    "android_support_url": "/local/help", "app_download_url": "/health",
    "bouncer_help_url": "/local/help", "cookies_url": "/local/privacy",
    "dm_support_help": "/local/help", "dogfooders_crash_query_url": "/admin",
    "learn_more_about_being_blocked": "/local/help",
    "list_share_link": "/local/list/%1$s/%2$s",
    "login_verification_temp_pw_support_url": "/local/help",
    "login_verification_troubleshooting_url": "/local/help",
    "mobile_privacy_url": "/local/privacy", "mobile_tos_url": "/local/tos",
    "password_reset_url": "/local/help", "privacy_url": "/local/privacy",
    "report_flow_end_url": "/local/help", "report_flow_url": "/local/help",
    "suspended_support_url": "/local/help", "tos_url": "/local/tos",
    "tweet_analytics_url": "/local/help",
    "tweet_analytics_with_quick_promote_url": "/local/help",
    "tweet_url": "/local/status/%2$d", "twitter_abuse_help": "/local/help",
    "twitter_rules_url": "/local/tos", "url_app_graph_learn_more": "/local/help",
    "url_personalized_ads_learn_more": "/local/privacy",
    "verified_accounts_faqs": "/local/help",
}

# عناوين خاصة تُحوَّل لصفحات محلية بدل الاحتفاظ بمسارها
def url_overrides():
    return [
        (r'https://betas\.to/[^"\s]*', LOCAL + "/local/help"),
        (r'https://aka\.ms/[^"\s]*', LOCAL + "/local/help"),
        (r'https://googleads\.g\.doubleclick\.net/[^"\s]*\.html',
         LOCAL + "/local/ads.html"),
        (r'https://googleads\.g\.doubleclick\.net/[^"\s]*\.js',
         LOCAL + "/local/ads.js"),
        (r'//googleads\.g\.doubleclick\.net/[^"\s]*',
         "//" + LOCAL_HOST + "/local/ads.html"),
        (r'//pagead2\.googlesyndication\.com/[^"\s]*',
         "//" + LOCAL_HOST + "/local/gen_204"),
        (r'https?://(www|ssl)\.google-analytics\.com', LOCAL + "/ga"),
        (r'https://www\.googletagmanager\.com', LOCAL + "/gtm"),
        (r'https://e\.crashlytics\.com/spi/v2/events', LOCAL + "/crashlytics/events"),
        (r'https://settings\.crashlytics\.com/spi/v2/platforms/android/apps/%s/settings',
         LOCAL + "/crashlytics/settings/%s"),
        (r'https://analytics\.twitter\.com(?=["\'\s\]]|$)', LOCAL + "/analytics"),
        (r'https://fabric\.io', LOCAL),
        (r'https://api\.vineapp\.com', LOCAL),
        (r'https://csi\.gstatic\.com', LOCAL),
    ]
# مضيفات تُحوَّل كلها محليًا مع الاحتفاظ بالمسار
HOST_RE = re.compile(
    r"https?://(?:[A-Za-z0-9-]+\.)*(?:twitter\.com|twimg\.com)(?::\d+)?")
def bare_hosts():
    return [
        ('"graph.facebook.com"', '"' + LOCAL_HOST + '"'),
        ('"google-analytics.com"', '"' + LOCAL_HOST + '"'),
        ('"cards.twitter.com/cards/"', '"' + LOCAL_HOST + '/local/cards/"'),
        ('"macaw-nymizer.staging37.macaw-nymizer.service.smf1.twitter.com"',
         '"' + LOCAL_HOST + '"'),
    ]

# ---- نصوص إدخال كتبناها نحن (تُحقن في مواضع محددة من ملف المستخدم) ----

NP_D = '\n# local7: on Android 13+ (API 33) WRITE/READ_EXTERNAL_STORAGE no longer\n# exist for this app (manifest caps them at maxSdk 28/32), yet every\n# media gate in the 2015 client still asks for WRITE_EXTERNAL_STORAGE,\n# so checkSelfPermission always denied and the retarget screen pointed\n# at a permission that is not even listed in Settings. Translate the\n# legacy storage permissions to the granular media permissions the\n# internal MediaStore gallery actually needs. All permission flows\n# (check / rationale / request partition / group labels / result)\n# pass through this class, so translating here covers composer\n# gallery, GalleryActivity, profile photo, DM, save-image and backup\n# codes without touching each caller.\n.method private static d([Ljava/lang/String;)[Ljava/lang/String;\n    .locals 6\n\n    .prologue\n    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I\n\n    const/16 v1, 0x21\n\n    if-ge v0, v1, :cond_local7_translate\n\n    return-object p0\n\n    :cond_local7_translate\n    new-instance v0, Ljava/util/ArrayList;\n\n    invoke-direct {v0}, Ljava/util/ArrayList;-><init>()V\n\n    const/4 v1, 0x0\n\n    :goto_local7_loop\n    array-length v2, p0\n\n    if-ge v1, v2, :cond_local7_done\n\n    aget-object v2, p0, v1\n\n    const-string/jumbo v3, "android.permission.WRITE_EXTERNAL_STORAGE"\n\n    invoke-virtual {v3, v2}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n\n    move-result v3\n\n    if-nez v3, :cond_local7_media\n\n    const-string/jumbo v3, "android.permission.READ_EXTERNAL_STORAGE"\n\n    invoke-virtual {v3, v2}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n\n    move-result v3\n\n    if-eqz v3, :cond_local7_keep\n\n    :cond_local7_media\n    const-string/jumbo v3, "android.permission.READ_MEDIA_IMAGES"\n\n    invoke-virtual {v0, v3}, Ljava/util/ArrayList;->contains(Ljava/lang/Object;)Z\n\n    move-result v4\n\n    if-nez v4, :cond_local7_video\n\n    invoke-virtual {v0, v3}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z\n\n    :cond_local7_video\n    const-string/jumbo v3, "android.permission.READ_MEDIA_VIDEO"\n\n    invoke-virtual {v0, v3}, Ljava/util/ArrayList;->contains(Ljava/lang/Object;)Z\n\n    move-result v4\n\n    if-nez v4, :goto_local7_next\n\n    invoke-virtual {v0, v3}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z\n\n    goto :goto_local7_next\n\n    :cond_local7_keep\n    invoke-virtual {v0, v2}, Ljava/util/ArrayList;->add(Ljava/lang/Object;)Z\n\n    :goto_local7_next\n    add-int/lit8 v1, v1, 0x1\n\n    goto :goto_local7_loop\n\n    :cond_local7_done\n    array-length v1, p0\n\n    new-array v1, v1, [Ljava/lang/String;\n\n    invoke-virtual {v0, v1}, Ljava/util/ArrayList;->toArray([Ljava/lang/Object;)[Ljava/lang/Object;\n\n    move-result-object v0\n\n    check-cast v0, [Ljava/lang/String;\n\n    return-object v0\n.end method\n\n'

NP_RESULT = '    .locals 7\n\n    .prologue\n    # local7: a legacy storage query is satisfied on API 33+ only when\n    # both granular media permissions were granted in the result.\n    const/4 v0, 0x0\n\n    const/4 v1, 0x0\n\n    const/4 v2, 0x0\n\n    sget v3, Landroid/os/Build$VERSION;->SDK_INT:I\n\n    const/16 v4, 0x21\n\n    if-lt v3, v4, :goto_local7_result_loop\n\n    const-string/jumbo v3, "android.permission.WRITE_EXTERNAL_STORAGE"\n\n    invoke-virtual {v3, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n\n    move-result v3\n\n    if-nez v3, :cond_local7_legacy\n\n    const-string/jumbo v3, "android.permission.READ_EXTERNAL_STORAGE"\n\n    invoke-virtual {v3, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n\n    move-result v3\n\n    if-eqz v3, :goto_local7_result_loop\n\n    :cond_local7_legacy\n    const/4 v2, 0x1\n\n    :goto_local7_result_loop\n    array-length v3, p2\n\n    if-ge v0, v3, :cond_local7_result_done\n\n    aget-object v3, p2, v0\n\n    aget v4, p3, v0\n\n    if-nez v4, :goto_local7_result_next\n\n    invoke-virtual {p1, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n\n    move-result v4\n\n    if-eqz v4, :cond_local7_result_images\n\n    const/4 v1, 0x1\n\n    return v1\n\n    :cond_local7_result_images\n    const-string/jumbo v4, "android.permission.READ_MEDIA_IMAGES"\n\n    invoke-virtual {v4, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n\n    move-result v4\n\n    if-eqz v4, :cond_local7_result_video\n\n    or-int/lit8 v2, v2, 0x2\n\n    goto :goto_local7_result_next\n\n    :cond_local7_result_video\n    const-string/jumbo v4, "android.permission.READ_MEDIA_VIDEO"\n\n    invoke-virtual {v4, v3}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n\n    move-result v4\n\n    if-eqz v4, :goto_local7_result_next\n\n    or-int/lit8 v2, v2, 0x4\n\n    :goto_local7_result_next\n    add-int/lit8 v0, v0, 0x1\n\n    goto :goto_local7_result_loop\n\n    :cond_local7_result_done\n    const/4 v0, 0x7\n\n    if-ne v2, v0, :cond_local7_result_false\n\n    const/4 v1, 0x1\n\n    :cond_local7_result_false\n    return v1\n'

TA_BLOCK = '    # stock-original: one-time feature-switch cache wipe (4040013).\n    # Deletes cached fetched config files (feature_switches_<userId> in\n    # external/internal cache), fetch timestamps (feature_timestamp_*)\n    # and developer fs_override prefs, before FeatureSwitches init.\n    # Session, account and timeline cache are untouched.\n    :try_start_stock_fs\n    const-string/jumbo v0, "local_fix"\n\n    const/4 v1, 0x0\n\n    invoke-virtual {p1, v0, v1}, Landroid/content/Context;->getSharedPreferences(Ljava/lang/String;I)Landroid/content/SharedPreferences;\n\n    move-result-object v2\n\n    const-string/jumbo v0, "stock_fs_clean_4040013"\n\n    const/4 v1, 0x0\n\n    invoke-interface {v2, v0, v1}, Landroid/content/SharedPreferences;->getBoolean(Ljava/lang/String;Z)Z\n\n    move-result v0\n\n    if-nez v0, :cond_stock_fs_done\n\n    const/4 v0, 0x2\n\n    new-array v3, v0, [Ljava/io/File;\n\n    invoke-virtual {p1}, Landroid/content/Context;->getExternalCacheDir()Ljava/io/File;\n\n    move-result-object v0\n\n    const/4 v1, 0x0\n\n    aput-object v0, v3, v1\n\n    invoke-virtual {p1}, Landroid/content/Context;->getCacheDir()Ljava/io/File;\n\n    move-result-object v0\n\n    const/4 v1, 0x1\n\n    aput-object v0, v3, v1\n\n    const/4 v4, 0x0\n\n    :goto_stock_dir\n    array-length v0, v3\n\n    if-ge v4, v0, :cond_stock_dirs_done\n\n    aget-object v5, v3, v4\n\n    if-eqz v5, :cond_stock_next_dir\n\n    invoke-virtual {v5}, Ljava/io/File;->listFiles()[Ljava/io/File;\n\n    move-result-object v6\n\n    if-eqz v6, :cond_stock_next_dir\n\n    const/4 v7, 0x0\n\n    :goto_stock_file\n    array-length v0, v6\n\n    if-ge v7, v0, :cond_stock_next_dir\n\n    aget-object v8, v6, v7\n\n    invoke-virtual {v8}, Ljava/io/File;->getName()Ljava/lang/String;\n\n    move-result-object v0\n\n    const-string/jumbo v1, "feature_switches_"\n\n    invoke-virtual {v0, v1}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z\n\n    move-result v0\n\n    if-eqz v0, :cond_stock_next_file\n\n    invoke-virtual {v8}, Ljava/io/File;->delete()Z\n\n    :cond_stock_next_file\n    add-int/lit8 v7, v7, 0x1\n\n    goto :goto_stock_file\n\n    :cond_stock_next_dir\n    add-int/lit8 v4, v4, 0x1\n\n    goto :goto_stock_dir\n\n    :cond_stock_dirs_done\n    invoke-static {p1}, Landroid/preference/PreferenceManager;->getDefaultSharedPreferences(Landroid/content/Context;)Landroid/content/SharedPreferences;\n\n    move-result-object v3\n\n    invoke-interface {v3}, Landroid/content/SharedPreferences;->getAll()Ljava/util/Map;\n\n    move-result-object v4\n\n    invoke-interface {v4}, Ljava/util/Map;->keySet()Ljava/util/Set;\n\n    move-result-object v4\n\n    invoke-interface {v4}, Ljava/util/Set;->iterator()Ljava/util/Iterator;\n\n    move-result-object v4\n\n    invoke-interface {v3}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;\n\n    move-result-object v5\n\n    :goto_stock_pref\n    invoke-interface {v4}, Ljava/util/Iterator;->hasNext()Z\n\n    move-result v0\n\n    if-eqz v0, :cond_stock_pref_done\n\n    invoke-interface {v4}, Ljava/util/Iterator;->next()Ljava/lang/Object;\n\n    move-result-object v6\n\n    check-cast v6, Ljava/lang/String;\n\n    const-string/jumbo v1, "feature_timestamp_"\n\n    invoke-virtual {v6, v1}, Ljava/lang/String;->startsWith(Ljava/lang/String;)Z\n\n    move-result v0\n\n    if-eqz v0, :goto_stock_pref\n\n    invoke-interface {v5, v6}, Landroid/content/SharedPreferences$Editor;->remove(Ljava/lang/String;)Landroid/content/SharedPreferences$Editor;\n\n    move-result-object v5\n\n    goto :goto_stock_pref\n\n    :cond_stock_pref_done\n    invoke-interface {v5}, Landroid/content/SharedPreferences$Editor;->apply()V\n\n    const-string/jumbo v0, "fs_override"\n\n    const/4 v1, 0x0\n\n    invoke-virtual {p1, v0, v1}, Landroid/content/Context;->getSharedPreferences(Ljava/lang/String;I)Landroid/content/SharedPreferences;\n\n    move-result-object v0\n\n    invoke-interface {v0}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;\n\n    move-result-object v0\n\n    invoke-interface {v0}, Landroid/content/SharedPreferences$Editor;->clear()Landroid/content/SharedPreferences$Editor;\n\n    move-result-object v0\n\n    invoke-interface {v0}, Landroid/content/SharedPreferences$Editor;->apply()V\n\n    invoke-interface {v2}, Landroid/content/SharedPreferences;->edit()Landroid/content/SharedPreferences$Editor;\n\n    move-result-object v0\n\n    const-string/jumbo v1, "stock_fs_clean_4040013"\n\n    const/4 v3, 0x1\n\n    invoke-interface {v0, v1, v3}, Landroid/content/SharedPreferences$Editor;->putBoolean(Ljava/lang/String;Z)Landroid/content/SharedPreferences$Editor;\n\n    move-result-object v0\n\n    invoke-interface {v0}, Landroid/content/SharedPreferences$Editor;->apply()V\n\n    :cond_stock_fs_done\n    :try_end_stock_fs\n    .catch Ljava/lang/Exception; {:try_start_stock_fs .. :try_end_stock_fs} :catch_stock_fs\n\n    goto :goto_stock_fs_end\n\n    :catch_stock_fs\n    move-exception v0\n\n    :goto_stock_fs_end\n\n'

Z_CHECK = '    # local7: legacy storage is not required for camera on API 33+\n    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I\n\n    const/16 v1, 0x21\n\n    if-lt v0, v1, :cond_local7_check\n\n    const-string/jumbo v0, "android.permission.WRITE_EXTERNAL_STORAGE"\n\n    invoke-virtual {v0, p1}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z\n\n    move-result v0\n\n    if-eqz v0, :cond_local7_check\n\n    const/4 v0, 0x1\n\n    return v0\n\n    :cond_local7_check\n'

Z_ARRAY = '    # local7: camera capture needs no storage permission on API 33+\n    # (app-specific/MediaStore insert); asking for the legacy WRITE\n    # permission there could never be granted.\n    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I\n\n    const/16 v1, 0x21\n\n    if-lt v0, v1, :cond_local7_old\n\n    const/4 v0, 0x2\n\n    if-ne p0, v0, :cond_local7_photo\n\n    const/4 v0, 0x2\n\n    new-array v0, v0, [Ljava/lang/String;\n\n    const/4 v1, 0x0\n\n    const-string/jumbo v2, "android.permission.CAMERA"\n\n    aput-object v2, v0, v1\n\n    const/4 v1, 0x1\n\n    const-string/jumbo v2, "android.permission.RECORD_AUDIO"\n\n    aput-object v2, v0, v1\n\n    return-object v0\n\n    :cond_local7_photo\n    const/4 v0, 0x1\n\n    new-array v0, v0, [Ljava/lang/String;\n\n    const/4 v1, 0x0\n\n    const-string/jumbo v2, "android.permission.CAMERA"\n\n    aput-object v2, v0, v1\n\n    return-object v0\n\n    :cond_local7_old\n'

BE_BLOCK = '    # local7: take-photo for avatar/header needs CAMERA only on\n    # API 33+; legacy WRITE_EXTERNAL_STORAGE can never be granted\n    # there. Choosing an existing photo goes through the gallery\n    # gate, which np translates to READ_MEDIA_IMAGES/VIDEO.\n    sget v0, Landroid/os/Build$VERSION;->SDK_INT:I\n\n    const/16 v1, 0x21\n\n    if-lt v0, v1, :cond_local7_old\n\n    const/4 v0, 0x1\n\n    new-array v0, v0, [Ljava/lang/String;\n\n    const/4 v1, 0x0\n\n    const-string/jumbo v2, "android.permission.CAMERA"\n\n    aput-object v2, v0, v1\n\n    sput-object v0, Lcom/twitter/android/BaseEditProfileActivity;->n:[Ljava/lang/String;\n\n    return-void\n\n    :cond_local7_old\n'

Q_BLOCK = '    # local5: missing trends metadata must not NPE; use a default\n    if-nez p1, :cond_local5_meta\n\n    new-instance v0, Lcom/twitter/library/api/search/r;\n\n    const-wide/16 v1, 0x0\n\n    const-string/jumbo v3, "Worldwide"\n\n    const-wide/16 v4, 0x1\n\n    const/4 v6, 0x0\n\n    const-wide v7, 0x493e0\n\n    const/4 v9, 0x0\n\n    invoke-direct/range {v0 .. v9}, Lcom/twitter/library/api/search/r;-><init>(JLjava/lang/String;JLjava/lang/String;JZ)V\n\n    move-object p1, v0\n\n    :cond_local5_meta\n\n'


def fail(msg):
    print("خطأ: " + msg, file=sys.stderr)
    sys.exit(1)


def run(cmd, **kw):
    # لا تطبع كلمات المرور أبدًا (apksigner/keytool يأخذانها كوسائط)
    shown = []
    hide_next = False
    for c in cmd:
        s = str(c)
        if hide_next:
            shown.append("***"); hide_next = False
        elif s.startswith("pass:"):
            shown.append("pass:***")
        else:
            shown.append(s)
            if s in ("-storepass", "-keypass", "--ks-pass", "--key-pass"):
                hide_next = True
    print("+ " + " ".join(shown))
    r = subprocess.run([str(c) for c in cmd], **kw)
    if r.returncode != 0:
        fail("فشل الأمر أعلاه (رمز %d)" % r.returncode)
    return r


def find_tool(name, explicit=None, env=None, extra=()):
    if explicit:
        return explicit
    if env and os.environ.get(env):
        return os.environ[env]
    p = shutil.which(name)
    if p:
        return p
    for cand in extra:
        if Path(cand).exists():
            return cand
    return None


def replace_once(text, old, new, where):
    if old not in text:
        fail("لم أجد موضع التعديل في %s — هل هذا APK تويتر 5.75.0 الأصلي؟" % where)
    return text.replace(old, new, 1)


def patch_urls_in_text(text):
    for pat, repl in url_overrides():
        text = re.sub(pat, repl.replace("\\", "\\\\"), text)
    text = HOST_RE.sub(LOCAL, text)
    for old, new in bare_hosts():
        text = text.replace(old, new)
    return text


def guard_method(name, keys):
    out = [".method private static %s(Ljava/lang/String;)Z" % name,
           "    .locals 2", "",
           "    # stock-original guard: hidden-feature activations",
           "    # can never be revived by a cached/server config value.",
           "    if-eqz p0, :cond_stock_no", ""]
    for k in keys:
        out += ['    const-string/jumbo v0, "%s"' % k,
                "    invoke-virtual {v0, p0}, Ljava/lang/String;->equals(Ljava/lang/Object;)Z",
                "    move-result v0",
                "    if-nez v0, :cond_stock_yes", ""]
    out += ["    :cond_stock_no", "    const/4 v0, 0x0", "    return v0", "",
            "    :cond_stock_yes", "    const/4 v0, 0x1", "    return v0",
            ".end method", ""]
    return "\n".join(out) + "\n"


def insert_after_method_prologue(text, signature, block, where, locals_to=None):
    """يحقن block بعد .prologue داخل الدالة ذات التوقيع، ويرفع .locals إن طُلب."""
    i = text.find(signature)
    if i < 0:
        fail("لم أجد الدالة %s في %s" % (signature, where))
    j = text.find(".prologue", i)
    if j < 0:
        fail("لا .prologue في %s (%s)" % (signature, where))
    if locals_to:
        m = re.search(r"\.locals (\d+)", text[i:j])
        if m and int(m.group(1)) < locals_to:
            text = text[:i + m.start()] + ".locals %d" % locals_to + text[i + m.end():]
            j = text.find(".prologue", i)
    k = text.index("\n", j) + 1
    return text[:k] + block + text[k:]


# شاشة اختيار الخوادم (كودنا نحن، مكتوب لهذا المشروع): فئات smali مضمّنة
# مضغوطة حتى تنتج الأداة نفس نسخة 4040015 من APK المستخدم دون مترجم جافا.
FOX_SERVERS_SMALI_B85 = (
    "ABzY8pL;E90{`uO`*YJsy6C^+V)!B4LlSkjo|$v0;t^)N%K!z;?A;l*DA|$|9~|4qvP0M{{`cE0sU`JOt(W6Km>NQCsUKf|{k<Rm"
    "dGK;|^FH2O$D8CNxe6Ea2WO)PC(}ikB%}3ivY1atv-vVyj9yJwSEsYp&1sT7eOkWw^T*{$vRlWS(X0Onufx+txV$)hGx?u*x=p`Y"
    "?KabR^szb>dG6zbk4y63PorcTZqte4MU>z-(tnKBoB4IPjmvMzGM+wv{^s}BA3lBf=iBqM%5?9yoB8tM=h6Sg^Wc@9Y`@I6+jw&l"
    "E~CwA9-V}{?d8d0bunLN)6zMzEizNQdh`70t546KzE@6gx!tbMPEP^!PAvQ%IP*Q%VaJuN{q4K+m+w_$V$godL0h}Rcjv#1-+y@b"
    "&riR<d!<`rf)}|7znommx0k!g4i7(FEw}M<dqNKLhWy!H#^g|Qa2-1*o^!ldO~b`;wwTkaaK5Bxe)2!bYN^}j^=g5CF5=N7Ok&B("
    "=z&M`4MvX9RlL1ir6->Kiw=WVnQS+^>2|dl{r7Y+U(UBrjvoE-aXG?&PB!tyJi&`iMu3c#eukfkN6^oHOJ6@u(kVyR)?@vNkvEd{"
    "ZhO2+F*bcchwR5sG@B!XZQ|{2vpl}WXoq(eFQa^)DcJIjQn)cYHQgt&vft**>(%G@I0xo`*4DSjk{fvZq%v@W6*727wtVzRwrBlP"
    "ZIA=_BJLf)#c;Jyrf9W@!%a5Jv(;`Hy~iKNN3U`cahl(a)92*p&Gu)>LD(F^SvGSL*YnMGhwo>86sm!bpI~S_52u&$i}{8^b-p@%"
    "iEmD^$*a|Me7uR1-C|qaDKlTbum4=9(`i8(#fx|wf7rx$!_0goR?s~;*{^5Y&DT$OhRybq*Ls)dHyCc1WF69Oi_KxA`4s1SpN8A%"
    "Ww^k*s_uJqa#DHp+vtow_Gv~Jcd^>8MrY*jPoP*a^IWmN_+}cfxAWDqvNsC!9K_{7<hSK&%|GW0hXa5VO6=jRH}Ndq#LH=X`nLGz"
    "Z{ae$h&S0uy@+QahW`7@a1%%6Gl}MY2;T@V>&|yAz#w2YGRI?XW+9dw6o@9ycKjrc=G!BKg*`mS53V+5_?NE_Sl!o$0sVBbptoR$"
    "dFAPE;o1yLs(IO=j-PyvzrK&R%pCalzUCl99Y2}l??VhgW|ndOq1jX!szb+g;$rmUCzoOJ8e`zmqdz4xjjjtGG@l*E|NC$J!DD<Q"
    "SNICsj`>C_^DWcKWWuc)dx}M1!Z-bVJPng=x)3#6qi6<XQVb+g%q$Ku=ZimW=T|Yl=U3}br3k|lXEN6{{3e_5_(@7Rl7C>a@JRex"
    "0aaLm>N5U!x}+Sc<z6LgPCnsLHk)}Amy4xag}1Qw6eG&D+a=AWdy(S@5nHZ-(M6}!<@m`aChL$bv^kBUKts%WZGjCzhkwIn-f+}A"
    "Y`8njgRkb<HDs8o?d!NI01R8T{VHFz0|{fbLw-jN&u8sG%4m6VLq?KwR^T?5-g91CD{WLHNa1V(=2ERKikL_$tTXRIP(4>9NCrqJ"
    "wlNDmezL&pBmYc}9{pu3q6sV<Lgt#4yMer_2J^**n@#xjco8ozwwI}9P>z`rlT$mTn$`_>kdtDfi#UDaS~6Ey)jHtgbUoL?N)$4D"
    "g#eXcnkO$(ZELmps^UI~r!|N!4EQRE7WOF70`28P%-sXb-Gjn$I#mP%64}#l0K04pBDDY$Ew%936;G-w22+_B9*JT&c~B;YLj_uv"
    "Bc*s0MTAbCF6LW5L$(wpfn@RtKcLSq1zL5Ks=#77rGi0QEj}i+UM<i|xRgl15W5;+2O9N5i_(kL#cG#|!&()bna#1<&elTtXJ-bY"
    "sb~#4S~BR^u<fphUbhbw?Lc%gjybS4z68^k={Al&5ugi#F|+iHU96i*bNJ}91C$7Ky@+_joPkteV-XOwB`HxnU6ARHldsF^<z}^<"
    "|2vLG#NgP@u$G-`=6|R&6qZn1lKma0<W11qk*yMpSR4Y6Wmb4b5P^&!BFa@6W5}4F)+{EmvIyui?%BSA9ObSRH%Fq))!5M$cTEWt"
    "g^8rmB~ubt6PUOP>6>T+?BSE|Du-W{H$s+kQ%#~dHD9ha#0B?nxx(0KqpW=~REg=9%p<aHZ?I<ty|{s7%2->0%-qV0t4I*Fz|2h4"
    "vKWh$%J_-`j@;bLt5(7mild<f#JgB{5zO(FJki7zs?oJr$_Ipx5v!S%hv^vDq{HbH3u4>k^lA1F#vE-T)2Ie$a4&%4Ylyk|a`VrU"
    "XJ0>jT}!X;U&?{BW<;A`Zy?i~oyV0Yi_>u>dh?9YoADFm-P|xVlj_YL85{raaw~CF_XM~Vr{Cz>ufTAXoIcyl7tzB%&fmQszj=*;"
    "_x{D-KaF31I2-fC!qpKAhb0y+V?v5qNC0<q9i;f{R#fvvwlwlhZa?w)ZHN{XN;nxQ#Wz3_IZF-570pb9`Sa&DYb;#Nw~Mdk-CV|B"
    "j??4Dx07HczKefV5bQZw#m`dt2>{K~idVv_^BbhvEtv)>Ez3FB@MElrHd{%0AAU>eo#Y;fE3Yy(EC>)u<TQI-dohI5as+4vBCt5a"
    "J+pN$-<EdcDP0KIeRHcmev-X-B+e^YN<+7Tux(f3U=Nt(JzK4??z_b6`ta^|CZ>gcquek7hyP76TKvEGp+vGvg<;I+ZaC83a1b(A"
    "95Gj%h%+o0JV87_foKMzVi0cz5}+C|mQ|l4tiFV>BG!;gp5c8?`QV<!QajObAupGpff+Yq=*f}#`qvHh90P0;PCx%#rQW~de=qPf"
    "wM_Wsj(DoHsO+h=hHKAYulW=yy?K`oE%(u}t_i4>K_{$h0y2CB$y^gWgZ6B}HG$+v=W(tHTg6X3SLVN|ESq!ba6*hZ>fraW`VnCX"
    "^(mGSKj5*JW=hx}jT}I>)71e4JkQVpBtTi^04gOb#@I_FBv)nZo$;#*gjK~x8i+kpt;&a@Y%RBeR*(2gJo!8)BJ=9=oDK6BV-gl("
    "O}k={lRn%;hW1fa-m}`tdyZb-vlx_d7;fNCMS;&w&&=TjJ}Z-DGobrC)%V4l<%G39G&a_bM0OFeh9O0)h^CD-VFg6HA|Ngn*$E|5"
    "$<S#e7`h^^{1Gm8aY6H?0#dFmXauAjzSqtz3Wfr9dIGRuGr<sKkL&lH(ptD5!I19Ezg6VS45o`+aw)~g6k<Azlwyx0^5b@~ClHk|"
    "abw*1DDeXfjUNn2^|i8&!wT3wBkTAwS;yz4?!e;tosVkb9V-j)je=(ttc)XymEh)bt^D#Me)+J<gY~zm#d6rQ&^oz&n>~w(oV{r`"
    "Bgmcp)F>pzk5sZpAo4>$HkCd85l`N4R~rnUI>DpzWD`G_{(zY2v&aK{IxoU)D4q@7r{Zj4=4=9|dNzS8Ih#PZCoX?B^pl#i2|VT5"
    "cx^p)jhzfN=4V%JeLhk7k^uE3)jQdE&y26g0^lM!T%WnyW{k3kF~mQwj=FhV+@Rr{nJxF|(YQ9MD77z?QANlMBA&%KsZdjptX{3Y"
    "5UYSH5k$>XIfU_mQq(;=J=H|CA|hQXmPfn<;e5%Mqn=-qh>!o>5znH^DCNiz)O}n@p;BS7SMi8emYs)v6?S#RVTK1a`}2B?dUbf5"
    "kt|8N2zSqm$l-#F(3puy<5Hn+1D4()z|!Mk>B<n+AqczvikZSPTz>s>8E;~e30QOGoT09qunT7<zi8>Y!^M~IYZ74&ezJ_WdtS3T"
    "sMC%l5`e>5hCIfeY)7R|G0(-KbVOmrsqv&@jo~u>uF*HmOOnJt^J`KL60X-+tS}N5_~mMufov^u?laU{>O@NQI<~7kM5V2aP{9@9"
    ">UvdNab{I{kp6ZcnB(4K&fYO6LlU1!0`Zstmg2WcBBQ0n8%$46e}DH%jVug&>C*+4$Q=UAa#b<*NHQu`7T<30My9JpYbfnOtQC$#"
    "=Y#=@>6`jc9p0<}wE3&7)!YY6OqCDnWM4+8Wm$D;l&Gr8IuN-1fuMFxdJ)oR{AtuoVv3u;u99t24Ty6AQ{$ANDga+COggRfMvsS<"
    "N9PK{Dl;NZlRP-k=MkGxrGv2H`Z_3%JlF!I7WS7$9&~zE1w6rI;WG|Gda4DaC%#61{8!7B;|tw(-I@hvfDWu-a4^|TQr9XBqiB-_"
    "Hu&1j`?{msO)@|pjmO>ainRkzd?wG#*DTNK|7;4J3V1UZdt}pKC_>Trkb;2^shVBIBPt^XO@qNmCkuSw%|ws0M-B{HtuFI?8O1km"
    "W=CU#rCh{{rQ{&7r3))H(!mzC*j5)70|k2#7R(rQV!+*lboH((7Sdz=a2#53M(5P(OrxP0yN4nKGSCflV>E<<^!w>j@CdRH>@)@&"
    "N(c7oxB%z|{xZM1V3)^@jyjAUuIDFGC~|YyUFMi1C-u8<OlQb3P4uSFdMkhliw+)FZy5BXanZhjCHX8mj^Xzt1Ovd!bpVtLX0A)A"
    "?*Y)lPyj$zOF?=W_Nty&!6RLbzt`2M*{45<v7k<<>P>3#c@F89I4BDss9+|0BP%b7A$Y-K8ow{Cxdi0buW}bE7ah7L3L>yrUm5fo"
    "nlDzHtxBrk157HUCk0`dg66S#40*QA4F9Pz-8hSCtGENDkS_<L^Fr1gi1uK;kR}ivOH`+lmLW+pM@IWu*?2^whw}GqKDf_9?0(}t"
    "m?|{;vIE7wz+}RZc41=ymu+bC(diZoQ@VefeJhZ1h&BwOA%CFjan!Yc4#$|Q@;LXh777WMLxe2V6oon}t~6-YN$fT+vD;<NYov&y"
    "btc*>Q)Uo)-i~?N%BgLYpKmZmZj117QustYEYbiz3_%wd3Cl~}NONM&;5f|~Q2_NnR7iEnu)IKrU52#a`4Cs%Z0fN&R2VmKkuD%^"
    "doUjon_}rj+Q2t1$<m7y?gLhsTB{_Sida)cjo3sY3s~;u&Db$!MrMEZg7}QntoXG?G6X`%E1*6YWh@_k6{uz~ired@)Qi5Dk8LYM"
    "`SgV`Kz(5hW%ayUEQ}!{uF*+s;xC)|mc~y~$^Q}WOXXnAsXjD|r+Kkzp=v`Jmt9S=lH`SUEmtIu*dJV2j^&m_J{;X)=uBMe2rgB&"
    "wt6-vW79HDrgc+J52AXfi?oZddOBWp2~H@}>s^jCIgYG2n&R>#n%k2P=gQO{*h2k*UCm=~@76IWH@qSOJ{?Y`89leNQcZ!uUM*+v"
    "5X$MoTfUG!=O1+#!HH&2E3OV7OSJz`HHPKceX~3?s7at%+*`X;0;?5zRXn*3@0311dcUO4Y6i>h1jSPF4QB6+V(RoNio+N>U8bNZ"
    "{q6ql-rwE(ySv}J%f@XYZGj9nY!flrptd0y5Nc7-AY65BZo&PfIft%gV(xJm*O~9hl5$(>-AQ;I|BeYkP5?B8j8~hBQ_`#I^l$Iq"
    "ynagJMNCQ=Bj>&hZ}&31q|KOUDiZYY)NCL*r}pMea9{D)yy7o%+vX3GTNve~gPyZBrUbkn3wMsUr`lq&f_3n<BRdq@JkUCm<=&XW"
    "lIy%71H-$tl?>R71E!7v7o9H}$Zf#0thx#YisHPL3CvJBrB>%lylkU;F1z^*DP!t!Xu5wOsV;5tlu=$@q!34}Z;BU`-ghV|imfgW"
    "y$r8njaev<PgrY~fyt;IutiN1-M;DCWh-50yl1n}FLYfnfqg90WexUFYy=|NLlh^|%{;|)gT27v_R>>1R^Z9p*FFy`p`aV^j7p~g"
    "*3;~(x@OQKj^@oH84|HGkvkvB1R8+|1iW9+Ys3N%LJ&2U`y}M#uYZ{|XE1EFwdaEIpg=G^#imEEAlOoBN#$STtV#f6L0s!*i>Y6T"
    "FfFvSv14iXykEoQvf6b}9W};0u9*~Q>%`>Of2y+(NH=L-cI6^2ikjuQ*?gTJ2sJDcDwnWYZ%e{UOf)*)Vo+eEh@%y1#XwncO@}XG"
    "3YlOF7%0oN=-F*yZIiPnyldsPZD^>mReiPWJ+@pBO0^fQEpz`$5oqVwhT(MF)sPjhFwd3ciqcGtFoDUGMbkE`4x>oBU^<njto%_U"
    "f1<oBWlLP^eD1muLQ-K)k_F29rvdbJbr)#H)-CK7Db9_*dQM&n6xCkA;k2(7cKKBNKuS{0$<%TQx+?dTC2MVSwb`+&0<_~RSYb&`"
    "DiuO(Sqep7@KljPG39MTj0xBAjH3LIpuE%88cG3vUt&v*x%t84(Sr;dpH8>)>-qNULvWH1uJGV&^xz~bnJb_${{~*@NwQnVn~|(8"
    "=Si~KZSXEXax<NfXS2)y)2NVw6a2#bYQ2cBu*{p3QZSL>Pe0(l{y|`zTdT;M;c~em7Y`E_{A&5zDEW$Yj;qnDC|q36KcAN0oSrYI"
    "i&cVePf-+=fa;o50UrI|y6qC*8*#7vK2O1%g0mbu)uN0RF<vg?4Xp~BqU{v#K6$waFA}_pRK80w1#<xW`*OEfNN3BSmt)dw9xoyS"
    "hx8x#*CoE#$=BufGA5*HdpS=YT4!}Tq{HS2mmy11s)s2N-|R>$&=Hl`Ylf7#AOv$LH5qVS2Bj^S1Qa}e(qMDSOC>2Bth!QCvoV1h"
    "rKbYea;-X?;q4PletwB3ilZYI$BFqmoX9)qB2`Pss_WPq8f2U!LjtqD+!)H4I#sJ|F-!YOImKi@jgpv{$Vao)=FEV|%;pRHw6e1p"
    "FLM;ez1o2@I`h!7VC}7KBr$Q#LaR7A;5Gg!heTom(+$3@@#fW>RI&L(Zf9x)Ltt4(luz36w1N9+5@V!^8JeM};Wr+S>pO1)yLkoO"
    ")w0Lw{krL8a*5SOG_i)2PRaq_?Uu`wY~Pk#g7-==e7C%#VhK1i*kJ#X2^qCsIB{r!)>guaRT4JiUEZpQLb0e0D0T<&qcu>t$*zqi"
    "8=SE$R$)Y)BnsYgZ8hO7s1a{zNJ?7}(jSD363HvZ8s=Ma6Ov2J>+ZF@9<@A&Hppy8NbiuEr=X#Heu0aWUd1&<!B5k0dKuR?6d<WT"
    "oAArY#e93Yn-HI5?m8regideBAB-UcW_h&Ev2)@%$BWf8TpVX$JiQ9%OA68xVqW4i9!cVNW=`{j>fZ&SD-uR(?;2V6FY#8M>ewkE"
    "&9%8ALDc*oNl%!4m$Cgvf{!{<g_1W3U4hims|{bNcZE9gE)*#1ZeA0MSSB_p?dgSm@u=4N%$hCrNk)9?511I73tQl3B9RE-;H0F$"
    "a(K%j3EE^fG3zf-cASKH*a13(umd5O+p}7vrS+Ji8Q0^b$9N@Re2<rET)TysZ4sql?OnJF(bCtNXzA;oqNPjCx0RCDM(?_4WGCIt"
    "&tzSCd(gmuXQG11CpS1VF@(s>n576RqH$GbdUrG9NL>j82?+3wAjQIEsvSWwwq>ri7E8o-%#Gyz?yDVhXFLkKhP`R8xtJ<tZ(7Im"
    "+UVWjA!uX7Okew9%$OiW(7S8Mgl9%uOm`w527~J1x^|Seo7E&9#3D+TXEwXsN11+NbV%>#7t1j3mOje=P(=Ap`4Rc^@d3ey2jz#~"
    "@`=PFtK{v`c)nKVhV0(u9IU~y3KPPH6E;PFLo{@F{7JYS<cLmyArnqkt3@0xjV;F65LmicpZzH>`6N^!u2e7Ox9;_@^;SsO##Rm*"
    "8RolA)?7f8lo<N>ac2=IlOML7{T5e0gtP2BXT&_?<-dmM4+QdOvri$)zVw-Q=(A{4KMf4?5vp%OI$1uflYJVolaMc=1#EV1hgq*Z"
    "V_wZxk9@({Q;iWQtxiSL*m;Bx?)1YdObB_n3O}cgW=)2%%J=(7K4ycK(=H5jLF|epCzq=)LeRX6tQxJ|MQj=1`%Bv6B{fpK7@I_w"
    "EF*ISLv{z-OmC;0$D|sbGGTf|N<FKKy>XG#q-2zN28bm8LF|uJwuMB}O{0DB`pSf9;TA(yKVQyPXL<|1&;XO~2aVhw(5v&t4bjVd"
    ";}ZLFO=3cxEOcv$2~hM}r6uIc+>b{7{pn)9Huh0TZL+F#0HyKCC&s7FUNOEkIAS~~HX4Rrh$JCWA?l$M-rZ(lKzF4*ZohZx=W;1i"
    "u5Epn8<(VInI)><c6Jt0)U==aw?hOAhOlQMXv>PMIy~|+K0F#dAXb8+H6Y7jI-`7NvSx_##$-*(y;O&H>j`Z<kF(WhcLz_aosQRF"
    "mK-DI(aqUdFm>5{E5@{MM!^CC-qdBg_YgLMu+*7`_Le8_+Ma@|`=LhbJCv+<#C%yPnknv+5qSMjY}_2)V{8YE)mC>PDZ}G-Im3ar"
    "N~9k$PT_zl6B)?(eIW3Ap-5z)C=v--r*NPw5=qnXs?&!2GmMxKc&(~tG)l#0r)O&72I1XP$~xLSjVJ3N4vUtz(@RWUD|@o%Yby$G"
    "M7;IekyrfuW>R?gsJBwOc8^uvg^tmdxcR$e-8VKr(2fpLDq;@+UDn?zqSn1D<yKuO1BZ8Zk2>r*ywm!wjf;-23GZLvnd9gaA<DYS"
    "a;&U&AJ&SY8r;*U+oVw>3Q0qvc)7-9#O5fvKfL}9Z~u*;Wce!9fEgM;!$$OQaV}@01MSyzm%Jb3b~R}u@&oq4x<lbpF6=FQ%0>4i"
    "wm%Ykw~7f+6tG+7IJC-e_;K<Zh$(#ed@-MX7OBLGdAL|zjOj*x9)GvRTxv5QG$C)Ax6~?C?^zON?o2T<-af1h3D7M=q8;6BnH^!~"
    "y{-<98V_C*YI$gR7JLv6?8vxV1qhfiqcssarGjB2dDkeATo&g$I979$86|as151$wx1S;l)S9Vjs-&{yM%i@8REQlWYp$-QLGzSa"
    "R(5k+$!;wqw|x}<RY*q<-(+GGDd-q4Z?`5e(V~daF<au%_<ODzr4hf1h=CfxZoE9>^-%&nqB<K$cy(|0T-HiCm+}im70d$?`>alh"
    "u`Mjbtt7ru7^yq*_JUtU>@%HYw6+_LE{mkuzX;h(?d0&+<uS<ZQ0TYm$x16VtKLcr6s1<UM~d3oy_ARUz1+3F2=PF@Th@R-SBdw&"
    "@r^aUO+1X@a0d(ZllFM9lI$bv7PF7m&`jp-JMezZM`l|-7hY`1GU?YvsXoX@mRLbYn$soMd|l?6(^T<1?K?~GMtM3p3fZjk{8LBj"
    "(~{?!yZM03D^Qj(j{ItlIiBoDmf@bKspn6%$yPu8e>$HWWb)FP-(c`anUS6z9pt;f-lj`MpoRc6;6Qqp3V?MP>45D%7FA<+K_`iW"
    "v~a5y!L%Kf(PDiFE)bFoK3+!g&6}Bw!Htz=M;q4f4-Cu~^7$nZa)3{hkU*Orv~w7A%+78zvRG=-ppr&LjF8K`2pFoCQ$AY6VnQFi"
    "%T&Sbk1BYzRDsPdb-LJhyOvu4Wvs@udgM7nv~zxz2We0q<ut&nwD1XZ`MSeG*GrjqUa+1WR&f)nH}5<I`$dAL7U%V9McoH!OGFIj"
    ">29+jkUqbOr@QScjd!0<<30*CLd(bsZMd94N;iVK(v6QZ`VYSu`zQMMQ);6}xvsSu5FS5?(@$c#sagm#XwwY_Hnvp5eHf~*=kb@*"
    "Kk#3NWSYKjS2skvx-K1I;2r8?AlM8G95?AuCu<QiAe5?xh2x54p^@?-bLA++)W&?O7W2j}d%B>;1QFd6#Cw9+BSG{#^zTI9EkP8Z"
    "<h3V==nw)=n^{<z1)d%vP$b=;Izz=CuD6%nm=D-LEFa+7f&R$h8a=a%@u3$6M}?QO1-G)>g+Ca3QSHMH8fc;bAnNjKL)zQGIrWuT"
    "9pK!|GrL;O=9{Z?LjHPG6r2GS1*b8CaQ4k0UagiF_e|oRN!&V<09Jb@;S9_qoC9ML#if-pia%=^1?bQ>-WixtIGq^<u_?WXx8Zz|"
    "^vEaNW_*HL$JT5Ei|p)ECube=a2qoZ_dY&cAu0TToMd0gd1iTdhsA504ho68pLlGyNp9F3i*DxGk<&qMaoe$@VUD8_n~DjHvQLlH"
    "cSstq(}Zt%?ZU3wDLh_dp5@*1EV<BfpU@;{Yeo<4i}#JkM%?e9(vj>Uu)78K^9I(mJgKIYj)0ntuoH$T_G&jA={sb>Tqe6+XoPuM"
    "K+%#r?BXx-TI!0Ouw@vdVl$@O(5P4`VhpGJ$uOPMLalb0o?ZsMA|4tz-}wn%#?#MlmT`}#=l6Jei0OOh$c_){jt^RQ;rMpltTl!a"
    "K+R4O_IQeHu81W&MWj8&>D@cUHu270|7ubcFXC;bYWLB&p|aG}&}WjTGS+EK6loj=X{Oa;@btGv%9Y=u+L!<16#Me;bSLxr;y3;Q"
    "w=ws>lOE=_-9b0<o0Ky0J6Q+)@1}J*uZTDuvTfQP0Ci89RHXECxL?Fe1*-&uFScpjD}VSTqzhs{OE1*fxQ|*_Mp;Jnsi7F7XtG+y"
    "h9|Qw;>|u0Of8H3kO-F6vrDRZZp3QaOI<b4FrzJ>*r2AGB)yAE?MlbON)V|oVwCF4;WLC){e@J&$OOz1&naDH%m@(P$|Y!8{?|9N"
    "!2R%-BmZKM+X08W9W6SDbfUn9O+$Q5v=4KYX$G`#o$+i(O#K#vrhx@mQiIm<G)yuSYtSwi*0&7=(q3mnv<(E>UUp#cPDy1Q2xYdv"
    "?V!H0{r5~14~f}Yx65p;TVex^=)Yc|+n3TOq?s!TSQ0CmNh(Piy;1hPbbS{E2z;4$2?-w^Mu<RnN5sAmR7UTXRK`6p26}6qeW8tY"
    "yJ&MqnT1i6kPfn^x|`?3<59)E7n1Ig|GPx~s^Voyszk*%+cd$VI~Y569y0`J+s<Q_s`C~FK`J3;)x8u&yaab>mqxYsgyWuY+!Ky2"
    "gk!Q=E#h$5m~!maXMgg-K`9wqZLh#D@6OL(D?CMwaGg|ls1xcdkv)^b-B|9R&HCS+zvyH2j=}27g?A*?&sU389^=RoW~Suj<U1zQ"
    "O^V{Kqi`F)-(6jWo3H)!1q5!3#(=hK)fzFGcD=;$Q$d?qn>eH9QAR&Vj1dhteY#k@Pnmd}{HTfQMf^k8e2&{oQyd?B=NQ}WQ0L3v"
    "Poko4+$YdDg+m@=)1()Se^3eghM`Zk-+}dh7p(-#@Vhn=@_lo^{+j#wJ$3f;o0L!X52mM|?ZOs<Q_vznJNR(|w1e+FKsz|#0PWy="
    "3DEXBlx_%`=%+y^sVMkv1GK%My_C}S0GfFCgT4Z^J1n-Toj$k^(55y;6n62p?-Ri~hmd?<2zDQ!Ef3I^nW0N0&xxvUG11xJR&GF3"
    "8*FeNh}fH#tP|mCKm>XTL=5ggAfo>r-=Rij=9!AB-LFj>ABJDojIj_ZOBtZ_VbI^2sp8EQ@gK~GQIyQMcV65(FNRUoJG8wI_T#(="
    "`gdLgot+oKU36Y}9pXZR@56cFc^%}xd*?-e&WoTY=S9%Oc@Z3r^TM}VNKEPK1gR<GdZu@!oBY&O8mfvSrozyW;t%i{`RC(<6ij5V"
    "4TYfja<)2C=7Hu9X<~fyC$5sSzg2#vp?wWS6$vj8IyMi+vP8TUFg9mf1_z%bE4^&tdVR`#Jru(J7GF(r%!zq?tq5MGmoAsb6gZVr"
    "bPl7|oB4IPjmvMzEr0skv-5Y1%qxBD*)Imqy!!pT{;3yF-~GM*sUlXi_OXA~Ka~e=>hBwUb2eXK{MKJ8`t0>;fu~u-Bi7I^Jh#Ai"
    "=8O;4e1)$~xOo+RUG28A!LzkDYV@ocLuXJMKyTnC`tOeq9t)3{;ko$Ylb=mglJtWV6f)evV4q$J=RxWbl8{+79Q73!ZV8Z54lxMa"
    "av-D>^1y%~Ue+NYP@BqeOHfdzAPjSjvN-88ZRUd%fJ&uAFPG#roe@u_3sV8b2D0iI7O9@`6L|3yyo5pp4OZ)<E56u->&y8xIZb2h"
    "iHsg@k~j;rm#Ca$eF=+%7zqrF#(18RzgBhyHM_Eb2c91Ku1a~JvMZ$CmFsw(?;iTDO2MQW=&0V+x&P96d4BL1_=~V7M}vRfvzIQq"
    "11Ci#&1xv1=BO-aI|qMMh0I&ERjD`i^5xSP;N_ujs-mpaSvfg_rkPHQ_@)UOomQ$rO7z-nC|Ze)HEUUNvyb8sI3v-k)oPvEh%nRr"
    "Eu1g2-;W+io@o*mQ5emHBs0b^MGa))WEERi#W-(h7S@?88F(VL95)%>y0NwBt5u>BJTpF=m-CxA`f$04!{{y6yo&Tt6WyymMxYfu"
    "8ft(Q7}+YED+hbJ*@R!2C<g%zzA0Xi;Cj0as?{oHH_jc|jZ!~icH`cW-Dq_kW=G!L*pbp0!feKukr(D7H<*&Q4prs}lq|Wzi(Bne"
    "YsWI>o;d+69pJh1$Fg9X{$jGla4Z-qSa5T9aswC?12+bQX=qH1ZmJVBnuhyyKV9QEU&CFcZ7Dk47TQ78YQC42A%EsuE3l_862u{8"
    "i#@}`+jAY0@4jhtfSWepp4~T2%VC)9B%xvNjaB3P5?;4hqBGPI88x@V0^I|k<6`-V9!PnID2*X+Mvao!{Zgduyu<*yE+PomXNc_8"
    "EMjK5n6Hf&qtqkUR)5e5+VzJWH-uGr0gPd_!{3atJahAAW^7C1A=3sV#*M><27s(JT6a1Ct%lrDYh@TzIBIV0=zJg0K}hk7RTyO-"
    "Cp}Sr`vCSei?`Fux5NsYT*gsP8*>ijwu-GpyKl}tBvQn*r|!PD_KnGh-fVqm_U^m)4+d?SWRUI~>(D;2r3)r&v}xEJ)U=&s1GiEh"
    "&=5uuzWZ2Qm&W0Uvs4({uVHfeKHkcJ;0~A4(IJG$D9T3MV26O6=J_WOshynKCMg7)GVAl;O;Rj=$-b)0qoQBRB3@o>FHJI&+0vcR"
    "Q|=zo-HZ5{GC9lymJK?zsMi3HtoN?RgM>*9r2Uketr}lV?Sk{Eq|z$t%d92lzNTZ#^Udp4+@g)JfkR5N#DcQ!X^Axk(W2)vWW6wb"
    "E}UWmsL5I_Zfkj^Djj~k<{V_Qn=hi@=h6r^?pg#v<*H>sKAmk=SHR8vLh|GpAQp-hVvl9MxPl_;UKS$(2(=*E+H>;rW-DX{1B+{="
    "eGS=u_O%%@@^vKf_RVIFXHMCISo0QGplV)3O#_~!>q18BdKOMUUu;&pWu&Ob3oNOx9<@9<G}OsC3Q(ZFj>xSZk=;BhQo1s`uS2TJ"
    "7NqUswUc75r3;~P%p}w`o=?utU6u@zX}xq>sGHX7I;}V8rW|ooKG{^Po7L|+YoJ9F_i+kYa;VpV5z4&9T!n~)<MCL6Ext?=byDB{"
    "$6e&3i2RsB7t6XIcb1EpNBSeqeuU`{1eh;vn|UUGW0rmAl+tYpRrhh8l*Z9qywPKk=(2}gfr*)(wdI;a6lv>!KB}#cFO!rV9;AVM"
    "dura1?xD6)`Y)T1>_Bqmfu%thryfZ#f{<xS8hed@J56U6=K?x}DNw@pvmYUcC(eoI$dCo&MfzdHd>E2Pp#^N_735|=@<F|k7TwYx"
    "ll;38GrV1WG=HBiJf9NF_{@T`A0Cgy7*_+C*e9T>pQCDU5U8rsS-NAS%|Qo9Lm$~NPOB^Bthr(VnFQqj2x@nyrJKOn<CSyOS587q"
    "$ri1fs16fTNE`swWCF*W$A&I-qr9Ff485T+T~->q|7{c(Ddi=u?r`1C*9g{MBiPe53iblMecV!Lb<@Ba&6U&b<!a4;BTaQdY5Iis"
    ")P9Q9T4nkK>OFk|Db_6)9-tdqQbAJ3py@NHA~7h1fl-x<qwEzpO@BCm88#mPf$E(3qc$2b!i76xzIB*M0_lz-W(D~wedf2&Kuls*"
    "hw}I7jEDsnD+r}Otm&va92MOH7P3^n3abK9zSu(YpH^R?`{GwJl1Ye&0U{4m?K$QPgzSl(j3nqH7YmUF#<`S9zXQyc<gl@s(Q_y`"
    ";6%7`a%PNfO)eDfsaoRr>E+9p_6tpFqtiPTDMW?L-~vF4EUb!nlp69vqZ5HCt22v?AU2se%GjK^|7a6_AtiB6u_O@@<I;=#14ALn"
    "l!39lx3m@=X_izhMdUNS)Rr_I)ap`7@s&eEWL{sZKA_GM+r#e58F=}Y7F$w;1~&Q2DYUKjk{b-9R(wk@=RC}QybU+uRU!(vWR1tx"
    "jnZZatXyXS;9HZ43M;Z?BM1(8=6a164vSO$S#?FB)?%>9HLynVN0N|?(9H#L*-9}CAssf?qi=OOiB$ayri*KKP2v*l{mJymHFT~p"
    "C19F3R*Dy!I8_++92sk72Gwh-dzZ#TxSSO_vf`0UV9ur232U)4ksw)-yAbNC;#=`3C&V(Z<Z1%DF65~LIWkke{){jR|2kiq_b~=Y"
    "W{T+j$c)`;>{j06BVEMgejNQNt~}Vs$|czK)AQ#q+!rs@(yZING%N9xWyVoGukdmz3(YO1gNUSVN0ja=lFA}s21D|G9eeJc<-dMc"
    "Un9z(-bESF?^zW(Y7tE<z0wGpMv)A1;Z??cdlpe`dyg_+-xBJuaR&lc>aeD736<6rVrY>&IKy=n!Y7OWJ&3=yyAN8+-a)s%__4Z#"
    "vTImA*}QnNt|+nr!^1QvZE${x<$^dOQGO(EygUvfY^Q3=Kf>+wlBr9Rp8>6pvS*=g00qY}RdC)<H><@$=D?{{aVoF2h#Zqw2XR}*"
    "x4C`Cw=t@iF_|$d>sp0^uc14A#LqcF7qV%-pJ5n|H88(~d*YX+(aouKDFbIf>8|9_P%GXwjBInQy<%BCTVQBY6T<0&7Gz0hX}z3Z"
    "T$Xw#n)w#_lXY$YC)P|y(L5RfV6_!*U)J;)P{Gff^|X_A+&dB7?CJuKf*z=|>+Ua1*rx6{`%V*8XHdo4uh(!OjV|ngZ2GcW;E3Zs"
    "+ikb2r4s)g1^(x+wZZ&AXC$7@tlR($4gB{CgYAg1{Dw>j2%x_`XdK5|>=^_91LwNen{+)(GnHpBl`2cXtE8D!xua;4`|x!glf)%b"
    "1^N8t)8Aix`1I_}s~2aQC%XYCALU3hfw&zgkGa-LHFo}gU>r0zh(*=cg3GS~S66$ghh+ENuh*fW^6LABS~%=Q3pWAMo8|MxeEM0`"
    "zY783A@_&`P_7D4?W8cu`p|5G$R8?x*)ttnix_4Adyv2A*8D*YyXtUKx}!3rv}X%l(Gp%7KV!x*dlxi)aHuTSmlo>xX?&(PLrlCI"
    "^}NoQT#tz+;!)~pg<%a(^?T*1zAov(?!Z%Nb2Emg`upIi{t!IXcl6#!JNHK3BJ0!#s>6X<r|-7x0*G`y0F78D>Wy{6J+MwcPywp5"
    "w+%8paS)pXWfkxiSVaK#XP*zCs=^1Yv2WmR*gnsAjQOmnc{PHxFwoP*;(c1VG)|7>)oIwaCa~I<zK5#Vw#`@f2TTTF-XgqpFZ)(?"
    "J5;^u=l_mXl~`b<3d%*Ccf1#ivCvK1ip&#R>I@xps}wDT?cx<2F?A~|Jt=EhNs3&@(=f@FuWW9q$g<Ja?@8B;_ENuxug0bF<qlTw"
    "kR|r@RT3WhN+O?kr_Q*e88O168FNTg3v(sr73CU?0CM~!PCtp|Epq=*kQGe2$)u-?`PR>FC15I$R4Nnk<;bXwn63WOn8FsN*J?<s"
    ">-SAs-Jo^9>UOjQD9atSp(Q{@OF$!90_$l>QE_H)TEdsw^sG*#-k{$25S(qza5famszD9Ei(U~8@)gV^+oNX&zMtLlEZQh}nq||("
    "oPi2+#*_*C&JF(2i18fcDVvVDbt6cNS3uW99?)hoG_r5l9{h1nx<S<}w)tU)lTnz1Y|pN8VR9kcpGs%>s~#i|1D!8BmA^nHf0>kT"
    "#iI=;e-&plg#1OVI!(kS+Vr(a34KneviS;rprGu__}?k~GemNvRBg?*V-l;4v!lZ*ZmQd3{`C?6xv{L{^e335KfKw${);O-QoIGo"
    "TO&;cQ>!Y&OUj0B;`IWbGS=>oRE25VOEPOqy)MOi@XxEGwzE)ZqlS~}Yo}TjuD^)$D_N8-oeCiqmaH<7a3X8fi6py8cDf`qy(J*Z"
    "wKXb*U#KHO0du`df^3<zV-2W4SiSN;OUD1K8U=!G9V+joUY{s#<-YX^WOuTX)zoDjT3A`jw7qqGje>`7$-0HpvsI>Y9>UK^Nmj8B"
    "YiSw(rg=%(0v6fo0y4|+Dz3pF)E<ZWt5_|S<t#lo!u2{{Mn<U3173fDWva)r4vM$4Ry9R97`WXc=;-}$8I8MSylBQ46ed_=kHckF"
    "U)q=&kp5a{e^&T=D*H+1psSH3POpJbP|40!TZ=7QV^XhETJVOAjf1n1S`DT(6KUn4liG8HDq*D8b7YFQ6TnK_XUR03m#dq+0}hcD"
    "!s|GCI-Ra|ORNd*NWQi*+(O<Lisy!oRgvzhr|<BmukP2~lv!8}nT6b<!iP@MvPceFL5iunMbYDXsJnG^cj&s|1sk`TdJW`wlB$%C"
    "MojrHrdAe=bmhc62B|!jAi?Tc+IE9Fa($OV<0{ehRvFFiO36=58jI`;J=Z|J7X3Q5t6YX`sEo=yXRbhe5n~vc>Da4?7v|)}xR762"
    "{g@6L%8=P+hh^qOY>^Tcr;#mrw7^djitV*6rW}lV#AuFrmdAU0B8DT=<<`|k7kG}-r;B)#_fdRU!=|%dCEpANXde5C9JLj&pL1?l"
    "9bQeM>Nig;^YiT@Ry$3Mk3dUFDCk@jnhiq9)SSH`jDCxgB)k|LN}_mLqYJsZ6yCLI1c=+k10h}yPia=u3Kx2OZgyU8SIHc&IL_iT"
    "mB%LB`E0B)wSb8Mo4wu!*Qy~T4#R&!h7JHpWqqKxUxTVg!3d78<BRYPz!B)=BZG}zuD%>8m&7wG7dCf$nRYDXjP*X}af7g}^1Umj"
    "PBfg3HAX(&Y{IWiTHo0asTx*k1{O+Jev?11w8YxbmUW=AgzJGMVW$&avp(r6^e!ix3lc?H{D1D&iTIT}6&qO=Wmx*B!g>{1y1><X"
    "TiTL|Vyg3n$d1+4MpD_ziPyWWtSOuB@VOH#cP<9@p~v|N%G8qyKcL497%6+c%Ne9#xcc4X{>U~eBC9W5OYJHqVG_4i<OIqHHEv8y"
    ")x(8(cgQv09kN7Wn<o$mv?XBcO+3?*F8-VMm_fzSTl`wQAxtW11SzHqVU>%hhsS`6=G!BKl{_R>g;tGtoQ-78%5@t2m|*5I-Nw-;"
    "f+DJLgH)=x+-}!rr>6jVCl>w>ocW$BDiT5mMqc!)-B?Nr8u_pKg<0!EEH{9W@rs=0pZqzXwiry9m${Z{BPKN2w)FNDY95(YEd(~`"
    "qEA+-<XY9V@xv-i-N9Gk=Qs<#QxZpo>^OcTAG3o+OtHpH%oE`3Dq2#TCF{kDRTxpuAP(LlqMRlO>pN+e`MTTV?do`jmyx$<1^UPx"
    "gJ|>ZyEyMME1_oiC{By-+nUv7mysPfUB`=gvR;H=e~U4`PpgYbBN5nd4VOYA@2{)%*JZ<zHsedIMSeYdS&Y0}Fo1qs894o%oCH1)"
    "?i{kiPd}(R`ue8z`dB!`)x2S^a4m&Or#HI6D&608Ysge@ey-s>TB03U-uFi1BccAc-p#lYo!^pm+ZAZHb$GO!qKw}cDMxNlXGW$Q"
    "8>c_i*5hyLchmtvsuDEjboXsI{TyDzufwajwWU*HcEeMjY`@I6_;#P<yE=Kl4L4gldz~$rw;2f_A?d7(FiFytx0Cp|BcU(_vT|&B"
    "74WneTLTlXuxzYgzFdSC$<f$&JxCoJx;9MxtwR1tHLr+Wb|>tbVWdqiB}nTumr!Q$c6#}CH(B5j<4BfM%n2)w+bPPlb4<TMR1vUr"
    "jnmggwQ{WvwFbBlSw3I4x2S!G3XUcRp0g36HvSTC+Xn1&R!j$}dh$8Q(FSCnZ8u*(rPt>ZR2_4=oF!%zzrTA`f1=FO<>6@r9nmBv"
    "8E3VQmzZ}h@oc1Y;3MYy@(Z(w@M^HERh{csd@THU1(@)Ge#)(0CsR@~Ib7h?Rv|b#IjKDQ4J(@YW1rlRKNnXxfT)fRYL-dMACTWa"
    "%&+3rZYyR5Imqie#k)9+G~@d$vaLaF^uO7(;~XJht`>{cmv?c7c8S={!$E<PXA^_t@zV=@;Z+u$)b{fsW9v_ICPJD<pI9SIc#d<z"
    "Q<Gp)==Jrm#4=y9eY?T9y&-(dgvs;!wXNFp4%HGet#pkc5I<i<%1l<k&j|Q(cd2h+>Q^&Ewp=X-7mA%n($@f->fVDBS>O!hm&9Zg"
    "!ATd8jF*|AEe?y+oB8Ur@@bRo0>?($ka|4wv)zoC$|7>JDo#2vgHEy(?j07H?G)!fygc^REg(^juVq02=>!}Z=ip&L+nJI%=$m@`"
    ";!OD$BI4Uxe$^oU6tqfKaF}F;6rnR$N=1GqYYU0bqHwkR^_(At@v7K%T}G%9ZulsoqraXT_|QmTZ|OjD9DYT<zCQArMHpTD(qGTV"
    "W7CKw#|~=60qI<Z&O=t+Nz0DgjINXAv)Ng}rSdqKH9CNa&~s`-Z)7JmU95=TiN_}gw%dP)kVHnbai%)iCSqh8XUYgSyg2G`c?w1T"
    "s0$2oAXUUUnkUojcQx?JX(YLRK(Wk{MOC8rplS==KwGdG+;TnH7WnW0rwkdb9!7EG@y#?|lerZUsM9h>vMQ;{-nSTBDn#nXk~P^3"
    "Ag3zTM2RIH912SqpSTBAAg)o?uhM=g$&oY)fVj6fZH=R_(6+m%?z8y<k9wxQ>~h~g`%GUp77B0)Lf6Hyg`9Ps7lxqC_}@aMPgS4m"
    "R~n%P&lR;AgLJ!kwfYioo;QyyU>z#WGf`Wh1*532`yi&XkW{u+hG+g+n;y<$2NJNsRU&{kS9pKt-!x62)A?5>+Yeb#r(Lu^e@);D"
    "oXLuZ0X9h=&a~l|)i)vgCJlor$CWajk_Hu{a1={#w@dTArHEyiaLus>z}GVi)B&v7TUphzPsAQpQwJk000b-bFdEm2WwXSkN#2H;"
    "rK&i?04PJZDlq<vfptZ&GPBnb1JrNx#bTZuJ^GvMN`09}L}}*df~wNjO*KZRp~fgHe!JdpQn;gOM4KNT2Fh$@(qUr%ix$^1Omc%G"
    "TB*`r4ztiwHR*MXt57$!`5P>gVm2D?78UAFvYQ+)R(K#7M$slK!;P5saQO?58_<^HCs)bY-}vp=%0%C*MB=Zv8M(Ch*kg^)d6l|C"
    "xsPprTG1qrlnp9$0l>1}365G|F>sO46-x6!90Hi!8SOdvjHcm2#To+gEWV|hYwpul2!o5)ftJ(+{lwB<JDi<^YF~0Y2SSXY!?vr2"
    "ju>j7N{}3LW+hX$vSW(lZK8Z8tCW+lPKI2Pc0>yVMGId*TzjfHU7)Fwav3JFgZ;Cn_Y{A*Tt|yvz}n*qD3pR*M|cGj2C3ia`Y-D^"
    "_}71({GS>Y3{*N>VV39<cvWkW$BNu8?^<?L!g^^SWQ|+pxZ*gxvCd+XYkd_}=i?+SP~lLtFbeG-(W)>?wG*n}Y#btCof#C;a;(;}"
    "stmQTDiHaIMC(Pf7>=04?2rqUd!Xz10?Z0K8Tc(NT_cqJ*8QpU2qKzyCdB~MUW^ef_-VQL)Y)d{IQd)Wok*83bb%trvNcHfptcng"
    "fVWh>D-h-WtU;F0;=Pdj1M}vPjY@MGERq6S<$elU*?R%xeT1NJ!v_;ROWN;!)#lO#gX1{kH3}vM78psfnUIM|o-r}keo=en!JPnm"
    "olJ?Z?szHFdli@%sP3F6p6_qr_A-@yZb*etv+>#>jJY4%@(eM8hU&AeKG_N@Wfc7#LIvv{6>?PYHDKyX1>#Na*M-S_8uRN3+N}ql"
    "+Ote@HeZ(76C^APsBPZdjbRfy3{qVv)eV`f5m<AZtf6@bV8Rs$KotAG3P}|6l8FB`@{>iI^0qj_KMl?>MXlltqlqRbmOV7YWD?OM"
    "bZMJ{+dc`V=2kS>uf5rlDwS3<)q`y0OcgX<Sh8ZEGke)n#_SaXx!H>X&6Y+^2#>jZa7hfM!6nyRt?pPE&JKL$IeR#}Hy_mkf*;p="
    "v{s}-rIzQ@%Q#$YFKeQro!eQjS=IaQ!E}};TX5g*A-)BG1Fhk%iKB84IgfermcP)|J>)>3h#LdQ)o>+AjaVvk1Gb1JTM3gXCyRhV"
    "h1R0>a7`zQy~W-Dz(;68sDx9V|L}@+Bkf}cYhK=v9xdGg!?*!u4856o=`_+hiY>|<ue+5wwi?=TCE*|DN4N*NTv}SK{tT`91}{BX"
    "S=ah*Cg?|DbQOtp-Iv75UOmT1%H--&6~#vwLf~~L1irfSQF$#RWNT~I2aKVw>TMYwoPi3QHQ~-;K^8uU&EoqiyS+8#WDAz%_q!T}"
    "jN#Tx-%mh;EB4p6N7@BuiV=2GmHyi;C#(5#D9dTyCdX_w^yqwTFM@Q0U&G|`eY`d3Lclz(3|$0)I@7eKD3~PaR7WHX3ZHQ0=|QDr"
    "N~QJ+BPsB;S3F6nc&(UBX9-6i;?33WhN~*itd{oQP{9DHDn0Akf*8r*qoZtfkCer@iX=!_U$!v)*ZFe0G0WDKarvf|BS9_J7%Cs7"
    "Ao{pSvb{E|bb*O*zG>O&Rr_Y{5r2K4b)a<%wE$n!3LT%O;q)@rqw@oO&u6jAr>+npCcDGAzxmV*3u>#s3XTRpHmK#$#22kjSM_6l"
    "t+p7o8LPU$H;LM`_3gwALR}=Bp|*rT-L!cn+O!htQ7wI`uQx0ly`wtgh=0<Rh2e6wfR%BGpk*;&hbsom<m;AeEaN!RU^3S>dyQ_*"
    "YgMebbCqB|QP5IFx%mPAWT1@h*Ee1)!q*26esop**R7@a%hl#8T##<-{jDMg9I#jryGjrPAOo={CM?qDp$6n$d$4x~fhS%PpIj0&"
    ")j8Y!eTF)DauVtjU`KH>-ON+RkqC2LRG}{|@x33II|`Urs-{TtO7;qKM}hA$WN@iR=itO;U7i!$z^$qi(dI`$FEu;)*7qtkGhSRj"
    "&?Ya$j2G7rs$N`ws$k$Hy%P;C_G3Q1rV`d|^CN<Qcli2Kxx<&s`}8AKz9wX<BKYxPb!*_IC+b$I>>~qJfO?jL5GT;UtT;=aTJQ1e"
    "LK=Yv4kyqcejPT;ZOawgnj%I_B#+DJ{xugiZxwNiYA$3VeL`Dy$>3vJ3`=s!0s)51wGF*)wYHa0ydlQ5BXQ-OMovrYJzXr`<132q"
    "ULqOaZ(b&oTQ6^i=Fy%uWUG`cIh}1*S9!tHwY=m)UZ1soj|)8S8DCHL6`ncVyb8arcH5uzYO(H3ayDey7=(Y!<1Z5UIiSnhlk{BD"
    "p_`axK?Acabl~3latM^zQH2mer&Vhkt(FU91zjBDqiF6raHPkO5Dm#tZ$?!G7<jz0LrYspz~}CJuZ&Z*x?j8kHW;^&d|1{1O{2K#"
    "ld_<^4V!1CWP5v2vIPq0D|^|=1$g1aYKt97kj>{KQT(C`Odut>PM>6}xT>zK`Y4ZDt`xN}gVtsklWR}3xcvTmyz=C*9li}^>-=R`"
    "QPVS3y?SafbnWw#N;3|F8aAaeo(75n`5cdH+9(vdh%XQ$E!JPjg(?yf^eai??VHUU&z(Al#oD&e<wVy4rR~Ccn56D*089}1*{k2r"
    "OBZxS-g9_)&t<#TMC!!xpU%O#fBr)4=>m+{aj^;4m-A_Yp}ojD422s~3Ksujo}d8$%L*OgfKv7fdEY?+KF1g9j3MTgDsTc;Z*+X="
    "t3Yvf<sj@!_!b@u6(rImz|?viYdV6aFQ@R&6FkkR>SndWl5BJ|9*--9@{1FRHsKdiYy9+=O&AfZe35^kmw{@o0Wi7-&%){Fi*$WQ"
    "nuQe$5-*CY0hSqbXulpUzEw^sJ@kq8lu*}+UG4DQ_hk*ce1K|jBR6e<a=Kbfd5ifOky=tD7SO<}5=FN%-YPjw<Io=dasKZ8_|0oP"
    "*!vfM|1^I6p(Kcv!_5f1!&Ql<Yt8LK`qP0u9)6`aRJsUP3s=_&kmrl|I^#PpML04U556no(yo4zhuM#};U>IFL@|kg@wiH&IS{%9"
    "m8;{U>_i27mtcn{6cGn$skcCTj-Ws4A)J=`xG=<||JPDWezT;fb-1}8Vb9VF;la*$Qk}6R&evEPJ|!aYFPLht*=32Vuv;L|&pOl?"
    "Ld^3V-6{1T&3Ud`jMA4M&C+c_dyTGpv<Bb=PGoW`UOavGcb>i$;+azP5iSgOAs=TC=CY3&o!zF5u|$8>_)oF-6@HXpwjn&|;d;{2"
    "@UT6Vq-Dc1NdwLNv`rHE{-+T*v1ZEB@&z?9VyjB}`BIY&<`xHGa4|5)Ch(LHkDpu8lRzQYPhwpiEE1UL0i+A$i<v?Rp5UOXs0CA("
    "RSPDu%rt5l8yT7h&jPDgD;1Ens!1nNlZp})GR8WsyZO@lU0!ng7VkF~UJiYrz_|#rl+ia??l14o&tFSb@yKS;DuQhW|7SUNIjro6"
    "LfujLf@pF(I;O97X;?I3L3PNzsFyyJ22%K1;PtI_O6(eg=pBOA*6+6bfmd(qk)^bn_(f?fE$(O)P9NzQq}7Qxij&#hg!x8uxx6Ob"
    "(7MQ7l}LB$UVa*`Dj<Gva?eNT`QDH?>eVWQ9;Lh;(bL}_#>k6^yUOS}i9@R{Wb_vGAKur()ex^K+EE)><MOfRMMx-sAwM;2d^K5#"
    "K<byf^(!bq7|A?qTHfULZEt1q4^sGaznFoJlsi3NOg2{)hRUiML_tC`#PsAYm7r8likLhs+Kk)Lbn50l46+<?x4i4E@wj9$9^)}7"
    "FvhP{Hj1!lW65T4wD)Cb?|mm|A4qg$*HlGrp3v#`svx^E{n%~V(IRiyY^ibpfaCLz%7U(PtnDdXTOB>3J?szMWnk-V@I9(&hF7|e"
    "B1_(Fwh^W(vIslWj;bh>aZolYtW3~w_;=?ocx@agyZAW@!AyjE<})9QP`23x`+MUwsL11Lb-i0g2f9q5rzY_<bk&}!$W{$X+CS^c"
    "Ru{&(+EI+VjgK`JS;ONbPKxF8#eDji0ErYPkeuv8?h)~%X$Dhcm^r<`%-KK8UagiF25=J|lfVvj2}bJ>|64S;=ufs}+b#m?LStjj"
    "@;0<wsCgxl&E_G*L?3~Qxqr#z<)$?l*f&K>blOUX<qD{!tSQS7U`wuOYX{KE25k9+yl4TfHtI97^CT~-pstW_<=F;#qug6k-T;3N"
    "p1e=7zKk}iWqiMELb3x1+XKFQMy<KAbA$`h?g!E{=`1-T5Xk#94o);64gc&<OkmTiib5*P0iA9zTE-;vgJhQ(=6~$gQMirY@2;-G"
    "&DSGwUf3e}qrE?aOBCTuj6PJAk7?mFk=B)IFpjd|jMBbMGFd?5SumC>#8%F>T}`N3+Z}IdwWVeyl8Us6RCn9#vcnDL`|t2qyF`qw"
    "@*T#|w?-v1(<GIxQI9Z?Z500x+iVsy4m_G9+RAs?OWv~WadNr(@*>`b^F@*&4WE9+a~{v%cSS9VC%xDhq&|4dC{+Y`>f%uPR1vGT"
    "{6}A@BK&FjR+sj}%?(1Z*TaIc!-6dhLNvgDWeBK6t!LD*=qFtO)Qh@YwJso$Vv%>IYZ`%QC6m21jj-!W-t2!ZQp@|YraX@`a8Y{X"
    "qbA3nmolI=41$9_cg_?wSS3TZSIVL^HJe*-?Y(!-wQm`L?fqr`+FHHO?kQc)<_+D2<-?Ba3=>AaxU*3|^$+D?lOy%iv|~z9qftx$"
    "hNT}Aeb|(@SP5Q(Xa=_?nt>W^ZoL{4-Mgzw{%jS^;PcT8MX;nBXo@V!@Wf}@xqw<W<L{N?`P%L{-d@+D4l45YLVcMi12<5LI$Wkh"
    "ZqqHg{&|QW*w>dL<q(DoOgPg9GYGK=Qk;T=!LAxk4*7jE+1wtI`A$1j7^i^u3czy(36VUYs}bP4S13Q6^9Y!tI$orXVlx7cev7w7"
    "I;zsL-)lj5DOK`^rb+=)giiF@KbeYW#a$AS$KK02q?G>vt3Eo`;Z=R4C*>#{EyJD^yk&_HiYJwo34zK2osdf9`#LJ&QuQmfs_Q>b"
    "kXGATGO`8I=t~OK>P{KWyuoQUBS}tF9w^xJAy1*fA@ll3-VfnU9UvU|0BsuDSi-fEDhM_G0nD7d_?z)Eif`V`%qzw~eu+R;t-Ung"
    "r3EQvX1}sp`!~f4N+Y{%L4BoIj$X{FWTWVBVbGidS!`U22^rEh53pO8t)e?eH9L2zyJFV{gYIGH!*0&56bh-TvoWZv4Gb9_h#p3$"
    "Qib|iwsJ916?-I=PWy!#V{(f@U6lw-nogfC;?4HOJY1|U9@aU+T-vj=Zh+?1B5cdm*!G<E4%N<*oTW`JGXw{TF`jQ1u{yZh_)xTK"
    "q`*}5K0w2?Kt@{2EHZ}CZ*h`@7lT7dQ67|Bl#uY8BE<49)k1i9``Sw_Pnp=RvIZc3NpALE&D>i^=H4<{zsRp^R5DN3YGs{=zLY_3"
    "wWFEG9glTgTI6^~1w|v=8*k&Q<VXoIfs$oojOkH}G2UHpb<G8K*uc~G#HHLmWX*zkEG*|&NmJitbv4V*lc3s!(+GaA;|r|FUdPXN"
    "+wE$3bf|FjRU0<k=;i9mk#b2qUEspBj3Ok-4Cm22A5j{l#Ww=>?Yh{<CiS2!p3C=B56YnqK^6r;eH2x<GEt5%#IR>YQ*2$)dDvSd"
    "GiLw_b+dMj%)B0UPf(yDj+TmCSIhT9<Kz%s;I`vSvx_8Up~xK~0pUtKhYCC|UTlNozENkyHb$+{5%Vz<B4CFycU<^LV?}|A{D8{t"
    "@lpJWMH%CSM2EWA#E`qDXM+Yf8@d0jjPOuI;5Bcpc{U=wLzA=9)A%O5S})?0^;b;dm*Mj3m&<q)pWr)aV&CfVWR&F<kb=mvlfB2F"
    "TEyh09{nkf4H;d1U38msZ2n1fpq*c2QAcYqTuT+e1IAV~>=QxgD3O>A1ds(qKF~*5Q38DnO17<c<kTW)qr_<^aFsyR2X@~!n1GgO"
    "fWE=RL`*oghRMTTGn!n>GBqdkFqhO!20EC@z;I?V*HRH%x3>9`-Y_~cvt(ByI$W+`qifg9uW0^MHAriDu%7FdYb=+ik0`x$vmM|M"
    "SJ&ao+|sB-{eG-x;zg;k@&KT}DrHvZ+QevthcmVsDaoPoi?Mj+WO%&>Wy-SDiDEN}#}rF_eGqGEb}=`(yj>;pgEzUjo@HdZvYF2I"
    "lmdWz(^UaSut(FC>$OPkZI=bF&+82=L)(^+S8r<9s$`8fWyeajN=SC?Uhbz*vxJ;mXr6PcT*iCSc1%dF4Rq<ss7qNLPUBgZH7ML_"
    "ZHe+S$Z}~vd|k)n;*rYe=P#fB{_4Z0XK!A;IMY1Y6;$~+N17>wt+LfO+?JWUVlqB=aU4E9U)BB%LAOgzZ}TisOX~lc;|IbmMvh07"
    "@5cFu4IOzv-sg|)3YZ;0z_fHVU30On<0qG4@|s*+MUoNXqgacKbZD8ws50L&ova^+V6#kGVFyLF30sf`JQj@kOjv#HP3=;WtZoVV"
    "_NzSpGZAsn>XhN0UC6U~c9bUw6dIdtt0n5DDaxQ>in1~Xp;?hiy`=>1HAoLggYMygl?q_v2A;47c#S)PM{@Lf-M==c=Qht;+LO2c"
    "02dimarp!v$aHzK?Zdd-)cHhnhh{OXySV634)gXe1(Io{)LKRptlWD__(M>_dlD!Uq6%WzD2k&?;ak`utfoH9U2lg#2p*R6(&E>L"
    "v^r7VHdS>>N?)fw{R46x$@Ad9T(IU*2HA}YCiUiS<rAHd!zvfWib1U5p?cR~5l=CA%_pd}e8Qe;WeClFB|ysVpGX=gDwfZi=#14C"
    "!Tf-%!UkAOC;P6p{>_&~45%DY__+LOM8TDPnp7#pYKs99N2As9`6k9h<A`l{x{UH(MjWN!(2H|CCA)RJ$*azZmfDi-)=kP<XWP;u"
    "A}cm<H~NZbGNVYc3E?@v&xNENH|R3zCSI(<h|*JjY|rX4_AK5`FW>Gai+OSxN8;e13EwHP=|zkQ$x3Rp<8a5T<TW=iLR=7cLmK~B"
    "R@h~)Ti!RXYNA>1x=xX=nc6qEo3EcRDsHx)y4e?3t3_4##7H{bZ8ii?&u`-CZo5jk>0GqtYV2v6L5OE$w~ba`makI>i6HhCn~O>Q"
    "WWM!jh*2e6V6t1?Hz}@KKKcz4to*T0Q(14i(lS|jtRThl%`{HS;t0&1c0MhJk<lA1t*N3UGqP8Q;t#(4f23{mk@D;U00"
)

def install_fox_servers(root: Path):
    import base64 as _b64, gzip as _gz, json as _json
    files = _json.loads(_gz.decompress(_b64.b85decode(FOX_SERVERS_SMALI_B85)))
    dest = root / "smali_classes2/com/fox/servers"
    dest.mkdir(parents=True, exist_ok=True)
    for name, text in files.items():
        # القاعدة المدمجة في التطبيق (محلية أو --host) هي نقطة إعادة التوجيه
        if name == "FoxServers.smali" and LOCAL != "http://127.0.0.1:8765":
            text = text.replace("http://127.0.0.1:8765", LOCAL)
        (dest / name).write_text(text, encoding="utf-8")
    print("ثُبّتت شاشة الخوادم (%d فئة)" % len(files))

def patch_tree(root: Path, version_code: int):
    smali_dirs = [d for d in root.iterdir()
                  if d.is_dir() and d.name.startswith("smali")]
    if not smali_dirs:
        fail("لا مجلدات smali بعد الفك — APK غير صالح؟")

    # 1) توجيه العناوين في كل smali
    changed = 0
    for d in smali_dirs:
        for f in d.rglob("*.smali"):
            t = f.read_text(errors="replace")
            n = patch_urls_in_text(t)
            if n != t:
                f.write_text(n)
                changed += 1
    print("وُجّهت العناوين محليًا في %d ملف smali" % changed)

    def edit(rel, fn):
        f = root / rel
        if not f.exists():
            fail("ملف مفقود بعد الفك: %s" % rel)
        f.write_text(fn(f.read_text(errors="replace")))

    # 2) منشئ الروابط المركزي: تجاوز المضيف/المخطط معطّل، والافتراضي محلي
    def patch_service_e(t):
        t = t.replace('const-string/jumbo v0, "https"',
                      'const-string/jumbo v0, "%s"' % SCHEME, 1)
        t = t.replace('"api.twitter.com"', '"' + LOCAL_HOST + '"', 1)
        for sig in (".method public b(Ljava/lang/String;)Lcom/twitter/library/service/e;",
                    ".method public c(Ljava/lang/String;)Lcom/twitter/library/service/e;"):
            i = t.find(sig)
            if i < 0:
                fail("لم أجد %s" % sig)
            k = t.index("\n", t.index(".locals", i)) + 1
            t = t[:k] + "    return-object p0\n" + t[k:]
        return t
    edit("smali_classes2/com/twitter/library/service/e.smali", patch_service_e)
    # طلب فيسبوك: مخطط http (المضيف حُوّل في الخطوة 1)
    edit("smali/com/twitter/library/facebook/FacebookGraphAPIPublicProfileMeRequest.smali",
         lambda t: t.replace('const-string/jumbo v1, "https"',
                             'const-string/jumbo v1, "%s"' % SCHEME, 1))

    # 3) فرض مفاتيح الميزات الأصلية في واجهة القراءة xv
    def patch_xv(t):
        anchor = ".method public constructor <init>()V"
        guards = (guard_method("stockForceOff", FORCE_OFF_KEYS)
                  + guard_method("stockForceUnassigned", FORCE_UNASSIGNED_KEYS))
        t = replace_once(t, anchor, guards + anchor, "xv.smali")
        # قارئا النصوص (تجربتان) وقارئ المنطقيات
        for idx, (sig, guard, ret) in enumerate((
            (".method public static a(JLjava/lang/String;Ljava/lang/String;)Ljava/lang/String;",
             "stockForceUnassigned", '    const-string/jumbo v0, "unassigned"\n\n    return-object v0\n'),
            (".method public static b(JLjava/lang/String;Ljava/lang/String;)Ljava/lang/String;",
             "stockForceUnassigned", '    const-string/jumbo v0, "unassigned"\n\n    return-object v0\n'),
            (".method public static a(JLjava/lang/String;Z)Z",
             "stockForceOff", "    const/4 v0, 0x0\n\n    return v0\n"),
        )):
            block = ("\n    invoke-static {p2}, Lxv;->%s(Ljava/lang/String;)Z\n\n"
                     "    move-result v0\n\n"
                     "    if-eqz v0, :cond_stock_guard_ok_%s\n\n%s\n"
                     "    :cond_stock_guard_ok_%s\n"
                     % (guard, str(idx), ret, str(idx)))
            t = insert_after_method_prologue(t, sig, block, "xv.smali")
        return t
    edit("smali/xv.smali", patch_xv)

    # 4) مسح كاش مفاتيح الميزات مرة واحدة عند أول تشغيل
    def patch_app(t):
        t = replace_once(
            t, ".method protected attachBaseContext(Landroid/content/Context;)V\n    .locals 1",
            ".method protected attachBaseContext(Landroid/content/Context;)V\n    .locals 10",
            "TwitterApplication.smali")
        anchor = "invoke-static {p0}, Landroid/support/multidex/MultiDex;->install(Landroid/content/Context;)V\n"
        return replace_once(t, anchor, anchor + "\n" + TA_BLOCK,
                            "TwitterApplication.smali")
    edit("smali/com/twitter/android/TwitterApplication.smali", patch_app)

    # 5) ترجمة صلاحيات التخزين القديمة لوسائط أندرويد 13 (np)
    def patch_np(t):
        anchor = "# virtual methods"
        t = replace_once(t, anchor, NP_D + anchor, "np.smali")
        call = ("\n    invoke-static {p2}, Lcom/twitter/android/np;->d([Ljava/lang/String;)[Ljava/lang/String;\n\n"
                "    move-result-object p2\n")
        for sig in (".method public varargs a(Landroid/app/Activity;[Ljava/lang/String;)Z",
                    ".method public varargs a(Landroid/content/Context;[Ljava/lang/String;)Z",
                    ".method public b(Landroid/content/Context;[Ljava/lang/String;)Ljava/util/Set;",
                    ".method public c(Landroid/content/Context;[Ljava/lang/String;)[[Ljava/lang/String;"):
            t = insert_after_method_prologue(t, sig, call, "np.smali")
        # دالة نتيجة الطلب: استبدال جسمها بنسختنا المترجمة
        sig = ".method public a(Ljava/lang/String;[Ljava/lang/String;[I)Z\n"
        i = t.find(sig)
        if i < 0:
            fail("لم أجد دالة نتيجة الصلاحيات في np.smali")
        j = t.index("\n.end method", i)
        t = t[:i] + sig + NP_RESULT + t[j + 1:]
        return t
    edit("smali/com/twitter/android/np.smali", patch_np)

    # 6) الكاميرا بلا تخزين على أندرويد 13+
    def patch_z(t):
        t = insert_after_method_prologue(
            t, ".method private static a(Landroid/app/Activity;Ljava/lang/String;)Z",
            Z_CHECK, "camera/z.smali", locals_to=2)
        t = insert_after_method_prologue(
            t, ".method public static a(I)[Ljava/lang/String;",
            Z_ARRAY, "camera/z.smali", locals_to=3)
        return t
    edit("smali/com/twitter/android/media/camera/z.smali", patch_z)
    # مواضع كانت تقرأ مصفوفات الصلاحيات الثابتة صارت تطلبها من الدالة
    edit("smali/com/twitter/android/media/widget/CameraPermissionsPromptView.smali",
         lambda t: t.replace(
             "sget-object v0, Lcom/twitter/android/media/camera/z;->b:[Ljava/lang/String;",
             "const/4 v0, 0x2\n\n    invoke-static {v0}, Lcom/twitter/android/media/camera/z;->a(I)[Ljava/lang/String;\n\n    move-result-object v0")
         .replace(
             "sget-object v0, Lcom/twitter/android/media/camera/z;->a:[Ljava/lang/String;",
             "const/4 v0, 0x1\n\n    invoke-static {v0}, Lcom/twitter/android/media/camera/z;->a(I)[Ljava/lang/String;\n\n    move-result-object v0"))
    edit("smali/com/twitter/android/DMConversationFragment.smali",
         lambda t: replace_once(
             t, "sget-object v3, Lcom/twitter/android/media/camera/z;->a:[Ljava/lang/String;",
             "const/4 v3, 0x1\n\n    invoke-static {v3}, Lcom/twitter/android/media/camera/z;->a(I)[Ljava/lang/String;\n\n    move-result-object v3",
             "DMConversationFragment.smali"))
    edit("smali/com/twitter/android/BaseEditProfileActivity.smali",
         lambda t: insert_after_method_prologue(
             t, ".method static constructor <clinit>()V", BE_BLOCK,
             "BaseEditProfileActivity.smali"))

    # 7) محلّلا الخط والبحث: تسامح خفي
    edit("smali/com/twitter/library/api/at.smali",
         lambda t: replace_once(
             t, "    if-eqz p5, :cond_16",
             "    # local: entity_id fallback always so a rich timeline\n"
             "    # entry without entity_id is not dropped\n"
             "    invoke-static {v1}, Landroid/text/TextUtils;->isEmpty(Ljava/lang/CharSequence;)Z\n\n"
             "    move-result v0\n\n"
             "    if-eqz v0, :cond_16",
             "api/at.smali"))
    def patch_q(t):
        t = re.sub(r"(\.method constructor <init>\(Lcom/twitter/library/api/search/r;Ljava/util/ArrayList;\)V\n    )\.locals \d+",
                   r"\g<1>.locals 10", t, count=1)
        anchor = "invoke-direct {p0}, Ljava/lang/Object;-><init>()V\n"
        return replace_once(t, anchor, anchor + "\n" + Q_BLOCK, "search/q.smali")
    edit("smali_classes2/com/twitter/library/api/search/q.smali", patch_q)
    edit("smali_classes2/com/twitter/library/api/search/s.smali",
         lambda t: replace_once(
             t, "    if-eqz v12, :cond_b",
             "    if-eqz v12, :cond_b\n\n"
             "    # local: nonzero trend id without disclosure must not NPE\n"
             "    if-eqz v2, :cond_b",
             "search/s.smali"))

    # 8) الموارد: مضيفات محلية وصفحات محلية
    def patch_strings(t):
        for name, path in STRING_OVERRIDES.items():
            t = re.sub(r'(<string name="%s">)[^<]*(</string>)' % re.escape(name),
                       r"\g<1>" + LOCAL + path + r"\g<2>", t)
        return patch_urls_in_text(t)
    edit("res/values/strings.xml", patch_strings)

    def patch_feature_manifest(t):
        data = json.loads(t)
        config = data.get("default", {}).get("config", {})
        for key in MANIFEST_OFF_KEYS:
            if key in config:
                config[key]["value"] = False
        if "scribe_cdn_host_list" in config:
            config["scribe_cdn_host_list"]["value"] = []
        if "ad_formats_ads_info_link" in config:
            config["ad_formats_ads_info_link"]["value"] = LOCAL + "/local/help"
        if "spdy_origins" in config:
            config["spdy_origins"]["value"] = [LOCAL]
        def fix(v):
            if isinstance(v, str):
                return patch_urls_in_text(v)
            if isinstance(v, list):
                return [fix(x) for x in v]
            if isinstance(v, dict):
                return {k: fix(x) for k, x in v.items()}
            return v
        data = fix(data)
        return json.dumps(data, indent=2, ensure_ascii=False) + "\n"
    edit("res/raw/feature_switch_manifest", patch_feature_manifest)

    # 9) المانيفست: cleartext محلي، وسائط حديثة، تعطيل الخارجي الميت فقط
    def patch_manifest(t):
        t = t.replace(
            '<uses-permission android:name="android.permission.WRITE_EXTERNAL_STORAGE"/>',
            '<uses-permission android:maxSdkVersion="28" android:name="android.permission.WRITE_EXTERNAL_STORAGE"/>')
        t = t.replace(
            '<android:uses-permission android:name="android.permission.READ_EXTERNAL_STORAGE"/>',
            '<uses-permission android:maxSdkVersion="32" android:name="android.permission.READ_EXTERNAL_STORAGE"/>\n'
            '    <uses-permission android:name="android.permission.READ_MEDIA_IMAGES"/>\n'
            '    <uses-permission android:name="android.permission.READ_MEDIA_VIDEO"/>')
        t = re.sub(r"(<application )", r'\1android:usesCleartextTraffic="true" ', t, count=1)
        for comp in ("com.twitter.android.DeviceRegistrationService",
                     "com.twitter.android.ContactsUploadService",
                     "com.twitter.library.platform.PushService",
                     "com.twitter.library.platform.TwitterDataSyncService",
                     "com.twitter.library.platform.PushReceiver",
                     "com.twitter.android.loggedoutpush.LoggedoutPushService"):
            t = re.sub(r'(android:name="%s")' % re.escape(comp),
                       r'\1 android:enabled="false"', t)
        t = t.replace(
            '<receiver android:enabled="true" android:name="com.twitter.android.loggedoutpush.LoggedoutSystemReceiver">',
            '<receiver android:enabled="false" android:name="com.twitter.android.loggedoutpush.LoggedoutSystemReceiver">')
        return t
    edit("AndroidManifest.xml", patch_manifest)

    # 10) رقم البناء يرتفع، والاسم الظاهر يبقى 5.75.0 بالضبط
    def patch_yml(t):
        t = re.sub(r"versionCode: '\d+'", "versionCode: '%d'" % version_code, t)
        if "versionName: 5.75.0" not in t:
            fail("versionName ليس 5.75.0 — هذا ليس الإصدار المطلوب")
        return t
    edit("apktool.yml", patch_yml)

    # 11) نظام الخوادم: شاشة قبل الدخول + توجيه ديناميكي + مدخل إعدادات
    install_fox_servers(root)
    def patch_launcher(t):
        old = ('<activity android:launchMode="singleTop" '
               'android:name="com.twitter.android.StartActivity">')
        if old not in t:
            fail("لم أجد StartActivity في المانيفست")
        t = t.replace(old, '<activity android:launchMode="singleTop" '
                      'android:name="com.twitter.android.StartActivity"/>', 1)
        # انقل intent-filter الإطلاق إلى شاشة الخوادم
        t = t.replace(
            '<activity android:launchMode="singleTop" '
            'android:name="com.twitter.android.StartActivity"/>\n'
            '            <intent-filter>',
            '<activity android:launchMode="singleTop" '
            'android:name="com.twitter.android.StartActivity"/>\n'
            '        <activity android:exported="true" '
            'android:label="@string/fox_servers_title" '
            'android:name="com.fox.servers.ServerActivity">\n'
            '            <intent-filter>', 1)
        return t
    edit("AndroidManifest.xml", patch_launcher)
    edit("res/values/strings.xml", lambda t: t.replace(
        "</resources>",
        '    <string name="fox_servers_title">الخوادم</string>\n'
        '    <string name="fox_servers_summary">اختر خادمًا أو أضف رابط سيرفر</string>\n'
        "</resources>", 1))
    _pref = ('    <PreferenceScreen android:title="@string/fox_servers_title" '
             'android:key="fox_servers" android:summary="@string/fox_servers_summary">\n'
             '        <intent android:targetPackage="@string/package_name" '
             'android:targetClass="com.fox.servers.ServerActivity" />\n'
             '    </PreferenceScreen>\n</PreferenceScreen>\n')
    for _rel in ("res/xml/preferences.xml", "res/xml/logged_out_preferences.xml"):
        edit(_rel, lambda t: t[:t.rfind("</PreferenceScreen>")] + _pref)
    def _rewrite_hook(t, old, reg):
        return replace_once(t, old,
            "    invoke-static {%s}, Lcom/fox/servers/FoxServers;->rewrite(Ljava/net/URL;)Ljava/net/URL;\n\n"
            "    move-result-object %s\n\n" % (reg, reg) + old, "network rewrite")
    edit("smali/com/twitter/internal/network/p.smali", lambda t: _rewrite_hook(
        t, "    invoke-virtual {p0}, Lcom/twitter/internal/network/p;->b()Ljava/net/Proxy;", "p1"))
    edit("smali/com/twitter/internal/network/v.smali", lambda t: _rewrite_hook(
        t, "    iget-object v0, p0, Lcom/twitter/internal/network/v;->b:Lcom/squareup/okhttp/j;", "p1"))
    edit("smali_classes2/com/google/android/exoplayer/upstream/k.smali",
         lambda t: _rewrite_hook(
             t, "    invoke-virtual {p1}, Ljava/net/URL;->openConnection()Ljava/net/URLConnection;", "p1"))
    edit("smali/com/twitter/android/browser/a.smali", lambda t: _rewrite_hook(
        t, "    invoke-virtual {v5}, Ljava/net/URL;->openConnection()Ljava/net/URLConnection;", "v5"))
    edit("smali/com/twitter/android/browser/r.smali", lambda t: _rewrite_hook(
        t, "    invoke-virtual {v0}, Ljava/net/URL;->openConnection()Ljava/net/URLConnection;", "v0"))
    edit("smali/com/twitter/android/TwitterApplication.smali", lambda t: replace_once(
        t, "invoke-super {p0, p1}, Lcom/twitter/library/client/App;->attachBaseContext(Landroid/content/Context;)V\n",
        "invoke-super {p0, p1}, Lcom/twitter/library/client/App;->attachBaseContext(Landroid/content/Context;)V\n\n"
        "    invoke-static {p1}, Lcom/fox/servers/FoxServers;->init(Landroid/content/Context;)V\n",
        "TwitterApplication.smali"))
    print("اكتمل نظام الخوادم: شاشة قبل الدخول وتوجيه ديناميكي")
    print("اكتملت التعديلات كلها")


def main():
    ap = argparse.ArgumentParser(
        description="بناء تويتر 5.75 المحلي من APK أصلي تملكه (xxxxxthefox)")
    ap.add_argument("apk", help="مسار APK تويتر أندرويد 5.75.0 الأصلي")
    ap.add_argument("-o", "--output", default="twitter-5.75-local.apk")
    ap.add_argument("--unsigned", action="store_true",
                    help="إخراج دون توقيع (لن يثبّت حتى توقّعه بنفسك)")
    ap.add_argument("--keystore", default=None,
                    help="مفتاح توقيعك (يُولَّد محليًا إن لم يوجد)")
    ap.add_argument("--key-alias", default="twitter-local")
    ap.add_argument("--version-code", type=int, default=DEFAULT_VERSION_CODE)
    ap.add_argument("--apktool", default=None, help="مسار apktool أو apktool.jar")
    ap.add_argument("--zipalign", default=None)
    ap.add_argument("--apksigner", default=None)
    ap.add_argument("--keep-work", action="store_true", help="إبقاء مجلد الفك")
    ap.add_argument("--host", default=None,
                    help="أصل سيرفر الاستضافة الدائم مثل https://username.pythonanywhere.com "
                         "(الافتراضي: سيرفر Termux المحلي http://127.0.0.1:8765)")
    args = ap.parse_args()
    if args.host:
        configure_base(args.host)
        print("وجهة التطبيق: %s (استضافة دائمة)" % LOCAL)

    src = Path(args.apk)
    if not src.is_file():
        fail("الملف غير موجود: %s" % src)
    java = find_tool("java")
    if not java:
        fail("Java غير موجود. ثبّته أولًا (مثلًا: pkg install openjdk-17 في Termux، "
             "أو من adoptium.net على الحاسوب)")
    apktool = find_tool("apktool", args.apktool, "APKTOOL",
                        extra=["apktool.jar", str(Path.home() / "apktool.jar")])
    if not apktool:
        fail("apktool غير موجود. نزّله من https://apktool.org ومرّر مساره "
             "بـ--apktool أو ضعه في PATH")
    zipalign = find_tool("zipalign", args.zipalign, "ZIPALIGN")
    apksigner = find_tool("apksigner", args.apksigner, "APKSIGNER")
    if not zipalign or (not args.unsigned and not apksigner):
        fail("zipalign/apksigner غير موجودين. هما في Android SDK build-tools: "
             "https://developer.android.com/tools/releases/build-tools "
             "(في Termux: pkg install aapt2 apksigner zipalign إن توفرت)")

    def apktool_cmd(*a):
        if str(apktool).endswith(".jar"):
            return [java, "-jar", apktool, *a]
        return [apktool, *a]

    work = Path(tempfile.mkdtemp(prefix="twitter75-build-"))
    tree = work / "tree"
    try:
        run(apktool_cmd("d", "-f", "-o", tree, src))
        yml = (tree / "apktool.yml").read_text(errors="replace")
        if "com.twitter.android" not in (tree / "AndroidManifest.xml").read_text(errors="replace"):
            fail("الحزمة ليست com.twitter.android")
        if "versionName: 5.75.0" not in yml:
            fail("الإصدار ليس 5.75.0 — الأداة مضبوطة لهذا الإصدار بالضبط")
        patch_tree(tree, args.version_code)
        unsigned = work / "unsigned.apk"
        run(apktool_cmd("b", "-o", unsigned, tree))
        aligned = work / "aligned.apk"
        run([zipalign, "-f", "-p", "4", unsigned, aligned])
        out = Path(args.output)
        if args.unsigned:
            shutil.copyfile(aligned, out)
            print("تم: %s (دون توقيع — وقّعه بمفتاحك قبل التثبيت)" % out)
            return
        ks = Path(args.keystore) if args.keystore else out.with_name("twitter-local.keystore")
        password = os.environ.get("TWITTER_LOCAL_KEYSTORE_PASSWORD")
        if not ks.exists():
            if not password:
                password = getpass.getpass("اختر كلمة مرور لمفتاح التوقيع الجديد: ")
                if password != getpass.getpass("أعدها للتأكيد: "):
                    fail("كلمتا المرور مختلفتان")
            keytool = find_tool("keytool") or str(Path(java).parent / "keytool")
            run([keytool, "-genkeypair", "-keystore", ks, "-alias", args.key_alias,
                 "-keyalg", "RSA", "-keysize", "2048", "-validity", "10000",
                 "-storepass", password, "-keypass", password,
                 "-dname", "CN=Twitter 5.75 Local, O=xxxxxthefox project user"])
            print("وُلّد مفتاح توقيعك المحلي: %s — احفظه ولا تنشره" % ks)
        elif not password:
            password = getpass.getpass("كلمة مرور مفتاح التوقيع: ")
        run([apksigner, "sign", "--ks", ks, "--ks-key-alias", args.key_alias,
             "--ks-pass", "pass:" + password, "--key-pass", "pass:" + password,
             "--out", out, aligned])
        run([apksigner, "verify", "--verbose", out])
        print("تم: %s — ثبّته فوق أي نسخة موقعة بالمفتاح نفسه، "
              "وشغّل السيرفر المحلي قبل فتحه" % out)
    finally:
        if args.keep_work:
            print("مجلد العمل باقٍ في: %s" % work)
        else:
            shutil.rmtree(work, ignore_errors=True)


if __name__ == "__main__":
    main()
