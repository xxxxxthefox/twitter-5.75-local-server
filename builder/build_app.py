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
DEFAULT_VERSION_CODE = 4040016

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
# مضغوطة حتى تنتج الأداة نفس نسخة 4040016 من APK المستخدم دون مترجم جافا.
FOX_SERVERS_SMALI_B85 = (
    "ABzY8Lw+r50{`s24RhN#mNxoVR6Skqb?U}80r1nko2tZddc2eFbj9i3J4xPh(Gq2ATNbq><-{}9|NR0aK@uPUf?txHsJC_;TND8t"
    "92}g_=luJJH{sXwD3~phllb0WE`B(h{BSZ|`f)s2Z*G>0>14iG`OC@MX?TA+55JzqLG%zr@oDkBpFXcn;>|jUCU5`8fACM2{_6Jh"
    "-Oc|5)9j;g6HSB3=gL6jvCltzUXlO%+ayl>BpoJL&SLz9^dFOTw0Q87p!}3f;_ol7{(k-P>~iv-6XUDpqp1f1hrFfnORv%|9pi6#"
    "K1817H+}23m+wE|p*~$|J@_hrkgR96i15-U_d#+OrVGmcMZYx-S8)<;rb!r0{$sjatQN_Oqi277UQO_SCsA;_h!afT2_$bz|AwCl"
    "Ccw#lOTT_<P9BWsm<Bd|Xcc@p_M^yuoIHT%>4({b$Y=A#a+!U2Jo6Jjec~+r{Tdkbp?JMXj>B}<(gzg#ef)wUPGyd6Z8ApVWQ<}m"
    "P&^q!XELuUlZk?46RnOP!o`gKsj}R3x|Io-*`LUN##hs*{^q#-eme<Pvq?D=HyPM88Hf4JW`?jW<~N)9ZLT$$^bZ+traYdrDP?ko"
    "Po-Q6SPp<F`)#p$2>%R@^P}+Zwei<;fpj>2QF*ao?;2)EkKyX!sPgWsBwDO)e|mOVo2$vr73Jhzg=_8ut8&y*{=;&^2?At8bVDC4"
    "&LJS@u;ARY+b{{QErtpYizwM(Nl_z1KGowF%V2ez+#NkDSol7C2#%v5-YoG13Q4e-AKwPq0f+e1;3>?mfzM6emW_?S1tjB7@BHXx"
    "a&-CZTs;AQH9KCclGEiP0d_hG^8d!y`J6uSHH^|Hpg)^M+41KD8FCovrr!sKVE_*mgKw7PC57~;y&|VC9)nKD&B&5&M!}P0FUlQZ"
    "-r(iiRnV|xK0KtH^|C85=e#>ik7aQ5tWMGz@7dfraY{+Kz;y6e_=-#=9sjCVo5gY#L_Zax@iyoor?c~)v0Ju(K=@+RR_3xV#$SIZ"
    "c9ZT>&JwWt87C*Q&HhV4hC*aqmNFwJsoS{3;>;rE%ocw(1xI<#96ggcdWA6XG3_P~R>pu2rsObK?8=klBs?Z3FZ;yeXi}Wqlqi;("
    "DE@kl8TRP>StI|jXNIiDl%1J5M_~5M+;ru~S9<)Y+!dhM7Wj>C3*hzz8P$D(H?rxfr<#P>U&PX^b}5wF8FzD6{;nlM$r6q}>WEP8"
    "60ktQ0>S_OYeMcf@r`IffvjEY$l3-iMk1L?!IZM_ahyJuN_TAZeBKzgX{SGsoBqIeLHb8)!u)DxzXjQE%%gD5e1rXve$mgy@R)D-"
    "`6Kxkt$aEY<||J1t@&3Fm}C~4RJSm+j)Fi@Yup9_+pP_5E;%>-`>zHGq`I;-n0yac-k@FfKH=qn6&Zv$z28D2eQGaG+*Qg2llT!!"
    "k^9O2!AqP?X2C<S4A;SIa`SlL>+hYf+54nq@cON`*1gs6{w(H?N6$Vs8KI`Ri|x+Gw%Vu)jb^IYl7Rh96u4UxWq!P>8QoKklD2Rc"
    "GeW8+Dfe9n2+SHR>6DI*ugD90_h!yb*T|G!e!8spP^ev&KC|Mx^>0czseFaXoc`hYggApU!5p`DJLg|);diD(b#^?zJU@T;`>!9a"
    "Km7Bzi?jNMP5u*)gJ*h@d|4#;n4jR|8HJ14iN8tiPL|>AVwDX`$6$m-zS4K+FW+9jdU+)s;4VqlXQ!tCIwuDHKXB$cw#B|z=%9Xo"
    "@#aeQPE6YCoV1NIe1Gxt<<*Dx|GfVF{ae)>V?4>o|8jD>NbWW_8~l3AJV~%hPRM3{CI2ON0ol}?T*ualV;wKUslPnVCUbi4FIIHV"
    "PyQzkSE_YBgiHK$8BA{cI5-o_!~s3?K<s!B=pKq4({*!GW<P$RSX^7rX(!(<wKK={?J|5vmaOGo<ECl?!G$ppfi(<VmOH1*z>l&~"
    "UWJ?0><a%mIC`6lh|~ORoSu`PUz48%8^P%e5Gei2vKJq}z|=VRr+2~YMMSB(2v6VOlhaB|Y`oq|lFou<kOUv1AUI;jt9kE0eubVT"
    "(c?89Axf^D&a1rmis^<$);_JaSR7`W>mXnI)K8{&{t~aMy6(xzN#)VM@J*aQR=VV>H+Jb8t3Fq(FZenQ*2yAV)f7NT19s($gaHu<"
    "yxQgfAfytzIqN8x2T_2{zti7}fBxdH{M%G>$2;{pnEROeS9d;EiOOeU#rddxQu}fnwI4!OtYI}Uh~_@l93+fZAMN-B(dLdcCide6"
    "elU#MDCrP_{`13xez{!IQ?S8z<>@c}x|KOr8<&06@ryr$$EzS=#=yT1H3oUr@rwoi+{XlDM!C%Ys5ex`>d?|1xOh7;y5e6k2c}k?"
    "%KphclBND_TKWsEjJHY$6DhZH?kU~pcfs_}<Eft;3i4}>vKbU<F_366^T5Y9UvQl)?gM<z@7LFImq}(PN$kf|a>W0Q)k2Zc^RY4b"
    "xeESOF~UqB_WERVj<4}sqG&M-%E{8Dq8-dV<%n|bCTnGx(nJ1G#BH^u%khgSAoCEqW?IWAN;H$1uUWf>pv8Z~V!mO?SJ-lO_zu2b"
    "B!zROxG7Cnb*lovT&t#Ay;n_7aIu;`zapEzXH8Fd(emQP^kp|I4FtE>ji;#(;b)>t3fxSHQ;6M8Zl;PGOXZKC>|KUnTyA)87hWzl"
    "MFS`Ud9uuicyp7<m7~jE(_p33$X2p&l~Cr<CHLxT7JPj-@8F8UTfa=iTVGXCJ<h4*DwAkfo-JQdbt(Z}^Q%!QubdiQgcT-lcK4Jq"
    "Mx@9!qu+(q6{DI0jT*h(bfU*EmUw>TpYhSNPuiADP18k45;29fEG|>zGR4oY4XymAn_9k-U@V_=6K5Gp{7hs%YA7JnB7U7ZCBjH5"
    "vk)({P@Qpk!w(K<_yOe|g_tV}Fjo|;ZKo|dQq>#JZ9%(i3H3{r=6OgiRhOOdO?Ael+gajYu0AL-SD}P0SvPZwEU+8?g&sc@Y7NRS"
    "^n#1U7dp)#ZGWK$L?x2jy<)9XeeDCQ)xBRbG^boN+yJRwUYu~37ZGbVWROd6UOWMd$uDvh?gi!4m*H)=NzGlQi;WrDHoA`1!MVqd"
    "4C=1nHR$Q7r0<4ZS4I3b+i=0`iO*$iDDnqlEEuOrFuNv1ujyCJ)U$hT-PT&eTc1a;>svaA2{+Cj2n{lp0g*@$0D&OT5|FcCx+HTr"
    "jvrUkyC_^O{uRt7B+Aguo1SfU7IbWi4wR%^kwqV;!n)?HD=w&-n#VF0crFUPF=`cLWTrTqo4PBMzHotSwZ>DI13Oij40?9elH(*X"
    "k`%!+$pMrSMdBB2b@KY;mlTQlye$Fjh6}T*J^7p=Wp@?vt1u#Q_kRUPgD=!!v@~C4bO@_`*4?9YtlAp1(6gBk3lPOvc;y?pH63=Y"
    "r#Kpn8(J1|K^`Y=zAgm0wr#3pG}R(LuF5NvwmjIalmDQw99hZNl(S#iOiLpW<xi(rJ4@ozm)Sp<7?h5pBYQ!Ma{+9xDcMeIy7}MY"
    "SC1ba*TUobN%|tC$I9d@4h@kPz^bOw7rSFOmQL8u)9>cq;JMHX;ADC44>ms&nYjfVSVsCM4{n8qVSJkA2>$rT#rvzvcfVrdUA_Lt"
    "_2sW0&MtXjVXK6N#R?0X@f!y$B}i42m-4U8c*xSJkxz1OkjpQlt~gM^$!ICA29t=dRF53dEH02gfAMvVm8(Uvd@RpqwT#rrGTuH_"
    "80?(P;wPd01b|{{Wtjt0Wt!URhM*p(bXDYJ!;i79%WNj;dH5xjcY<?JpLz9S!-@dWL{77>D-T9(x9l3VygISCXdSb3CtsFw;i+8k"
    "*mZNWCazoZ#iRPTf~mBOCDxYh2(oHCW_qu}5F5lRJg*P$e`gZe=qJ(z6LPqJN!}LxFMcQ%tWx5gaJdtXlqVec%n?V-5l0SB2DhFL"
    "@70}JR1M;tT0B)<rhEtSo^e+oSgCeET`z7u&`e)0Fi36`w~&)-&_M4tV&ut@{P;J$>Kqg7#-INAQ&oEZJ&pcE&6n_-4GB*xS=o_W"
    "4G)gSTJs@NdGkJfwKy=(#v`Fp2fbnAk&wApkSHF>U(l{qi$@|c(>Yu`Qdas5Tt^hNtxVgrR7#9K>)`KW^J9iJ)R$OC{D9xJ(lf&T"
    "XchG}t-euT;JTVo-x`&Dsn%kMT-QWHvNek_foIfa6=+!?=3F)_uO6hb45|N^Zt<7k=FbIDnZrL9Y;M<OUiwq<(g`1KqeFXURo^qZ"
    ">3f!1-!mANv6$Pyoz@k;tWwkB6h0%<Wpi&fFZI28x})Xm)xQ)8wj`aCs5OizVpX&jfoZd%ATF2L4#h&v&}yX^+I3#}!(VQKLgot<"
    "q}*CiC`dVd`4Zf%Duy-gtOKCHc8XzMW};sAT2LlGmSRX(=IxX@Gl%JN6W<9rGNqV`BgHu%bt>+Xd!S(mv3!t{d!+mU#^w)3q`FF7"
    "$6^(1m(g`xk*?!9JaGVj-?^wE$+<EC*VM@+mt19>P^?rmlyl{$&u4=eOo6QH4m=%pFO(sB*JStNMtr>~7gN(a-Kka{oI8_+&5inf"
    "=mxsF$A1SmS4kLQ`ZOsXl_z`DqN;|^@+k1`y!I2nzBitw+?#;e8_%lljb{t?#;ctZhu<5jYBcPP=ScU)?V8fiI>^xAex{BWf%o}D"
    "7E1y&med?%<0CV!r1Xc&OK}`|;zBd_6aIPMvvk>U2gRF0d}>FTBZV|6!a~KMwj>GPhF^$RAa0%f$uSIdt_W1!v(r;Wwj?PJHf3m8"
    ";VSVLE5;plen-+k{&zzni!!H_C1y~&nh`4FVy6-jtxP*lVk`XWh~o?wDAwl;nCfovJR_Kra1!>GCy~<y>aelP<h*nBkGr6yvk$a%"
    "cv=dB{T5-^^&`F%R{rYo%Uuu!B(b^S$XR0@x!NkMx%i-^^Y)it{KuHUB%Z8-WXp4wr>L4U5wacU87kdX^ec6sIn*AC<pH&XV$nY)"
    "V?l~2jA%rRr0);5r*?Fi6k==6U|7!gigWA(=j;d=$72c^943LK_^ndCY$*8#%hS`}-@lbJ3qxP}bipO!fB-XHS#=*0ycHXZzeRW<"
    "({S0DN?TBCYg=M=0C{a2L$!Ff0#FvMvtDx-FgaB&XwrQdrIx*_OQ%HDR93~I?BPhzI489V=`lr+)J>wxn|}}Eq^$+Sg@8R<Vk)G8"
    "XUTM|PIjZiQ_G=ad4BaWB0-ZpInd=9n=z$5zvcXT7>+#IT&WfINudu~1DgU)&1K=TwT$_$7L>km753x*?KpFMpu5gnF~OYB-Z(rM"
    "Z*HoPUL>)>RW9CDZCzOfdfAV!K<US()Torrxr+H2!*5Q(R37gKWA|+8jU_2s?~*t2E>(-g_?WH1C_+<jG~vloA2{=R%-JD328~X~"
    "nO6H=YE0!ekW7Wr1PNzW8l|JnEG;`OW)=X+4O5>n<J1WNcN83HTa7$F>XV$aILCA9d8QfBjPFB|2I;9@^i}H>67lb*Q^9W#rD3Oe"
    "*iiUlm%bMO)r-F@?r+)Yac@UG-tMm#CqgQ6W0-x$xQS1iS7GUnKv~VMg;Xfg5@2$pz30_K1|4B?v|D2nI*g;b)&^3A0pPVeP~uBM"
    "=D?Iz9{?TP1pxH*7o^8wt44a2Ji^(yTb+&k4t2*tfp1W)22)*J{+4u09u%b!R5+76la+7PGx5CVG>u<~w+18!uyPtIXPy44HWY!u"
    "#>}A8(v1;D$x#zpM?MrVWVkI(z+udyti8*;iZ8p&@ntJvK_TtSm(g(n8x}-c@L~uHiH-#(R4L7npr|90|E!A4qwJcz!U!O{-e3zZ"
    "3&pxjPqHp>bEAY0HhK6K)2)L7S7}Pu&!WQ9v{~+s=yFB0ydmg(OgZq^{y24Ik>^3?LMdT!jF6R_B3~uP*G5OR-Q?AFv#focN%Co}"
    "8zsb?IaK2nWg%Q`Xj8lA%TQOjS*MSc(q}fnBsJ*62=v-T!d|BKOtE9u=seBV9Xm!%RF@Z)<EgkyQx=?$arE_uzSO4*6AlKB%xeKg"
    "izTt8md;F>0LK+uIx|Taq28B4sNq!9nks7qdKwvfeK~XXC37wRKL^spM9+#}8zus3Fhzg{W28xa`B$NI1g!+VL4aV?7)2J6=Jcr%"
    "GC(szh7>z<hX@%RJBmcXmuQjDL`tgqKjVX{>b8RvVyQh;eGR^$Owg`YTj}?N(*`qY1=l#7wj7B4iF{tV%?O&HF(O>rY+X%lPRX`G"
    "I{=l_y}<6Zk#Z8oK-((^;DsW~-sVJ;ZHh48B!?$foSyu3mdO5r9qb?2*Fy%k?jVC=?<*qYJ8gh1MZ1})0yl9`=Na4wFm1Tw1L<;s"
    "QkzknOsG6Md{WW&bJmzE&m8*7L!<fx+9kkst0^!#vDX0T%R*XiSM(X}XgOd{*4n+nti4roo!UgP8BZt0{VQ+P!`VHY-NV`4{@G;{"
    "IFS-5gU#PWOj)R@DF$j#8MK5(UZh*x{=(uz+tcy)aL~bys5-Z!-5vW6!S7fQ<N`o}&m2a#rv!ul^uMm&{rZw5jffESctAZ#1JDCV"
    "Z!3^q(mtW?DyrGxsoOxXPu=~S;D86Lj|WV#gW4AolT$d$F@(-pu&El~Up94)F9MMj>1XUch-44M%{>L2EZ4>$Os?}j6U^PEgfw7F"
    "4;Vm$X(Q@<4M(X7%Agt6UXP_yX?3x})7CoYqLa^vG6tAK(bU8g>f;748O1mwg*syVCHaCh{0;?ZVsf15m46>7+(LPR!dfv6EJoFY"
    "Ex=7w>!x!TArGvxyC+(zC%P^!fo)9GVIB6c-rq#9hFK6#qeaT;8f$^$tz{rwR^W)@*Dg=1I*PNSg`vjv&2**BK)klCV;K>#(a}4f"
    "i4>Ze5a4r0q21~V+zUliTkjKylTZIwr*(s7qrEL7#}~PP4HBDfy+mLOr6tvWwaY63bOn=Hx0_7!MC!w;lgHBDnSb}=yK2u-dD<BB"
    "xO`A#C;?;g<3Ck-2!xB&$6vV(3Usr)NSlYFML=;yLg^I3by5mm;-XRAEgDEGfc879fyO`)%BIC*nIb0H0(w&17WH*oc-zF+6JE9S"
    "*tT@kn6h?Z<`#P|)G*s=2ND`zDKhOWQ!}5AI~pPs3;m*54xMJI#R*KwESh$iwLhCFCrpR3r4S$u`X|cqDLe97?|oNc2?>=sK{+TN"
    "p9aWL0Wi?ItsSfuN%oCDdRC4JiW-mLc-B`3zkI5GAgQS4bZW5%UDf+a>{?UbY_`m*0&TgHtFV+N6{rwXR78;@pGt}-ru_RE7p~=K"
    "rTLjP<DE9VlPd7rQd=6_%|AS!{E%_u%W1NBSR{`>f|Hos3O}4pemKdnb89Tje*;hSB;KrpXd(jWJc+|igje~Q8|j2Rn;rhYO$seI"
    "#$Q<6ub06+)_LPn3w~GxUrztP|MTO!)j2j!{(MVJidF8mBCqgQtB{;PEMf3F%HJmOBYyIJ@^<Dg9~OU}mY<wntftE_#>c3DNhLIU"
    "Ah^Jj|7=<}Ilgz{mk<6uUisBD3W8Ni_>{oqAgNuYHJi&7UJeC}O&NKL=@GwK`nNHjPO9;xyo2uq{QGLNTnb0a=$Z4@d=V^XgdpiZ"
    "@UJU;)Z@ohau*O`mE0}jAC0r7rP9~tESRxRTpEn2SdTWO=jnv%@C~mN1SO!vI$UsF35DI6YD{_jqQ&B*$4r1JEIVXEM>3%rm9RCk"
    "<#u+Mar9B0*|n%duggmOczh~x(Tv8Uf*EfS-)Rv|B$SNyQpxyk#nKH4|GrDFocNU=RU%&{V;$twU~&o-kc?gAl<~a?Dpa@#x(KQc"
    "Wcpi9sQ66tDt~zsVjY*Rg!e$|$+_$-{Ad}57H4&lg&j0BaFB%uS-2fp*hgmr-;XTpqqKpMWg+H_`69Z1AH+dYO*$GxG6FcFXoT%W"
    "Bix2)q%oY=3x65jUed?+&6dUUz1{e?K{m~UH9M$ewE9R!_>?81g!_NG6j06Lspi%NCCvaBg=%^Cg(6|W5$7wUrEPvxI<KqUFxW7?"
    "BmI6*@r)N=&BQepy`;7KJdAWCHrY{WH)`HJUF1$^i)>`T#uL!WyG}RP6WoGuyv-Gb?ibf&g5^H^ZE`yr>06Us<EHFbw%N`&@*jds"
    "ht|ugk?0Aqn%<yG1y6$rx|3p<&o-oa7{dGuUV0tBm@VS_MI0a1U){&jg(GWssYUerVjykKXr;|j`oKM=PlRv0AR;Q+U?l25A+*O7"
    "n%)J|KVL4FSC}4~I2g(>Fgp>->|!UN_I3g~*a?N5a1}<$!A2OtMkrcnb+Hl9_i7_h{F+WS0_q|x+iB-9J}$q6vw(I0?yrzr8VY#@"
    "2944Q^ia1u(dl+bI<=;e#&x1sYFh3Tdp-!8X7wql{7kXu1Rr<pG)w4leUAxJwN7@UwihL~J6GFj&$JQLcDIkxg}!06eJ=^J7kawe"
    "N&Ph2tDojU{VY?i7WYB8`5rV-$r~`aeoRRgpMAO<K~w#7DJ~gL|Dr|LtHtdK8;4PlleN0Z|1SST{`>p`*}@;nKmL^uRHt%z@Jypm"
    "&V|`QQ?8B!TZ~iNt8Yf{HVxQA@9we(9H3vnJs@2TCRDju!>-ExItp)sTq6Av52xbWT~vJ2Ks{7^b9@zFi(0KI_0$#plq%OrMwaXQ"
    "_@M7sINBUb-!~1bhk9!s^!@D;WVibMUXo;w9Py@Mcd>-5_Lh)!u!I`3w7x@oXmvJ*CA9yB5QIGpA*-7qq_0w1x%Qp!&eOGhOrGp!"
    "c`vl1H&2c{;i!Q8wuI|t2WM)N`)Dy87=SHZgzZWfp?>LN?GBTfP;5nQU!Xje(2j5}f9arecE)g{W4qG4u_ly!zC;UB<eveslMNoc"
    "xxnH_H$p?*7>^YxrMwQh6Txh`%sU1Na@Q1gd^=^z>0}s*?bS8ldZLz6qa=P#6l82yENH2m+XU=UVIqQEAV=~C9LbUV<6w!u63niN"
    "AW=dFfgIftJ_U5g8U<j_9cl!7G!feOV?gdb#VO#gBo3G4X1mLyldz?C)923{!-li;hdEDwU{RF*2C~omN%k|y{_1AGIoXfw8>W^0"
    "K$Gf+rdj<E&!PHR{&G)-HIkmIm$O+g%P|k*$qb(|e8{?b+qy%HNY$IRUN_+Ob-Q(g27?l&taf6ocSRDfm2&=<#SAm?>4(sdiTZ!<"
    "{~3J1CqSXWl~X>)g5e5lGDIj;n<O#sY$cf-Rkgch$|N>f_c9`PyGOL8Q*9agvq1~IP#5nJ^167B?DpOxdra?9i2-#U-mm@0rx)Um"
    "Ttu@)yk7c`@1j`{QFA1n9`Rr8L)mLLABw<#^7#kBZvODR{s6Z-{~>&c4eGE@y!eT_X#V=9b5X6r_U+<WvY${c>NMpB1_h7qz2Hv*"
    "U~j<p0f1f)JJ{Y*6gEDq3j}E>R9hkO^lO%?19xbB!Fx2y7%i61e-III)M!Q5?2gjF=cbsUt20sGW~{Yxq%=}<JjHrKdWM>q;5V{C"
    "KlO5_9N0*cjbK+cf(>j02V)~BVk6j=jcB7&L#eB?jZOK^l%>N7`V4#CgyAyqS1Hz>K8GK_*sRY!%G)FQwOL7_{NN2+bxXe62$~CT"
    "BrxR&iC2f7w;;TDb*Mf@F-Ig@9WvR~Atd@He-BX)Q~3_&JLdDrF~7we&Tqx1%Wn?yMJ!W&VfkF8GXdW@)Iw0?(8!E;Y+wcX&N*}T"
    "zqir=ifJ-uDSHRO<b(pknl?LIvl7=SzuJbQ@8h%o;+M#DBBLPwwNi6a1W{~qd~JHQ3Bq<vDViVyq-oMUxL+SHL*m&1&p8U#{LdDs"
    "af88fLltb7Bf15223)cO+M)q#+(%It%7LrA*a(4t6A=@?qOuE=#aw_3A}E)QU8kv%&Fcs9+%o<OkUuHHca=xcMEXN}%~+*v(bgnD"
    "!?JhUTlUVuvOie%2g_c=vPXTYOr7t^vgb11EwfLhsk4O&%It$NOfqO3EPEZxUIoW4h)Agc{?|nw_SlUiDx~XDW#M!UC0Zuf2CIYJ"
    "vO3tV_W^9j`=HUNjmbgU5+_5|X<Ew~+2?n~hw$=t6-L21$>3_Am&4r?GL?7hb_Tuj_s`C7c4}w1?d=TryT#JwDlopoB=g1W>-U*v"
    "ZW~??o53AB&D_oNs*C-3LeRjRsJ20$#7(zbRjs}eBcyZ}bm0pk0*@}GDJN}Hp`cDZ*JW2=VXyr?;cfe#cpI*64|m1kuGslq0s53A"
    "d1K!d-k#kR#jzFM7ayDNi#{37-q`nr*ZaO8S(UGY#9u7qA+HPA?z$-2t+QeA7PdxvZ2GN0)00%%Q<7-=-=uln9yII7Yu*o_k^{N>"
    "VIOh)lyK+$IbJ^D<nuc`P%t}Ud7PAr_&3WyLkEYn<$D)DKOCy3nt*0Wm^;ZjJ9isKD%@fC=lvE&3Ezfa@M-N+F4-2aXTDhCr(2=r"
    "xAGnv<ACKu(4%F{_kfuVf!i!cc(-eSnI>RlhODUMQUehSQeCXY6vEYj!*@X=gzbAPLgRqJA@OB=hlcJZTAqoe*TA}tKx*#0DeQnA"
    "x|gvXn8I`%^+rBj+z#Gac6zj)=(HgnfcP{wq}2@_5GrMVJ(8azZOjd+S&h2E9dvWc!uG8&Avj!JVz<io?4niOZdwm*>k7QQ)Vc(%"
    "eYyml0xPM@B?w0L2d4wn{lV!gP|H_rYVRnPYqovWH+UDDJYUEPA^bk5i=8-zVgYyOm~mpDEpOkJG0<xH)Rf;Gr&>ngE4|?924?gt"
    ">N9}#&2J*fkb1WYhTK4NzzuY(8wf1X4noxqLgQ)d;HF<}iTH){RssWV<beC=F=dU0XdjVsAE!@oA3M3;!SIGt1`<?43LagyG@n{W"
    "CUqJYU8-!ToN;KOZ^;Ff!q;gRa|{01!QjGQ8oe?rec}7fYLy0fc4bxJwGv<WX7xk^nBYuffen_>`b@tleOTLwOipj?efJtVb{~U@"
    "oVQ$JYj0?0*I_nT+l}9;2}93kgK=W_2?2NB1Dad&pfyTP`rBY7xi`TU=35=?0ccKp<T|)p;$2HmmaHL5yMmw|Ek-yaDQkdDRkNAf"
    "OWoNno5|I)@0HD30pNh$0^q1hBgJKr@#0^y>NAF`mkGz!kOA5_1$M4<mfTKdEaPK<a7Ra>I#{a{(cq*z9FZqmrdg#X+=?_Nb|UO7"
    "jfFL!4};Z!K8VVlAKH~Wr|7`=#K^0i%Q=r-BPuV*%_Q0ASovmimj}mY9C)Vnl%(SUc}@Uxu<iSx-9?~Q@wR3Va*z!QITjN+COC_7"
    "$wm*BcQ{G~-`_1}!MpjKQ0DC800&41k-W9IoEbZ_llF1XNMrb4!dW2gHrh(!Sp)RXl%q!0Y+idRh<eO8=t74k&XwOeSjkV-1W3CR"
    "l5)2A>{AUpKlqxYm2N{A1UkKTo~fpwp)mTSQ`GS?SluRfIhh$yM2_31?l&#D=xK%9XANUtSmVhmc)oy19(csx@)Dl%?i&Xk?&Je2"
    "KLu9qzM4*!Ooxk@g7c<&cw^$9z+EBR?$l1o8tF)Ci)x7jj(IrOhjV>6*TQpMK*6^>*di$SLQA~yy0Yib?=LQXmDqu;xR2QFO~Iau"
    "!FDraakg)~Zu5VC@p_2adm6JZC*D(%o`=gYPupeX=C|#lZPQ$JJ@b>`YIA?@M~||S;CA8>8Leu9tG)$?-zO&QICT%Z_9S+VNoSlH"
    ")k8fq4tuCuiQm#Y*r5{NaXe;ooW@9(&1|j9eB14msoEh=^*hN@rIiaWm&>bEw+-U&6{4+3oa<X7xVs8?87{;=WwZ9FfrneFf!9pw"
    "X;l^|&d*F=VYYn5et^~Krq1^A3-+tAe*lASc&EgK4~zRC+$6um!^G!$B%eaH--w3R^_C^by19JT&Vp9@Civv{uDd$2Luj)&D@?>N"
    "KK(oX_cATz?;XEFTFRDqaE-{-D)@3-+^>4MW@+h;Q0UNv5FK8oD)tz498H;I0%Boy4r9h0TIghDVnWW0F6g3tqAqn(=sT*DLf?9w"
    "6x!!HDfF$>NqKe;%@VaT`%ypj5`D9EQeGeTS?4`ym70SFtCQ+8-`1%)=ujtB?=|}b*sOmB*tf=JhdL>7os_WCv(F1y7XJb4=p3~6"
    "bfZHVz;Ge>eiE#WC>W*;0PTMnfNL1v^ig_ZK_k}yO<^L>74?-b#byUXy@Q$lorQ@CfU84%=nx+o$BIXNtoSX(htLS|A=E!Ugq~u2"
    "$m^3Qg|-wQLWlU!e#VD9yXUSR;zL8lhtN>*A=D~9g!U#r<Qk}p+G%!)51HRle8~LP<3r{sfgMw$9hmF&X$NMuGJDOvjbhY@(kEr5"
    "Gf}$u0?g5U0n5;zWq*zbO9F1;4rnP#I|$P6$AX^+$@K0wauVXZV0P%MIAmW%*ERYG(kIkdQ6fVvo*qyH`(zN<r!{54>#0Az3rYwm"
    "_E|uly-SjHe0F*o`Cm?M7s=h`W`hZn_Zc`LwE9Z^!yH0rmV8+d<^0$>ajfHIIQ5su85vLS{l$us^n`#(aibDkI-;c-UqM=1AW_h@"
    "Z6Gr5pMykf1$6_bqJ%{(EJ_I<*$5)#x)zgKpZ}6XkJosKQ9}Px*Zoz%UIJY|vt-1$UG&H`LRP!3En*8q*dnL90zHh(0x8kM$nP%+"
    "euEG|jQLvnm~xjOk5*H(uK+h1`@+;9k#BU4wR9IH1(yps{7v{ZR|8TDKbXh$wjbx@=hviSb<$6+?))g2{f565M5N3()+451=gTdp"
    "v~#7QBAAzmqN;5tpHd2jC&iTOjWSoeF}x;obO6vf$XA&bd<lbQzVuko_~5{oa$eKrv0%1Hjx=WSBWXnuMy*)N1C3_^Xw8!jj!C*{"
    "cO(W`m!XRPwp;*an0rF;k21@*laaS)o<n2zo<l?IIRwvjompaSB2}UP(zd(XIY)GhzxDlrg+dh&l+IkAI+^;|^75DX-Bo34a&l6A"
    "_Ae}E^XIP3K#&Y%&UqFt)Vb>SiVX_BPJ?x7$CaB?zA4?RaLvEc?qYXaKY}h!%=ByDjT_TS8T9EoGU1ul68AXOolNiBNOt#3w}-nS"
    "J9qgF)?!;b$IIz}-$KeeheY66eG<od5rzSv(exOL0BBTjomI#;i1?+00hZp03A^~ptyYeCtLI=n6BFRJsi=!MKL{1I2kVMK=~+<j"
    "LHN8eZ0MvvOf&l}sQwYov(Kyv^Nf@K>Zd;t$e+#riqA&+q04-SK8q&J!$3cOL-m`G4wk>x%KkcI2O%Fq1DNdC7BgRS&U`hSJ#uBv"
    "SMzzHa$zko!NN3NV;Mj`3$wrYlhnaF`H=ZsC)vIfQz4JU{zEV;M`+iKvAYXK=sS3x?*4<>Dw)RZ)W3XaPf;mnd8;owMq;3<&`%Sh"
    "@BKf64De6p6_FtUUOp4QvqgH2XIU~6OEG2Ahx3T{278v>;H~m3CL<W4!{s#K<)q_qV0>|#qDiLGBiGW;&NG;8JiW`4D0{>@Q)Cj-"
    ")d5*_L*gFJkf>$#M@S*-E1{HJ??Xj<lDTlvXj?jNWkB-(x+?BsH4o3!k*nM%E?6nu05|}9^<KCpd+9G+pcN5@Yzn8*`?GyRp5d;<"
    "GFpq$UdPjJ-MW{HwRUV)s!z0Xx~5H_dq;zL)qvuol>9q}yr_u;%X^AeOLGP{r79CAx4iE|`Z=}B)&3?I&PqRvNWWPSPoqWZELR9Y"
    "G81cuLJ-x3ph<*aiN(KNA=uiW8b}D5g5Zb)c;;ntDkxrPE#l$X48WuV24MN#Voj6fwZ&R1YnajEvp-&}lIT&3qZ?CcG};UDcbt6h"
    "p5ktGv+-JtA}RtaT)e5gFc=(y>J{MgE?x&7D6B<cVGy~VfR<UfMgCcK8b|}qwuhv)QAl#DlZdX=>Qi^%?4j^?z1h+a3pxK>uuewd"
    "rQzyISlzP^9NU9qg-ur}*RD4bbOoUohslNT=Biu>&t{S#ym>Vl!Z!r>z0cqGPAwV2H^j*hkWGg0f%JN@>%-doGmM(yBL!{Mbk!y+"
    "J3Irf?c0Y?(s({kC@WxOH75Td_+7{MDcaqd*Sjby$i=!z#d_fJPXg`68O(fd{5UvjDXtBv3^6H<25y+lHXjSTUI<`2^6qQ9A874_"
    "P>PtNx1+AJ)*+O#(@@IDY0dq!Z3j+kHoj@+qH8M3T9$a^V0KM}a!oPkQLqqSw*DQbb9=6JkWssoQ6&3LA);z}4Wl*(-eL2G+q`=D"
    "9)GZ3Z5GQ}C7-`m!uOZrOM+C(Z{OB#KUn9~HCoUn3er~-#c19bo5{xIcb!dS8D44J<BDWxRiD{qj#lb!A|aNikfVi~D^KMI$X~C6"
    ")lAE6#vfI6UD{I$)U|DHyGy!i#na1qBw?;(^^ES*Tk`28{&7{geG>oNgK{w7CG)i4Uvd_pb;zx&(mK_oeLodxB#5&*UoNJ9)}_Sj"
    "g})4MFX=*ly8LG0x2&d`HAS-K9^kx^1!yTaLM+aGs%f+O)wFe!yB+J<v=Ly7m!sA%Z%7i}b7WV~boyP~Pp4W749zzk{hoUrP8$au"
    "7aq`Y<yyGu_GZ?e{G{7#!a6|l4hY3dffWV-<D~}FI5qa;0`htk<E5qD(7|dL(`IPU%zu2Bsqmy@2kGFoONdEg!IMx;HpTC@RfJ9("
    "2r}!-)fw*#A=D#o8x8BC>DxoMlaP%i{b29AO?a@E$+4ww6IQ7+Hf?!#qoZPS=nkUan8Mnt#uV*b9vuJj`F~Jg<h0_THapARlWURx"
    "xA;~HXPA0`OVxw;ebXlj&yz&^SOfK-f_>`f^sbFWb+9#P3_7pEh}_iw3VLTCulaORC{UeSpIGhF#M2m#x3N$?=ztq5sM$1jShKl?"
    "dOGjW<w|QlsslZ)D8mrp?ySpxr+f}PGJ49KZh>h81aV|S)jTjwAyIO8lMKiN<*+HpXVFvgzgof=wir{z&R@uU1&WYSkXyx4!Gj%%"
    "kX&*&mi(zMs4S=dpDG3q8T=LIH|RZ6!d_plu=rTaCcnRbOYl~1umTgzCbN*hSWk{tA-)4k=oLJRd;_2DMIb+A#Uebp=Yjm%=`0SH"
    "WKqVx#9V7v7D6r51a-_6nN46T$Y$CvBCf+|54CW9e9PdPTcDrMb>tW+!8y5H&4RD*<{~ZRQi>$MZg)JKPRB#56S0`ubfcZ!TsE%y"
    "vN1D}i%%;f(p$iKWj6-0nJ)t7>dCJsil}u%A61F&4|us03=99uUt&=`dz|>Q*`8owJ#q2uJX!JV4JMvVqe(oQkU_BM1=QI244X)L"
    "O0ttQt)9JHeKd3JFHd2l8lBbRfTtLA(3Tz3REV6DcDCf#Y$>&`>@pFuT|jBaiI70Td4+WY*^+bBTK6)Q%`^u~Wizeqp2OB5*D$1E"
    ">9najCi8R?MTF89UxVo;3DdI1#WWZMhh8feOm{k?Ak$k-$n?)MT?qcA9Z(%UsYh8PRC?>0NO=4rNdFRuV{5gXJhMY=t$mAiw2jEx"
    "!y@={`Un1>eTt>skaXhT7l%G=L-uKdg%;K!;)9-0o3>hzqu_A~xIIH9vxkSV1C^?t(Bq0Lw4D+rh&@Xzg?9H8)VQWDJGQKB-?7p>"
    "2*iUx98e%yJvsoJ->g8aQ3-Vyh<nkbx1G1KU6sZ@5=GGLwl`JG@md$R&pERW_rT#E81Npjd)x!ocXJQeJ???ABT+;Fet8pal3}Es"
    "HJ-GyTT46p`<8a^Qs}z)l^<1deoDqY$icznAl7`k%R&2lk%Pzp-Q}RY1v!XUb-VFzgWMS~h(NT*6NpZ0f#@6r;z1y8M<CkW1)}r)"
    "2*e&~GR_tR;#C+WLkdG@JYndz7KZLY7#@V-R)iry-G!n1%?d-4r;^oO7`o%9IovH~!Mpi91)%ykfGpI>ylFz={TfCjc7M8DByIs*"
    "z=Xo$!PnR}5at@Nah)IeB3uOQ12eQ_24PxFdF)?hO`o&u=?$L!(Z^?kkF|1Q1i5*HBG+L?lCBAH{zH)6O6trw3Q?^H)wbqRuWue)"
    "Wl}67J6mSt76h;Q#Cx+aFh&pmxTD9!R<j@?8ronaX$@P3fZIX)^;&Dc-a-34Xun(0excc2`}MvXR{-px{d!w)1>~4YLwW-M7|$J$"
    "qQ%sNVs>tHA(Q%v$G+07DnfLH+n8dD-b=aM`usymCbHI+!b{z2Gk-{d^P4|$AD{hK<=4&n>|+P{CODZ~ZG!ENCRgfwTjSVVwrFg8"
    "&a71U`0Mp4^YK^=`%7?tlXFhM^J@ieMfcF<C@d15$^{L_QR`^&;3q-(DLLgYe|dHBo&nSmKKANojc4Bee$o8Y>zD8U(friU?=LQX"
    ")q3oo%}>3*c%40@I&buw^TiVLxB5`gXCJ~P9%dO}vlxqobPI&D;q2hr=VTbY5tsP%)i5vK;`jQ|TmKQ?JfbgURA^OzQhP@oF;F%P"
    "c`&XHM6}tTMuR5e2KtZBKRmBJqIan3UwrYC4(d_*hm;f|M#MWaz0-oCV(FOAb-xHHypG19TNow3gtI`wX_>6vGYZuY@i^qcPi<nN"
    "HOFV4YK3x`v2y#Y{>9Dxy&pZEwfRm)ZYjp2TARovF{4yWm%3_&DQxIu5LepY!0VUb4Xm|tVm*6w#<!8bzFSP=)AMkdb!+mYI7ojv"
    "(k|^UJbN*L=+c0{#p9H>Vr5m9VpS$^z{`DKRe6h7R%OdqWm}Hp+WWq$Qk|%*%8{??!hK`Cx!8LS{JFL!SHXYIt2Z`!0y{<Z!^*Ne"
    "#a0>6wDx|h3Qe_Klx4^l_2$jX*Wk^*FREf<G&ztsUy+_A$`#m|NMVTz?LL7un$zAA6*n7V@Lb6za8SE%!*HD<?cz)K7k{zJem{C9"
    "ct#5ufUlf3_|`QHyf1ZE)(5ME94Zb-%>sHA0yINUTZGPLHizb921^Q57<_rN_!`VU+z~XG->{W)bU9>YdpCNtw6-cVa%4PLzASBM"
    "oa?$0Huy{O1yP5&P79RVC(LTxC$bu;Ey1ith%U%rAoyf%d1UqZM6H_FrVF&EtF8W5JamRMD(y#=JEYTu6dsJq3_u0ow$0vDO~K0R"
    "s#P^NSzx}!YimxK%9{}nt_jFS&wWNHv>=bjdr}$BlwoMJIV7O#A!)aYrZZw&oi>^GpjBQdH!CDut39aF*Qcwi<kwXhX3XO@hDJtD"
    "3m_wTP|WO}H`js&73i&&gwTy&HFyG4YF*o$h5oy%oyRfes;ZeO11xDDHcA{s9bj>A4;F_-*nAP)zYpRd`5ix1tt%g3i7hanl=4Nk"
    "=4#B{7)UeVq>IsI)lWjswxdG_DQoTngA?Sxm&@f<s-Fgfakiz|TS}jiTX1k)|IF6XiCZlVZoL#NMZt?Lm{7iy4h(1Sa#Lg)b&svF"
    "ce*uA3+k{z-C>P2SIEl<ZQ$i*VCTB;acvB+$D;yycJxc?;~e&bLzTnn8pGYjUQ67`YQ%OV4Wz+r?Y(Ag470IMl?bJ+|K$sf{oB$e"
    "=VSjp1^cq8xy^7vlE??!(!FBY*FoYhmhoVVL*1^uEvz;mo0$FeNQF1sYx(Bha4s<h-mQYcHde<9xYXL&QLg4$undx*wCj&9N896_"
    "s@@`3ZFiLnYE`?df*hk>G_3+H{jVLOpXzU1oVJANk}#3)*F%RXdSgwINq*=)L9`d{W*#=O|Di|w;BnrpXMPe~Wl4lXEv!e2=P}QI"
    "LrO#M!``X|UaQNxC^TwuS-0r`xD88k*bWAx+L!H9J$h4TADq1c7});8z}k}-R0;Oje@*tDtVsae)_-x%o-B?7Vd}pyU9gE3qJ<`@"
    "totRYbXT^uQAS!s!iq(KK^E2C&pjk4#a3Ln?EySmWX|R_8~$u|u}ZLxCal?!jho(IfA{0Nt3XH(d%O<wJ<5%=if-x)>`}jiNuyE0"
    "!=w%ZAWdW1M9W$Zccq0L1!)mc<M>6mPVyGgz1xi${FI@pJ6G-1$1j$_>NdGM(rAns{BN}}CTa98Sv{hwuk&Z>8%_MhiiwHPQ}eOq"
    "96)i_Z^I;<oRR;nOpKBQReS#d)MeKAXeuX6hcX39DH_T{UT<lYzMD%T%<~7EX50adK_ll@FvUX1ZfS}Qp(C0HycYK18)o8^8?1)5"
    "l*MT+k5u|w!N;v{kmyLD32--}1Eo?eSXG2t`|iTcDKmAk#PnoiMN{y<_?Z@hLK{4;*-=Fas)wk<(VG)M&_hinDY<j<?_sp~7m<(4"
    "t7#N2mu%K~y=r7FYPl$UNxh7OZyCwg(Lm4S66b;FzzB9yZ$5F5@Sk7;U!>jjW=9|E(-GG7!1{Q#%6bv;poDnLm%9+nmQV*usKX72"
    "sq!vb;2~0Vq#A{x131DocUOuLq}|wfwm!O)XaQ){x0|EB9n_ktS%hFvHK^5hP)mAB2p<ql!_1-lEG?e+4c|CKUA)Bq)mg$*mLgPS"
    ">MJ76>Sb?&as<Jb1SJXV4TADU#xoa@M#i%_FeY*xIbA(c59qJgSUhVf$^6ok1$g3l^WBv5AIQ%>^UkuC%gC#?XNGR}tS{@XY?8NA"
    "FV5NIVs%S=Z#B9w{FgGw&QgnN$9*sMtUed@Jd!XsvAXte?k<g{cS65>t@rY)O_GGGHr=F)ZXE1cN6)ny#)uC+qF13tn~E0Dc}*N7"
    "rbTuGvWSXD8la0ctVsj)yNI#CB?HMI@7S@d{Sv?sc-E7aywGPvtWQO3E^t+nmbjD;!gYXcIoneX>KJXnZ1L8=36^cI15-%@^KcjL"
    "@Gi7PV%L1G)hkFWe@)H1&>8G5G`DdVdfU4Tsmpx(cOet4%XYGJV2gU1P3md(EXAEeu3Q^{iomS6qrJi#RK7|1o~qGQzGB}*5Z!L5"
    "S`EIft?WmTUE!d5*+Vc9SzXyTki&cf<u;h??zhN@f5%%nsR8wiWS6OJ<d32Q94-}s#MsL_2B402jNAK;ai7#31C8z7F%a&Dy;TTp"
    "GzU%Evbhh6eJPi7DQmK3mnRg+xd@(Ra@kUf;1rg1l4K>32N~R72Jg_&O0&RG-&)w&;(^BENVEcF7P#>h1?~W=z8pr4fk<ix=SSj3"
    ">2-(?E{CV0Za}!l>IO7Bx_7<a?p^Omxp$$nMRmj5H}@{`o|=0%Qyxs0Di$hXnx=6d1nR*l*hPY(t^qP&^cJD`6;DZqqAiBV(7uJp"
    "Z0F{w$xy4Ben5R_bJlY6tIwEB;LNlqj4#d=yoZ{F>THG-3vF`$Nc&wJWc5K-caqh1S6L1E%WCknWc3z9I3`eJctZUQ&sJkXQIVx?"
    "f^MbJYqhG2%fkf}3OeP@Y>3l&6y6iRM4C-o1%+mBsV+IDMG?rbIi`RCg(eA&kV$S9@+j<|dI~5MbW9yX?b=vqpPl-=Uis5MZ=-Ot"
    "nq{pI1ap%b&Rup6jkR-@gcN9~EwZayWVY{hBb=Ez)F#z(m(x^SV5k}+^v=b#*#uxRtdkB4Rl_=chjm6>lvQ7pOBNNVMs@p+>M7a8"
    "ex6d6Z0dv8JFOYmt~AP!B^eW+!fXod2@|!*)!QP4Occ_f&+xjhMCr9fW1ioIVH`~STnU!yz}bEi^6X9r7I2IGJa2r;-6ePfkL#C7"
    "eKGl7>s8MZX($4!xcvC65uZo79?B}7czN<WvDgsV@F{=(9QkAg0#W7|ii2Pcs*eE&s18DzAL%k_k_G=;Cyu2^w4koJ{Et3)6dJ%}"
    "zJfLNN-8{ZCdy-!{<z6Mn+Q_ssnr^=UO^_mzL*dVR7wt~N9ge3%Ob%#U$)k_;S_HLT}I-si$gj|!bytfHd!Ri2iDu018b(stQTL^"
    "rtId&(%Xw;>6l}kK8r6+6E-Dc8!Q>UD~Z(N#3O@%{2yN9>Xdh%V{cKsICAmwL;d0aX}#I3i4#*w?7<DeG#Rm;Yr>job=<7d&>f4@"
    "JwY+<@XII<Qff=u%7X-ZA0*U#kkBv($u+h@zipgT7xc5ETa6_OlAlKSWRk*oV{&pbY18hcv4Fal`*y%(Tk4pBZwRdkl{Q14K^65%"
    "syR)nDi6wYUZ?2~3ox(EUyxVGP+xxbsEH<wCPw}KQ_jVoDO<u7&6pWD)k;VDo3Ei$GP6T28>&EDNSM(Y(;vokQhgoOb3K-_jwtkz"
    "Pqr}src6aA63=8JQl}9^M4qO~eat5a*&RF455pi;g0#(i2ACy@X=5^P&#7R66J<spW&9M(n*7;c(ZJ7S8Q#Vde9k8Ls7=E8#9uBa"
    "1Sx4oV4lLwDv2laMHDB`CviAgh4^c6Oz?+7qKW?*tR~YajPV~QH$n0xz`y5W<Ye;Ca1#+cB>bxUZxcTXCis=%W_lOQPSol<+HGzj"
    "2e<(|xdrz(=cW15Fy#GUt-<@jS`w)zBV?+|Sv#{TYQ%(cV!nCv#(Zt>gqWGj6`&5?bt}rXNz^aDQMpe2#pEA)fz{M28_Y5lslNVM"
    "<bNTs8>d(goe}r)>--OzDz>ij!|H9NzxYTorD7_z%bLX}DZI(kQT?u^>RQ<}ONGFZ>CD4<vBy~!7<cx-P%;ak?&DO{0HdGIFGh;7"
    ")tcgu*^l4+$iI&Tc9D_#MWrDF>JJ4?VIy{&B8DVdhP%5BHwQQI2A)2Y@>9u1DQ7{AU<AJ>F=_K1-4c*GF@t%kC`cpoR!0+<B|l@C"
    "xMrtRgM2ZJtr<nofSRFI(#D3Yv~^gu_+p!oD&yEe+7>;g!u0N}aq4vKNGBdNGlGf8Qp(Mi8`iI_V>+<5R-w&T_4eXX&U#_Kf`DLN"
    "Na{-mK(Ml_lw^e(e)Bk4`S$_Q;eUVsR;`9-XK{CWxUG&?s#%c$lr2__DtmtCM_0lBZUTG+1P4U`{y02mYUd8HOS!_dS_VW62(Z;C"
    "fXTQs7aXF$ou9w9U%!?s?DpUayDf8R17-NY$=Mm|v-BuhcVCw7sdYmNy08@{A2xfz9$Ci)qt0HPt^%wPo${=9o}K{I$Y@H)I>YIZ"
    "t|eB{MM}o7nm7c;Hqw(uQpCZo6!ALO46KL40y&^6i|o-aTw9`Jv;04RmS13bk1A{HW^zO7H2g_r1?wbV!$ESdH7-0XgUG+I-nP08"
    "X7vngVpF8n*?;@V^iGg?4WY3UrEUZ}4(i%*8rZ`!ORgW{Fhm_3H_gmAR1z;^acYa1C1$!atp!jjm<qWwK$0+oRv)pczn-V*xPn{t"
    "ADh(YKeifRYB<bb;Wab+qY^`Vt6bK6Ep)9-fzTP)pM1Bty({fbG<Oa1ANl-m6L4b8o1DyEVS{#2Z{IYPGfC*DfAw_JcI1`2dsM;!"
    "5m2z5H-L0TaC@~7MZ%Xka>CcPgz6}kx7%#u6q3{JFF28@DQ>umOI`h^C{1k7`@-}nH}@IO=SJ@7h8h_v63_I6ad9&+!1)XCZ!+&S"
    "tj^@+jHZq>`>9=hE+55D?J6&4x1qlD1D9~2_EIBTF_fb*l%%=~BBxA*C|4$O-+p*p2c*Xie&_3pH!pvG`{DZ4ySJ~;6i@aeQ2v%9"
    "#Q^o?xWWP}pj6b%{Qo^|xigBBxG6je8wl3dNsPpZIk4F?faKM*P}8}925~NE(P@CnZfHU&t-7g~*-b?B${R%fqk5$|SCTeWDh-)$"
    "x2<ML7iaFsWnC<(OeP=L`Dj{=O2H14Xw%tO<-v57cQ$n9h)GtZ(epV|)pnyuR~AOgp%lslpz6@?gE?layR>2HCRVEpl@Q2o^o73i"
    "y`9EjdWx~k9vXvX2s8#p@{Oi4G?S={&R_v`0NKm~$U9UG)P5jyWW~UO9pRKs6`Zn`T3`;Q7Hk1d8CsT%P`v}BCUe=3;zpuZpt*w^"
    "&~mmHQn9?D%B1qfof^IOiqsh4{qrXLdL9L{MUwhZ(`28Hr3)<}M1FpM@lR1UyWLnRS}@Aa3Pri<0?2~vkX4usPy#Z96wMM(XoC@5"
    "W9D|CRmR0Q5tBR@W42bYfzsn<cfFOY-nWu9SR}le1&6qoqzFbMNLSn8@uujP!uT}B#{2P)i}zQT?|#KEzIy$S>&st1h{O<ofak}{"
    "q-esKcV0FvesFi2qCIangUa~;QD<`#^0V}q{?R57A%hu`rBz<q6E`gT_v@5K;;072FsYDR-9%U;wIVssY));4a$x(8+S9vW`sd5#"
    "@+!3pgIEMKXLJ3v3l$_~TtgQ@|CSuNG%QqdF@2+}?8ThzBoYK%;ds60AH==U<Hf&%BZ)+Z6^6gfkoCw6%kJmwqNx`#Tyvk;#<rKr"
    "bSbYc7tergLXfv8SLqxD8B*ptp89b%{kLIsd-^|dxH|o>t9QS0FA~(GZ=$6F!WL4AEPCtli*TLfn4-Pi5s=>=AkLZ6Y$Oqe%j(|X"
    "g-<t8M4U?(UxVo;2_y2IMa9H#eQ`smZqJk3>6+4ryiWTX7wN9GtG&v5h-pXCM3UndLHd`Vx~=awtCi3oF9Zv|muZ&{H#?Vr0hO%W"
    "LY&6zxF#doosKg09X3`j1;Uk=3hv;-)pZ5z3PzMB<lVzb6Cjc%pp`U%&C;Y$21b`AfZrakm#|OoZK4mvXP+7^L_doB$Kz$Nx=rpf"
    "6_LBL)_I0Z&g_M8>vNM!CkS}`4%WYzFVZuV$Rnt5j!&6Vuskw8n+Q8K>HEsP6fF(fO4x5Yk#oXl<j=XUod4>R0s)5-yM;BKS~<)e"
    "4{VWRm5kQ{s+V=*^q`Z(+wXXYxhH0QXw+Lr&;S{SNDVTc-I3`Hq@^RE5p@K}K-mwgBe=9Wu-%p35;b0Z>qAEv*ECwkH4O?6KUiE-"
    "3jJ0v#$bUs#}j0cu2V(L1XeYP6xFjx+fVF@SaS84zFUdfrK9)8nAV+;ERN^`Q5<pXFrpzr-tQenbfL)D2X)65WMQm}=aCY_m)^(g"
    "T+7#VypIu$T!UUb(Kj0DB95ZjS(+*cw+6kFR%+X&%)nh6+B>8e6pgv0H5hg7ruqa{n7Ju1s|*6TqO{vJ=!Y7k1dS;UAQ-Gt)pbVP"
    "2p|$Pa!}%729;*I6x5?wSZLq`FSpOdK0x&+wR>B)M9Cw>)1^=ayA+yEocd+5bFm75i23m<_*bg@W@@}8v=_<eRrFwX32TFYyIr*m"
    "gh}S<3qO6v|9v%#<Mbz(r$3ze|NVcZDPCCvSE*McWl@9i?N-TxFTG&B#CP<|<#Gh8bZyAzC7BQYd4JS(6iRKU<)E26MCQ{ss&Ta-"
    "w}&WufN4!;7$TWb+mW?wN8-&*w!1|9btFVNH!*WI**4*7zKHHqKujH%rEQ8lSjLDBMq^M1qakuI8VwG{eCd`UJ(p^KV{t0C?QgWL"
    "Uf!Fu4R+hu(r}x#7I}j;jI<xq#_hG;6DCH$4qY2z%dU-d0`k7x1ca)Ae^7TG>djS#(vxOvwe6sxY%RHJqT+7mDwha*L$@80j-C&b"
    "2{4owZ<)`Mim{t8Tn7FseL!Ct9KYDC&puY}_f+>2j6r83Qr*^|2A^)`(F=nGsn%)HB!stS>jdF^B9C;?b}|%a{Dj{}f!ayu{^4#B"
    "(~?5`uT_{}-639MQjlk(#qC{!|M=xZ!Wyj2t(PA*QanWAcY!k9Yf!dztBM$x3`7%L#pzXV!mk;LQWK6~jlayG#?Q(BDEzh!t_wOd"
    "ucFLWncd}*9BkW=d8FIkjm97yjrposiurD_@c2wq0eTv~g{A^WPv;ubJYbi@-&)TmOm73G5dfU2dL=jvQ#q{sh1I<@%@$2EhVJvg"
    "wb>Y~?St9(;yQUM>^V*&YC|4|Z7VKOFL9Y>GW;{#Ouj6Z%gIeZdRW{BGerjrm0)3Wv$nBwN|eS?1<M*J1q;4-C&^u~h-jCO7?XI7"
    "33(ID!zjr5?%^*q_5w*l{GLM7Qk<Lh)*HCX^``YW4cyhC75(7NxJqOtInecaHOZ=~dM;F12z6PnuQF(N9x8iV(%1T;3(90)%Z!Ow"
    "aBcRULZ;x+;?B|0!kn(HGQG)wx0JvT`ZeTbBc<mf6{xrPktFg{TPQuqseoOqCh;^P4Sw)}S03)YG?F;mpyc%3Sx~fwLmsWfW1PNR"
    "22t{Q;o~j%vEf=xJp)W;jO+#Nb7X9$KX1*r9)RV0wRcW0u+*F1)XTYu7wxe2-%wtMnmb5RQx?fGkmnw0^O4TUk#<XlBWs&IY4i)$"
    "QT*GjQ3*7h5{U`*gCeOrW$R{shI_!z^&mr2Mx`MSH_!ylzqDS{BQaB6mAM90;%f2RZ(+Q^BL!I|ft2lPf;W5DB@HUo%Q%PSQ?r3j"
    "Ek+;m8DR{RvHEke`O9X01$)4+l3F||8vt!K_%*oop8y+JDpN>fp?BezBk7cQg@<;;Zk2?b1?t}in5MsDF3BCo8YP@2KwW*(o610P"
    "4T%j&z9eNQeH=D|w`u2X&=m_|Cwpj=4<l-nCa|Pe9s@z?2{b|881on_%olZOQg&(em5OD`eUp3IGc{HVH@I8n5;oU=?OM6y^EFIh"
    "Gx5m>qb#E5pLEnr!+Rf;dq2@`##=Q0VqSnwlx#y>ly}(JCayB35AMm+V4#Xm$nyDpa9J>bT_u_51=8}a$<!BR<Xb$^DZSpBTNn<I"
    "ZgSakXaPBOTHT@Q38F`b#+go9=LRTahb9vqGF|yM^3$68@2DdYh%OKs_ky`g;^e7t#yG||+_z9qG<iA^oN<pTQV@!{Wsc%!MSyG;"
    "EQ2JNonS3<il<59JnPNPauMHEnzQ3wemr?9WFCj_(NnmVIi0Dzpa)R;M)j7})IJCrEP&d5Es*u7!H1S!Vz1K!KtjV$L-lH1=?tvK"
    "N@pD`GtdIe?6RQ=Nv)vg>G{oS7Pbkbey<*WGpOq~1H1L}O6nes#_B%!wEbpvHh?Nm&cJ>%(?sq4X4#Ejdd!Y4#eQ$jhvssC56Ib5"
    "9~zyXEAx0MUR-l>N!@Rfng$1X%5xwouFP)gn}MBxCI`sIfFc4Oq{cKV+2%#rZT_&|oZcp!V7N}ostlsos;Y|GAzBwT!NP&p8wPqI"
    "A4$no+zys2uR~~|=lKqbvSe;}!b0YSGs(G;1wLvy(ZB1QAJIZ<%xa4L;El7m@#ElVsHF5YR1^easqQah(N2DBC|0l4Oz;B2w7Uwh"
    "brj5%qKp6J3SUsc>^J<iAR?Dk+=^0_axymhB7Z$5+-#8?Y0TtD(ycUX6&rF)k*9T?swy$QT&CEbye2H7OgFkqlJ(i?DS*z2f&UMj"
    "xsGksbR1^w&(lHJo3wFZsVHbw2{tUvI&WgR0L+Z{WH&$Z``~uvU~+ls$738?=UJX4Rhl1l$IY8fw05~X8H;7BppJ{i9J4jtpF*6f"
    "uwTmnct3=GS|57v{~2TmLQ)woQGqX?iQm~H_f;~-Ok1t73y|!H9u!Tm4E<R(n#;bt1I+Ji5wDm2<GTp!*!142R`1sF5z@c-t5ukF"
    "a-77E_@n#D+nK+7Sp0cfesX%XxLx^pDnb4p^528M+ys;Vocz1|6Z!A+4@b{F|L~muBR8M_kUo;`G%;juiBVF2>cvmwG|=Dw%2z>1"
    "Q_h!z3lN8A45nT=RUSlj&Vm{z?h8^q*@Bh^=CS>>F^_>O>+Zm*J9JNvU!<J#ZqB-Zi!E;v2;cw%Bum3utx~sY0UT@d8_d9d0Jn<k"
    "st>;!M#(SXEZ~9Psa*w_@>L#kx;7<8W)e2}zU<~Sh~`&x?*&lsjZsIcJ`b16446I633kNqGxPNQ+K+sqSCpev;eR<@&!T32Nz(c*"
    "K-DhP-{^MT1*iWmIQzQ`IeAQ`q=GgiE_bIBXb^>9;x0N4>=~e<<4tm$gvWDy5hr<7xf;wy1E4v1AH?A%ni7!xnnr_#*=g~4pHwOJ"
    "i_>|$&Xj>)0<6DHtCLB$hW%7?Dio}mfvgn0?)b$lSjCtmXK#u(Z<Y+9pI2U-{+;Xu-VkmdG8Rbx(6IMuX;$v))AID0d~%+rP+}WR"
    "jdXY|9hT0h*|KMm3Vf*rpr`p`9rlBNzs5vLt5_<!3Zr8(G;tY=$d|M-uwBq#Dh*b~Jzl|fy`(A|!~*QR6eYm4ynOJACZ&hr<#Jip"
    "GF1ve>6&7!xnrK;s+OKq(UNP3@V6SxPGkSfPP!m8loe_>Lq5`lU8X<ewNrn|zas}Xa;?4>=5PM=PyaUf)xQspdZn?m(MUY>N%Ccp"
    "V6l9Xuj=F~@uP%}-cXZU%XY7kgf#D2`f;4jyqnLB+Y(AsTL6)q^SqfNB)6yys!bakJ8zc$ZG3d8Js($&bEjLoTc!MwY}`6`dA+!6"
    "j+r*Tt1~TaRM5t`G7pmJ-ETB!NR)ohshO^8^g+z)jSjD2YCyBMsR8@6B;~DlFc$i|=jv~GevJ^v{m((t6?~M7BfA9(9j`pOmZ=1n"
    "JWHa->-6|sL)kW`(^=uG;`jG&n|G9Xy4<`LRbiElD&G^XgB89zS9$xiXUym22YTq1Rp39PI@aIuw(##O$b>iaI*&V^OnrP_2@=M?"
    "s}v+H@5)F2!isJF*tPBR`(o8LVAdoD71N~6-pKDC7WV;G(dsDhu4VTf;(g%H6z_LfW?O?sBvZX%FLQ=`6E2tGm-j)&cJa~2`V?I0"
    "olQc%$1iX3fmbF9eaNo$m-!`PojBHsF~Nf8SXQ3GLbC$KQK+OP*7@S(w+QogMD8t}OTM;VuMw(NHigWcu*MV!&cm71JIiU8ZoU0$"
    ">c5)0T=z)Efn`G}Hvd%hJ$NJXl0tq;Z0p3EJ|wwZWueZ%FJOch;c4ZsZBj5@TMZA2-~4JbC&9`YIaw9=v?Mc}oeK9ILCW&)AKo0h"
    "Qfn-O|77xxg#&P6oTG<^Y_C=wSCWhC%dd}=e^6t58!7Lr7Af?g6Y#2Qn><5j$t)H9nanNimsKRYd^+df!g%;iQ>!RKL^r$@v!hSv"
    "8d*#PwXaNJvMhc^%I@IRJ_3!2>YvUpFLm)cT-$9_2ZUp3rf;$4j+Hi)U~HWXo11hcww_nEgPEhlc&sd|v1~-NQ`2QgGJkk}azMBB"
    "_rOhJR2yrm(rsppZevXu<%U;B9gEE$D(Vewpn>Nu6V9_mJk5TW6R#XbfLjhE(=4y3O4Jm}mf(!E1e@V4+mS^n*d-Kcan;QzwmkSc"
    "4c2MwT?j>GPfNV_s-`OXzQOQPp;A8=%n31soXSiSDVI2KEG}XCt8u-K^#eg9wc=e$7Ga^h$@hBQ&lI^@vach@p<i4RsiIVy{YaH}"
    "CQemX<=$acY&_`kQVd}=rhP+GGR&ELMB0^8N>38nyuQaeH%C!v%70%<UarKhh6atFP^VX-0qtujrNrH07F>t(IeBhy{&|%_dJ9(m"
    "QPOUn<qHZ4u1^87oOju3&OY)z0;NPq8zNjMnOS{(AM;#M7)x`1w~S%1jA69u_>j8|eu;VZVB&k}VpF$)Gc%Yx<OyA19@Iy5B4v3s"
    "b5rw+*(%^bt6&n;QHPq6dvXN_Sm2A&`w7Ex_Y9}FTfpt(5uPuW_^k@5riX*852_;R-B-h?@VRI`Z)01)6NHfkp-go<j54+{dOH=P"
    "HA$23ZTKaK&fAv^un89J697A~1>^r>*FmI_Puht|3t&Gsc2Huuqm~&34JiXC+v#j?|Jy?3_S*l-VA~N3B^`&`e?>(KoGTOX%7+wr"
    "vej=w_M76=v6?MY%An#coWyF7{q=lpPS^v!M$)#qyeYl?yd~wDX%cgJfw2jyc?wolB)7ZmMMKa@JKJvaCCu2JVzn-+n1>ywlO@FM"
    "%XHee)zX^{-8#29$^Gwse0LRSr?}I{r9M`ZqT<#Loaq=1mEuFg;T(MkqWjI)XG$YD!~e(|;MBjd&o$?iuCM_Bj75aA^ue~d{urQ="
    ")K<xkV=DXk>^MiztAg!pl)siXyP%`^lWZ@zwie86X}=>iRNZD3lU%n)f|;|v3o*%xOgQ2vP2s$01Edulb-sw=<Y^#da0gF70==5U"
    "vPy&YpKUJ7P5*VVN+P{jsA$n`E2C@dZ#J;MSUM<qCKU=#a`&b3N;`oQs}}i&igre}6y|oQT?&r1rw&!1xETsOsOzbZt$ZcJC>>!!"
    "=$G9)Qt95<YIkO)zL(Az-_ghdYU5sz2ReO+pQ~F-!J$Q$tde6kG;-zD98=v?QzIox<TGwcK4}^@N0CVD3Xd9PXERnvZR<VR9`ne-"
    "wS;R^P_}5zReaF_$iw2Q44Fu8ImgnQn8t{0Q}1hZX`mC(MsI`<i=PJ@zO2lcm-Vi&f2`fyei*;<!QP6$%$DgEcB8~!h0(pgB(<l*"
    "&4Ln+Z7fPiCL^&BiP@?9B<b_Eg5*wjviBx|Q$HjwIV5N*+aWSrS4&fvE*ER<bXeUf7Q}W5v1dU%jTUL(woY?LL339K&$AtxTN0X2"
    "rFGHPwrOrj_+7*dHW8nDX$n|k&arvjUj}<C(dg1+US#&y`OcNA+Jsil?yLe^y{*htt$ey$wF;Q@B_FENmn^{KFZr;VzvNpI1*Med"
    "bvLQ`Jl9)9i8a=od!vW=JR9E<=Gi=Ou4~_xdB8j-d&%E3BspF?^y=%#Naarl*7Fdju))j$k&$W2GqvY50lSW)upxdPE~`zHGgcuI"
    "D*^T;0?A6tIth}o+9zSkB=vTrkExnl4#KxXCxpl3?M{(MM8M}f!bU|z_){)~WH3T!YWIWxS<QloIP~kFF-9+7p|o`7<#Kt21q_xP"
    "vEcn3u!Xq!^06<6hj;L5sfefZD7?=L8Q0>NcV2g?k=}*JJ>%<S-{O(|=&k=4ZYq|49*!<-U8k|?-C}XT9F_D_O@VAOSwG&3KNi6k"
    "!A2AaQk{s<A=n05BmV$FrhE>N^Ql&-jPD_`(w}6xdz$M?88;=_S@Rf_lyGYpkG1p`3(11cmMJ*Nrx6~90OT1&<Iz0TP1s)DAd|#!"
    "NsA;%QCpaCF7rROXrm!>96_i%p<>YE7k7UAE2-C)<eyl)1Jf!&U44BDR0dq7qt#)f^emLJev!;XfpS$hXJw#Sc-nsu+^k0T8D&08"
    "%9bL;F=s@%<4{ed#%p*6EDD$gl^qe4ody>$UAiN6KB%2(g`Z?}XPV1T*_FiVwT;ilyhQ;wdHfCP6*V`mKv{y2pEZ;7XNoc(Jzb7#"
    "pE%(S%5a{D;k@SJ_}|F9c@DIzumEKOv!P22VFq*I(l65PtQ-C_Pw){l2SPOMRbjJq&5X}7iFKpHBy3rzb)#p-(=W>~=v@X%pcm3|"
    "x%G5Vafd;pK^K%(HX0I~8cvgJ+gs4GYrvC0gqc%OXVcKJhEf{`$-8KQ2Tv2o>NVz;ZA<vhE_^O=hK~q!`2E$}-!IBEwF);m{Do&T"
    "Ab$2-7^zERy??s^7w*MtMNR~hqJJCt>$}A?Cir(5*0LXwl5G5oNZd;_X~=3pPHl$}k21)T&++St*(URqDsgUDFO}m9zX~LKSH6V("
    "64qsoE8i+T-Zpt#AWbWKo_#kZe>$`{GE_H{!wt4OXGfQpmle30Vn1e)|Aioaoc<j7Gs2Uv^FOHdci3<Wpw=mP<xl^-O(%Gym{~ES"
    "`Z-bD>w46oc!x@Es}x_PTYjV5B(wLxK=uCK>p~;X-fUux=b0$Y3iC}ZM)?h2XhbtinYhLUUR5Nb%KO6jG_4{2@sEr5SC{X8#V@;h"
    "{g3O*UqA3TvFYY!^4;RF8c;sp+z0I{$%h8qoeH#OR$8wnEYhOn#WHxvuAMhELb8?LzAHm%Pz>^8_Tx7{^6%rH>e3dZ(hn-J8Z4b_"
    "lpUzJ-UaO8pxQ>K4ogqDk#K17QCt{?vO8WX*(?78Thf6vVDqC}Qhy*kERNZqhpI!Cg8N|+d^shKrJu1xU$gV7Ps8rOT&nhDqo{z6"
    "qui+hG(AZHEo`pkO3mq1n7TWP+Ls)jNnTs$#Jqm_{vSf&n*oc|+k*j1q;+$L^?CM!G&~FR0y;?wU0KfyxcvC6(POF+Nw#RJ7-#0d"
    "?(&o3dSs+Rb2r5?B%l9n0#1y%)IusW#`M|+sH<pwqrfvOsIQ^<;me$mQy@Bi>LyK!j5J>14;*#E19SjV6-We3gI}j14FZ7bYp?PS"
    "H*#bmn*RX69wb0iET3S`T0ViOqRG~FcD64evIq4&*&^SQEpl$K=4CJ!YlzdjjDjMgt}sYJGXs=TY%hdYfv(FRsQHwY`JT>fe|~>)"
    "@vG1QF%MWyn@_vE{Ga8!%h!r_&KK@nT_s~S$Sd{+>Yvq7tZq*#eF+nJBH&}X`Gc6-ZVe60Bh*t`MBZ@LFt=%NWc?kDx~#FS4^zo2"
    "xgtQh+iYYVr2#HOu+Ef%Uiv_NEW4-u(rPf5_bjyZwQ}CQS&fywM)Bk3cLdVrx}h%z#8br^lXG3Ais|JP@w5b<l4~i1^;S5^gVIVU"
    "VaB!~xY}R}q8(a-JcoElwuPPQogBX2$tf}uEIw_@Gpk3|X|F*PN7HRQn$+geF8~<(XnK4^Bo#YoRDZIqJg`)Jxs*md4(v8XzsENB"
    "6(>C)YVV;rV*09-rebPM&X`JV+EB$(bX(#6=%oeN(3S}ZyE>6`V&;%PXK7%yuS!{YcUCCs;7Jl4TXNGnOdO3p&Y+0~w0vVPj<anT"
    "qT}pr=QtOGI?Y~dry>cRUZ>nPKp$sA`#hH|`5HRpx!4AjRNn!2%0G%E`DnI&HcFZg(*gtwX>Ilg?u@WdNVVNJMQJs5yM=IRH9YN{"
    "Zo)?5!T_$v`Y-@3vupAC_ZP2u9|n+hZjoA5b-HKy6@oLywcMO;?_#x$e$K>JnazGRdzxx%7C#|R7K&=>5$UP}QhK!|<Tcv;UoKT0"
    "Mf3xB?^fr_#q>`i=Ln9KVBdb^9;xpmfL+Pv4MR3>2V{F2u5L9*S9?rAK1*;6&<NEV!qBBL?3o63DHe$iCeBr~0h3*pW|dbn9}5%<"
    "Fyp%@GO(Xj$l4(iK8s;*JbqYD4Zua!b7#_wz{R3I75e>z0eEr*Jr+$kVOlQc2Et8_Ev3Zj`Zb({t8^_nUQ?dOtTqPr1+J@l%TD<Q"
    "fRIU6N%wB3tr~GR*loxlwqktjrgu+cODeljsyMK{xyGGquD{5<p$JAsA(Z0=nLDxGY8(p1-GCGs#5}UKP_z3v^3xuGb-fNE@rcR@"
    "O>d7aRIbOQdqVf6yJ-kbG0N}gcP8XJS@yp&xvuxK*-&L}oAu03f~(E_y&pZ+8#h9yL*;7sU?x}P%Eg(131xtr9YUr;B+eG^kwSC="
    "6UlL)*{-iz!=!EOgq9gFO?gY<zNxuYOlIx2?R}OQVa@kF{%8}|lTCqXF+Tlu0R{j(RbOQ^AQ40>#s3extQKD$_-%sxQ(&?u-Rszp"
    "rN_PA(7Ofosg)-%y3KgzsiJMv3dk!8p34<m2>S4(d&4RsuB-=A6EXdVAnR_UrYfy$`lG2afotu10~{GPvJSjrFk6s9-o{6Nyuc4O"
    "6gcypl!~BECjF1YdDe>rsuHy7wi^`nJypL$*j=P90UB3}_i)oLxZ0YK)e68F-|&eMFHnn|wGwKcp3rEfXHy;a8g{J1Uc+(rNY)5u"
    "*!^%BRDMHiKk_a<iv5^1??>$=4f{c#KYo#WRPsIfxXnFL^)G6_FSJ=TvjsB-IbqgQ9G0`kV*P$mg;U5z@6sAQz6-y+yde#To39$v"
    "w3R6JExLjlExUqBohvz9oXhyOEXLJhx+-}3IrCwlfJBF^bH=TDY)p7I5xj_g1t@(#EJFH32M$m0jRJR_`8CI_GV>YaUu8W@D1U<*"
    "^PT#c$PZ&WVMyy&cfoYnMT_$aCe`;91Xp$vm{q5jqu0|H(M<Un1B34fXUooHF5s2IJ8Ckd^;@{`P&F%qhuRMqn&#7*GKn0N0cb}6"
    "Mal*pi`mqoA%G4l|3pMQZzA+xGA#-y2La*qrh<+F{Jhv>WKZP%B_!wg<TDl$pI3?`HA99eP;05HW7hDZO+(c*EkoUvi?3jp=<eqc"
    "(TDSZ`O(MDZ5j87KtjR3V#JZj%69hHi_U`y8D1x%d9RrRbc4T|rrhu|zQvCk8!pzgI@ENtvec*Nvr2tZYg7`ps+d|_gDBK+iCY4Z"
    "LQne*D<_<aFoL#kloKe&-nV_$Yed((=k$XiZg0PhuI+-D)8*<I6O_iC;zz7f-k(j@i|L;ee^NATpr3~kfsV<-QsI}?<oEY)pX1Mh"
    "N#IZK@`pZu{(s`ha`6!4`GphW9FA6jpWICr$@2-;peF%QtH~t%)gyiPGQ5o^SjC+X+**G+4L7SK&f3OIViFmPW72IHlZ`w*jlwvd"
    "+yu#&AXw$Eh?_4NAZyGw8h`O1u$HCM?6$aM;3$_2+(!Zl`^~Jfg%X!^a2qX>N98rK2ixn6bxqV@YhZx{Whh993FqU9s%`>{Yxrjw"
    "(zhl4{Tds(Gnrtw;QsB5URRa=f*nZga1nTKanJ20USCsgT-lXG{T+C7PG2sAD0#i`v84X7@oIXW2PB(b&>nWdv^;f#Dym>|R-)1g"
    "(ZZBb_AN@iG}R7h*_HY<T3<CM9LRT(q?9g_WgySx)#fFg!(|(aDI3~T{sn6l{_R+kuJtPg4GkL^PeIPGjZOJd#((#Zr_o|jt@dz+"
    "Kr8P1EsPg<5y7iXlCW_*W=CscCVST<b@bLVTZd%<sIoRR7J3(cIg(E4Cw?^4&DZ=oNc_bz&JqxKByv7&(?i>CXiHNL1}Vu9MY2+F"
    "c{A3n?U~X8t;V`F8vB$Dg>}nkoq1NDR_N{PXW*clB?{we<QIzTXFMs$R9izFwKT-(1RQl&3$EF#I4V#zhy-0Ou!$}(nfAHM1)Ga*"
    "Zq;Zon>!0`e=dSuReL#1re<yExl-nJ+b}OxW^%6e<XoH9s(yG}2RdwPAJ~?i3s*I@9ub0RK(XE)f=S5p_8!TK@z0;Py?z{~I)!^6"
    "Byf}Wa1|9lw$ao8N~=o#OkwOxqS-BA-xPs#8ki|exz8)5_{%yAolT~jD8e?%k~qn8v^as_KS;$QSCwrbWgAka(LhzP8&FjkYVWcW"
    "DP6m)@2=AcRmJ5|Ra|-+U7&)Y5paKg>F2o;Kz{do<PEROt!YvLTy4;!QJ7tgMdWVvHj>Z9rFHmQn~S4FBC<vo0<bCsTp-n=IRxFj"
    "&a{ZDcz}N~YH&QWY|p{DoGBq-8W3Dkp_N*(XOn2NTH!x70k;&cWpf{0%V^YqP!&Vc<#*AnvWEvmrNhqi7H$P`qm}}M%CE7J)tilG"
    "E+W6rX2=xgf0<1F7tK;Lb-0UrdzjTlAGoY7moa(wK9KfB*4uIw@*CYa<re9Kkj0}aD{`2a9b8XUYuRmg<lCa*IHPI=l<8av%ukDj"
    "EmrgJOzHfl=2;=(>dfzLWgbH9Vjnbeu1~!sP498G-KU;68h|0GnI3ni;Eru4LGPZdTN9j0GqJSqxPi6`@>?~meP{CaUEysB)a|xc"
    "jQ)z6^C)=NN`vngkC2gcLiF>47kD6tq%-#A0~oU_kk!P)fw{H3d=%WuyCCv3<z`O2OybE*-yw0}Mon&nqjRIhG!AeX{C`)GD5Hm>"
    "fj_xi&4RD*=KB2!YXV&ue>Rz*%1hD^TojBcV$bGZk}pW(&JJ)?AhE4#uc(D-veiiW<zTQyNjjH<>_Dcr(gle?O_IAsOq0!(r_t8#"
    "-#c#a6hZuq4Odm;XZ~!a44Ke9bQ|`NE!SYET-5dT0323r)BE5!4dhXT;qP~oyh^LUs%sIzxf-dtR>C)D0!gO&n9LT*cSv+8C1+J>"
    "WCA7aUI)t{3BF&J<#6-hTy#g-Ju<`X@iN052o$k8t9#Dfa0&Oqb}PnSq*xm~F=3l74gKpUkTTMW_ARHo$Ye%LCNnuGKGDJQrmW8="
    "pJWr^>5Y`98VOHz5~d2@(I>&t{?slB2Z@q!bmm{zUmF}p5XiOJEN5vA@~DD_I!<1v5A}N~ILm*iIgdvsRC3>C65Pi}pY|jDe9ecR"
    "kg(5;QPUcIQBgOPHZ~;RKVOD%!@apLRZnbzzf?A_L3PeryZ>u&>+f9=LY)hcY{4TGAvnnFR)j#b*zAqMIs})8)j>^Ik!@NA8@!e>"
    "Ov_-;Fm*5{1cd_q8VP$$%((*nYAVCJgLNzC-0Z&6ht_x0ao1Gu+if+MGNB66t<}4wy=MqLM}pqL<O~r6T`8YK37;2V?84*9W=Oq4"
    "2a_W?ev|2o5^MZt%A|)%q+xOtraoSO`AmI{q1|RXAZ1hysW%gI*54N^{f;Z1;c9kbZ)7zz2CI4Mv|uHY7FS-Q#ML^R+$G66K07@P"
    "zWVp;WpJ{7#5dN;Up;=g3!>lz^MbMtCug*@9H-5zo@T+$fD9-Ndm_oz$PRXeSF;S>W+)l8cSFWMw+8iubNVFe3gAjY1^I6(7+1zA"
    "k=k@!(G6&2hTx5<m!tH0kU9-j*j}Ta&;zCfyr@n>OL|t>L`+e=(+`ax^45-AJEl6xp^-sbHNf&{%t$~)b;aqf$pq9LXND$|C#nMw"
    "s%CId;C>Gpx=ySC#sW_Ww!?!mVe8n9)ji5s$fQd=(V~G8tw`d&+_;sDQzzi*ix`A-yMd%u6?v4ZLM&Wo9~@E@*<a2IL@}%nJq^lp"
    "OkD1Px-4$rfKxnZ4g#Dal~F^6AUtR_U=j)g*e26^iL#`tv;)(oxRd{rBL6odshE3!q|)B&ZZ&z`X@jJ-me<|V_qt23cIgL~4Nm!X"
    "2W&5~VR*N!=h<4$c~jIW4g$4vo^Z+X;GKU0-g(b+w&<PrJhz*79>4!~<KG6khhE^I=bAYo3v&Bwko|>%z-i8npX3ZA;Ss%xs$7kv"
    "+6{wkUCnG_+QUN1ZHiNNvAQLAsoY5{(5`^+#gvU9PcHO?lzU{EYM(DBv^=KiC3V@FD%9vsn0!?qZ#<0%R_roo+$ZYe1+8)+wy0Sm"
    "%NnOqR6&ccVMMYbP9e6DqZ~C+tPSb38HUY{>gHEyYe1?F!&CsY+S$ynd43lzra?o_!R2l-?~rXbz#eweYoM-P^X)?)?xkK+X9H)8"
    "(1*zGsMlPD^o<(5c8~)^It}Wi)6iGKhSTDRa&rLN$%eUBZQ2**h(WQL2@q<ECM?a3ZMa8yN76IpxqThXeIneCmf_T2J};5xpA&%j"
    "VD{`uA89T9&OvSVS=k<3-8M#z8=JNNPGR<+BF)?B)Q;Ieb60-EigX1fJzqUeI8>1*LrU0=l-5%+PsHAESPL)!Q9_A3Fh)4JVra{X"
    "12FhdR>*?(n%BiVjFMl%Sy1+zZ*M}N{w4(KVnR@+cD`4O!aZ0N2a5u;!B#B_x1&YzA?=xRm3p6!niH9UVLgFFW?<MmNn{2zxiqHY"
    "zWETo`neSHT~k2tyk7a!KX0ROvzncU%P<nn&E2OYYv?}VENg4jx7%9D+69zQuVif?&QYbVanePJ>DejHhi2REasBor9TgQ2wt0Kp"
    "{86hZYs0Kg_I2<OEW>r$ge~pOMVmrB4Uc*zI82?1yuWx|lN_}*Q79w5&}qV@u~BTG%St=zoXtoaJk6=lT2{_%0ElsoK<k{{V)&H9"
    "e~x^z0)fy2aBB%~0H9rUY!G7bOEXZknxYPMXc;UA>Z&u(*sfPri%zU8vd6q?+43!txo+08>Q~Bod&XS|m~YP6p;>3<z(K+jw&ylY"
    "CS+Sv--v?3{zTr=fObp{RP#a%{E*2;oF{T`6PNhNqImdhv(@JAmuOV<T`los??*3XwDoQtyK6_d7sB$xT`-wZ#o>6$HTBF&&L?w!"
    "u?%KsY5TnVkuQEcA^!+wr1@+Vkd@A!lZLRB9($x+E&j2HC$mND-{5zgOx_3SnwQJ;!7y6fE>@V_H)Ph6B*d?ZlQ0S<i{vSs8))d%"
    "92UpP8s#|IN&?xtA<)**DL7R`<{v_P;~yeQV2V*OXH{TZXM(R^zW;|>2L`zwY-=ZK53K_O{;&Yutn8MmE`&n50z+vd3})YtTh1(`"
    "mX&X=CGnE5lvA3)5cTs6wXqXulDj-Om5-76H}ykO?AJQD&0rJudnW)6qzS<BbmB=oq1#q~0VpkzZwkpY*UC4(VW_mQCX#UOb-~%F"
    "d*Ew?^0s#_k)${-%Rkp+%pf_>4w?R_prhk{aUb9{%CmtyE<)hdoG)oQkTWytH*)GOpZkJOGN19>EIyhqmRO}dE|ZDah|Z_WHd&e;"
    "6v0;^J@_hd#*&8`O3iK<DQ2^#HTzkfqm-M!1&Bj#1wT`kl|gI|klMF+ay0kj<k{0GER(48OcI7kuVJ3@rj+v3LvthWh|n#Vv2Yq%"
    "No3EIh{<NT1+y&0>)F!)OfGi8mS+{wUEm8FJb7We+h!M(&Z`MqgUOtsJoQd~Je+JU#oolr@C(gA(bynopEk&m=PJ<+a`+9ht0^L8"
    "t7gafCGbmJv4Tj4pKLUP)-WR^DA7el1g?CDdqIH+iyW~)fI9DWMBl7Qey3Wxirl6sbKCqaW5oO|akJS{ZKnCE97^$MFvn)urE!w7"
    "$t216<cao4GWI5)%MiOQbrg3~t+{KWN#fUNtM8vK>zwK}M3${qq<%U{S*GD0lClm-S*GD_F)7QW{fk=Jc43sf^>2cu*ayrRd7R@H"
    "nT#@Fbk8@HWlm+vLCzj|GZpdKFt%4L0NND`>`N_q&K9x+LX&CI7l`%+s`dr=jT_Uaq5x=D6g(Ary9~Iz--fB%7^zBv=Cwypm7op6"
    "ty^$KUAhk}Lo+3{7O&AwN38@BTKm*31?vAAG)67j`IW6A-6=Uv!sGce^ph0JYOU0+HRo})_*ZcBraq`5cCtoVZ<gh(S}cCwy6CF~"
    ">}t5MM60L_b{qNYyTvp<{qVRBh-yIsh8J&M{{HsE^{aPpU!N(S>`SctJx7Wm>T6|sLeX55)<<l!p5Y%?oBMk|delI^u&LX76|VVD"
    "fS~=N(aJ#)pYdG*6zxF_VH1G`e!x#KdpxUrcA5XN7ifz_8O~cTSN##5?wpHx9lyBq<6p_)Z2}IU*p!I!HZ=5UR2grT4mM0z1-<5)"
    "(iIe;2Y)t8K@paV#LWx}PMu`>TIW9fj(x4QrjR!etxTcfx$=1aXL<%gqt9uGvjch7d?)1{x=W~1ho6=dd!=pa6zG*YRf!9WyT;2L"
    "Tt7626?c&N#`T!h+}7-aHc}1>rCdzz)=pUvdi1*NNgl!0tC1}~Z=eC~J>BcwW;wzRM-}!us;EE_B)=*)1v0&Swy`NtcmUB*2aw84"
    "Q+ggz>+^^PAm3$AY6<o?kC`3C&zcY4F85ih=WhSQ2PN0$KD%ct%E-+PKYzwPpm;UARsv|H*vv)bf}hO;*mS|8eG&RQx;)MD@>Kdl"
    "3z(ZGf|`4vF_|N3OlE5dZ4N-M(Kfvi3w*COdAF*P*+HP0Ed`pe1vuK5f`PGxlv1Mz=ijBWXnzOFVwi@@4l1HZ#oA{Tk@rm%%3`ZD"
    "=^jA_n<jL%iE5KRLzk;r@b%qX#4eYOUTV|WuNFrJKR=*!HD}vosge(b9g&v7>NdG+b_~srZ-bmi3pX;)GA3+dl5v_c@u$p0tk1UW"
    "J0B<nmb!sZA*|Xr4;m^>Z7sDY@C5K-@|Ur)#kq86Wkkx(UtKg%RxF>_am80mPm6ycV|hZ3)5*GzD=*5YMUdk;q40V2w+SUz_Sd*7"
    "DZ&I3gp|^*&Z7Vejq<dH@#(A0YPQUT5hp1)_VT!1Xd8kB^6zymaF?d;ltQ~{P-Y0Tt1Kd_XN#spy)dhnp+9?<_Kb{=YHt=-x;M^0"
    "t9$;L&`Hd=Yrw@Z%0@~+UMi?}t%}g91UC`0P9}v$S{17`ep;OU`=U-ux6fOnfb0{!pK9;+`n-D{B-6X!D0uBr9s8$MdRlorUk6w+"
    "hr-}8<g1&^PWfoJB=s)^*(x*ASOJ!&!Bk_3>rLMw=%lH<OQOeXd^V!w+U^wz55r~E=D^H2-9!;N`WIh==_UzN1!YlBJWxb_6)z!Y"
    "Ws}UpFRNeEY{i<jQ!Ebe^>wZ~o=knrEd-L_-_><bPEIP1{)JCc{@C?YaC6Mc7<%QgLP!K(r$H)_YWfqPHdpZ;kqlSL?<!ZauWqHU"
    "hBtvIL+P1rNSr?q+(KQNftnH|W2Mu16yE1$cWZ+YtK0)=`=jau#V4qm<0Hsf%Vv}@{B?-UHf8a^B#R(aUAe4Z#%i4-z&U9&irb1n"
    "f6Zf)lM)!xTdcByk9Z^Q$=#Km7E&_v%VLRT;?cAJ5-EDvLJDeSR4x#9Gjuz+r`*2oDR=9EQ&-F?9$}Sy^Dt57p+Z3?llFEq>H1v8"
    "@g}%3z!O)yu$}Z?{y9j*0;t<${{Qx_rngNP4F8pCr)gU{0|uKOcGxY|re1d1w1YzurBc#P3j4V1zYm<)__h5SLIOlukFCHl_WS+3"
    "eyrp-9!^(u-^~8!Vzzy*20C7XlAGrdYyYfXcz1#YnSI#p@9yo-NzhZCyS?X%BL+eR{qG!}f;i?{T!*Y=Y5%Sp8YF%sjv&b>3d7YA"
    "4aZYh)p+V^hhrAK{KLFnoAUQ#S-B;a&g9hwXeY94MXvNQgh|M%K{QIv9UutgdKMSRy15k^sg7`eY?Lq%98qpYM-f?s*0vV+$`hj-"
    "5Fd7HwJP`MGl#Os9`dvwyT`N$XA4_8m?Oa{3GQ*AuCfunVkf@3h@NG6i<reDPC=~`zXHKW9B(9pv|r!IEdT!Y_Dzf1jVPiXyINRR"
    "7hXOi8)#&&c?g(a4$QClW?{X#FtY>o7aS+DHxP92W(8{F3+qMQ=vg}~-JHr!^I4!d6<k?CP8+C>tL}oHL`}PQgz6J6yQL%0t$-S+"
    ")HBe7A9gZHjpPifw<iQ!C>p$@`sAJ;Z}-%398lYl0e>3GJENLEjRWxY5XrIrk(_H-C7Xkaf?B`)zTby3^!M4IJb`M<6O;m@J=jug"
    "7pME3vsHq*R6yKIAFs0>y_2mvTx=hITp;CP_EKY)i8I6>hQT(|`E5arB}7Pfq{+yF9(r6=r@_V-HrQMY|1K>5E=1S$Q+u15&RrB8"
    "Dp@91HQ+B+{a9<zb;sT2JCDxl;bk0t6ZUJ@!d7$DGT54PRAz4eR3cpj9=&Clfy!NJ|18Rl42=K0p3ggu*GGNk-Tg(@QMA>WW8vW@"
    "Q=HsP6NYz^=|lecBGi`>>i9*dk3!8t>qIV;>{B~i)u)HocCHxno)fC}?c*Us>^?7I7i$PUuN(z*EbWJE1Om9Z!n6fecRA#8#YtSD"
    "#WB&Oo1&(6U52d$nU-6M1g!)aI_OV8N6tDzH+3g!#P_LA-P^JOq5zd1g88+BWJ--8O_hWOz(pvF>LLl@;S+2jEz<*q7UD&)8o>f5"
    "l;tLkiFgrjh3muuSN$b-7}b%ku17?KYVj!nwfO33q!_OjF7eVUr1oQ}-OeC~3N|ztWkoNo0#9I55?Kz1%-Jb1&Z~GTicQW%vB~Ht"
    "HVK?%e!p3XZMg{;-3jOG?-w3YovomfOaNfpeKScuoSMWKfE}BBtp<P{pABH^es;&xW?38Ef}-YvsUEy>OWnW3J$%;s8Q(o#>Y6O-"
    "uvK+eiFyN`pUTRI@9|>=?TybeIBpuBsU02D2wkTy2cY{CM7c-#f<O?J*<~yW{kL<7Aa*(&8$c@V4@jwBPp0w)e#!0%IC;9$+7Bfk"
    "=>gqWeNpArUPUpb7iv(S_=2bpxcOr!&?iiEn*A?seTXO>S`^wTtX3?ghFNs&TYkQMV<8GhWgM0XweC2)f%iH9SbzqpfURL4*6Vh("
    "n@oGKa7^jom~?<{>{oyP0aBi0%r2+|00"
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
