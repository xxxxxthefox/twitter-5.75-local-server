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
DEFAULT_VERSION_CODE = 4040014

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
    print("+ " + " ".join(str(c) for c in cmd))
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
# مضغوطة حتى تنتج الأداة نفس نسخة 4040014 من APK المستخدم دون مترجم جافا.
FOX_SERVERS_SMALI_B85 = (
    "ABzY8Omr=40{`uOYjfMSw&-8cr1{{?L>2+?C3m09Bx%!nPugUfbf0sZ+{w@qWot(!c}U7hx~KpB03<;YPl6B0c9UdU#}WxF01NB="
    "_|JnE@#i;TdK0GEX?7j#whzu`4^CIRAj@XS{$jUX%{JR8*v($9;_JmG{=CS_rx(qO-@lJevwae#vzPx4Zi2-wh%OheF8&>^^5Uy_"
    "pRU5$`}S1ix%Us=N96B!vn&ttVxn-j&hQ(>Kj`%Jmjx8Bo<Dv0;n~wSKc2PbdXuNy=<@s7f8j~4@;o_PECBRQE&Lap`JU^PQ_*qL"
    "?M;w}?7**o`|-sa)tGqMAF5@uBS|3q?Z=<a-@N_p|9$xVx0gB?GYn)Jd^)|{=2!cRJsy4)M|l|Kr(~l)lRx=YNH#qGw9WG{oja$V"
    "GvCFlU^g#;SzHI(h@Qvkzq2^ft@9?{;h(#3b`fNu1TuOU>urh;Zgw5!S8;I~<-h1K7|JY9_p3ZkXa893w$V0!a`Nb3@1q(1bDD;i"
    "+YAGn%>Ws#_zXW2&Y)HPR=hsXiYaF|)?@vNkvFnrpU>k0n~E27h&X?uSsWQG4fA~(&2QrE8m}yj*3~+TZL1ba_l;Sp@j7Ao+cvt1"
    "KZf&aGyjuVe?6Amj`@?;z&#*j@Qy6`<dJO6dQedXYIYe;zQOfyox4oYY8M9Si!i`%htGr6Re16;h}J3Ig++BQ7SGAg&-wSVL*SMM"
    "pwmLPg<Y)6`V8q)QTS;dq-pSFb^{(4U%o4sw2c=p@Exg_Qyt^YHqH0=a#!c5f^7Z-Z{?4lF-Vva6s!1Qo6@7<hrW()!g(5I`(3m9"
    "HGnnTh`?>pkAwDIfR9V)k?;~EFM$zj7y`R31=6m7g!}=yGMMXyo?XUy`~lF*w3%Oq<%021o#A)ZAJDp<uZ_RT`Mi3lDEzZ{t{ev}"
    ">62v2YGM@dulp5T^*geiy|L?CPIqknWQTE-{4+aw^lrdzQUI0;_@QM2KeF2JQ(|0Pf%z_sF7vC|jq|uQZGA4T<Xj+oF8C4ha&<0&"
    "^jy5h<=MDAU_h~zo@6WWfWHRU3Sy_;OP^U(&3u-G`D{v(^C81b7UO*Op<z4%NIr&t$<py^_W2V`#?n0dZ_Lb3#IGOyApx%i7v9J4"
    "fAOLE^(K1!HdQ-*mZx7n6mxw*u*c4=!(Eu;jr*fDOh_iG=;Y}tz{?MI_<d%I+39Kf;lD6^)q@|9D?_{*aQ4A^?cwKDnB?0y!YHA|"
    "QRKBTj{X*`*Yho=R=aKPmx$*ww5|mTRFRwpPg~;$vhfMQfvWKVKYk5yO`i%@6DRz0zIc`)bCwlP<S2ELhMO=AqgA+gUH|i!Aj0=7"
    "EicCp;U>VC_2w!_!*%mars1W+H^R%htCd*%+E~hnw=zsO0haz1Tt}R3{v=#)^AiKW9{z|Qj8pB^=i#%h@$lh|e!AOHBDBXc_2QQx"
    "G2159yzEf(Cm+KvZ^E3J1OGnN9Av2ZlP&%}z#GWSa$bFCHdT2O9B4XmJ^K8~RgnFPG4Mn|8v#!n0i}&@V7}1Sd{Hr(OhHv+PYnd-"
    "46BdxRgmQcAZqqQ(G18K4s0`=e0v?@dw!khI8GtSOvrH{zpJp`)unn@iO_WejIIa0lk+EONM@FS*8gVHU4?A|>n;V7?C>PnM$8+5"
    "dWAh#7bMB<ORWyp9MWBD*=fkIQ+M5Fr*0_WG46(6kj-;fH<WT${*IE7<m||HhAN)xaJ3^lG|#?7tE)7Qwtt4}8Bu6^DQ~RIIWKKb"
    "U5aRf-Vr&Hc}NaZp!YS)Zykc{W`f5uE00D$5p^o6cXaAj67DSAk@Jc9GSz-0tIn`wxXQ!z2cp<>>t-oehn+@7jdh!%V6Ej2NcKcV"
    "N&2V(!k+jHDNJh35`=oqSwf3T73$>Cc_%O1g>7EeOx3n>CBuy{3^f8PEj40@5m>c}5m?Iv-jLhCB~OdMx{DUot8OXzp@K3|eW1SL"
    "pSNv^u8%3NB3QflGTs-$TOazwtE>PCM8z@?--FdE-bZ=1cv}90k=#urbkzWT<a1yv&9E5ZPAgOMX*K0(u+Ohf@vdznwUAQWa`Tl|"
    "pJmU!y#10$<%4(1fqIGhz>yg_3UglvaWC<5CD@*tYb&>Lpwd2d1NnPs>F%M$-b0JIhf97@yxGiVA#a8SKyzHEvc}kE$5zU6)yF65"
    "<LMgeIbPF6u=?0M7-x&0@xOO?nodN2u_uDFK;&%Q<^sU(uFdSOBcpPzXu+VU#9J_s0_B>KdfF6L{D8gy%F>L)1}brn+Wy*`bRi{Q"
    "ZQS@2UVPjVq7;AJvNnfvjEDhd-z|+@`fwlBRbi@D08wG*ZdZOGO6AmCsX&nn21OujqX<MY%aUN61^h8VWF(bCTX{@ys8k-sDe>d}"
    "Dc8LWyhI!!bzGS%#cIhk#30>>Pqx|>#0<+=%j}*47yfyDGEV+;{DTR35hLVn3^!!i-jIz_V6VjR4u%X4WHl(3R$C1m)S)kA-H=Xc"
    "-#|R1NQAW9ZC7fcK?LsP3%*rR5PkV{g*6l6j_+6jQmlZ8a=|uY6ujqH>v<FY@1AHp{a0Z_`F<C02fI(fmuwy6!D$rcw+M4#S*l@1"
    "G6$8-S!!IHv7K9un|53AmjbB-h@b7ZyLF4ZaBg=wa?zJ0-gm(Q2UT~e86-#&OqY$QEf22N=qR%W%8ApVVCiDaYB=(^(&LBH=(bgl"
    "zq*VWur><TcqL*E7=SroEaoU}x8E@5pqNu33FEML5aX{96?poQ0&g%qUHtyrOEt1E`%9m$u|%?||Kh+^MHB$Zs95U$InMHtJLFjk"
    "`&Wo2wtuPR2bb|7FMwN}P{>_*4={Fox39Dqzl=W-^)u@oJHYWN56a?mTuEG!U8>pd)YGvn+#xKS+Fux%LlKI>gxNTJc!gx}&x&C^"
    "MjMq5>*-*|!>UGw!$<wJy}r}|j0O)KB->N{Mi&#<!zZ}NPCMau%!aSfPSg|2i{h_@NSs>my0E2IDn}lP<2f1$$WdG@EEEPiMpmr6"
    "stPI5<0*kx1B=>ss3F1L0M_mGWZmo$`s4^tHBMO)%H$uFv3puroTI|xC}D99!q_zvYB4if_tYI7UW2Ja+Ad^L=>?Ks(dLz&@k;(m"
    "ej%It(Oi4_o8F?}F(#G^`?i#-3L3wki1RwdD_zCAzW9Q)_=1jlSrq0Gn~)f-Wu&yw-wv!YSPrN?RM^o|0Dc{(xkBDdELjxwyd4ou"
    "ZupFPLdxs04%xS`ESeOSP88@6%5Y<zPpm}^*p?g6-(V=L<J|N-eI}T59jbQlV9Frl0SL7o0Ecyjhl~dxRM@js>QtjcHRL)pBG<m)"
    "MF{N<FGBSq?3;VRI1ET!>F5wq&WXS=N8~8o&ibeu&>eN73{Jbns2dSgj7}mAKc(B8I&SF2e#F}#^zjMu*h7;{E5Q=r+7idIEy)@J"
    "BeRACx}bAm^i?|4p`@}X7ngJHu|bFHPRm0>j)w}oTrLxhVU!vet)m2oBA)|EFG}*(GWIbvK;lF_CC-dX37Qr;?~-gb%pzxLt=3AU"
    "+Fz99L?#B9#pX!&@~D<+4J?PTObZh>dK9zvURGm{)pJ%#o6U6bwG1KCaD-|&@75`h%dgP?MuEOjpl=lDHYgCA@t}=uwAq9QCbrQ9"
    "X2i^~gp>y$569zT;HaNi2(EH~i9%<yJ|~;Wrm#oJ`B`ui{*DPjMF7;g*ULD)T#&*Ji+{d(_3KmOS&~I4bK2I@)`TN#>Chyq;D{8p"
    "Bc}&)mLirnl9C*vW-3Vjg_a^Yrs2j5(2-Gr|4aI2V<r23i51iC?%?B=C0sF>J~(%&OncGXJSFLC-8+X1+O!T)QG<?+B#9zmqOtEN"
    "!MM>}1;d2IiSvnpCf-qzNhJfli~+wFw|Igx=(@$ga#*pyHb6n7vk)Z{S%?xob~gbc02EYr=v6UHK4NF{hR)Wro(?-J6NwDba2iXX"
    "`7y%spAo{!P?+JYb;@=J9hPf{7SE`;3~*jJw*FGQpmcEpM@+78l!4q)a2;wqfK~Ejq5%Wb1O3KQwAZei!Y;ELC#5Kq?(~2r^=&)`"
    "ppZ3J*G2*$FZ5EbVI5|xbX#Z&25W(bTML`L<Z2yLZ1R%JBrkcg<RzcqD<mWkd1eVjK9kDitMXJFdz9~KZ=wY~lF8RyN|5jO%F?_O"
    "YLT%PBB3Vl{(omGws{$cBd22fOCx$s4_-m8rL>YNW9AkOnmB2ctqGVb3C%KnmV!lt7CKX2N@i!0emm2>D=NFPV9<E*c=n*Y7Ef3C"
    "_GX)Zc?g8Ep~79_-!QEg%D&gC8T#F<Mr~4{a(kWZ!fTAkS%ca)+wjxkU-*9yUq#O`!TI=-kcp_W%#k62D2fRQz*h;6(fl^czThXX"
    "XD`>m?q>UO(R{P`F<R~73}ekN#eP&Y=qA|h!`Xjzt($0L#FF>>w%G4tUz@QD5@`g)d4yN-oa}Tpf3U*akiFOiml=klaF-V-gT)K{"
    "d$ix}q_dUVSfLbGdbKQNnth4#tB?@M{A!y$w9dL#*i}MQQc<&ONQu_X*#~{9JaCG!w2Fd&it{Hu)^@PMo@CRg5F+ea#WCX&k55Dt"
    "H!unMRBdTlCJwks?Of4z;MI54_GM=Vw<WuZKM~FGhi!m$r;~HKN}hk$4uj4S%bW7hvaC+LJ2yEv2|0wl$sznk4!@DZ>B!*{4JU{2"
    "Z%YoL!b38E91hr|USux~cX6<$N|BQ2^&xn`fZ(+<8SmhxY(gw4za}T2U4`pub_Mp@m0nx`_2vTTtK|Y%<6MU+f#h$^2oxjWeR{Z0"
    "cLVD258xg~POXZ6m~Hx-?PV0S%JQ_2{y)t}<j?yD<a{4AAO2NMBpyM_zO;nH*%=zZ&f3#J^J(<Qcz^W<P>T}-n8J|#=RBv=?SC(J"
    "Q&f{IKh>CwMk^x7fCCvs0h;k7yEjj=kIj=_#?j?BzVwYR-3Puj!s=unhcDT8oiEkbUCNvO=;lq{aNcAehd0^N^CsdEI>)5x^Q(=F"
    "H=R$!o9tn{>0BRRK~Ju!y}QfX@fMr0n|(+nlo%vQ*ygLkJCi9bl1*%i>1I3qERu8=l@;R_cCn`|%WHXCi<9UQ6r2G*9p|uKoo2w_"
    "_E8jERLyg4Lo#^i5ZPcK-BY0eoOQ3SLo6sS^-&}P49xwL4Pe~_Wq@qpH0~DDqZ%q7lv8z{=&cF~^rGn{0Z3!@hj5LdJC3I+Ln=(>"
    "s5W}L{(N>WWpUu(z_zE7ChSUJ?#)f{Jfsi9CQgkQD!xAZjEH;LS*vRc(Yd~tbJkv5)ip8jit~;Lh2_S=D<pMz4JyW7hBF%QS4CYe"
    "c@&4Yg5vF|Ofmh=VU2aGSYzGNh3|FKMe3w!10<k1>0of)v$>KbYp!Iq%YARxc-+O?@N-^hgyXld53iHdB2WQ_Q8LWQZ|b7C|Ke{m"
    "Q!R>i(&%N+bNUPEUx|oL!ruu_J>Biz6tp7DzE%@neWmZFneSZQ4(cw+^6m&({y26%$IQ-$N1i39-;gqnaA%YNn?EXlgoM<`R@zgp"
    "NYePixEX_Sf15_j9KsF{FQx6bXR<CY6NvSmk$@(h+d#AzD@qudzLfd(O?xCG5oM%Zq^lOWWLGePl48;_2HvF0QL)7xAgH(l?1}Ez"
    "V^4Jd=JrJQ5OzV=Ajl7a5xm>&qj$M?)=(yFi8q`_4&9OgRs{Dh#8~z-8-T+_6T1D$=hvg@Ng_kP#gb1HOOERN^C1-U9tD$|X&8tm"
    "#%n66rNO7u%WZzOzaW14D#4QU0a$z{fAFD`eW=<G%$-xuneXCNu$z}#v$zhn5#6R!lCQ@XMFnnE6%}}%rBqC)$*S}E5V(H|b9pt?"
    "G5QGt7F+7SF6wY0JvH`Srs(E{kjZ<Y>ekXHzrPNN(B}Ae_ijM|X=;LW)DLPzb2$`olGh2FC!GZn*gR0Z3xjV{*Yq0IoC{;N1S2%i"
    ";nYE|G=8g2qrk+3vd9lBQVxW#@rZ!aRj%g7x)0@QES&>ml5#bTUNJ<7zGIdb>((tV@*H;)zm==8ywsIbjFg&QTBoU-$lS)l)E_{B"
    "uKobqtQH0B`UB`fQW6BMc<dG0wxf%#dW!W(@<#2nr*JQ=#_O%sc*lrGr(~hbIzFe5-=&NxX&mC$?A)4IF*?8N5oQREh%obpd8Lfq"
    "QQn>M9SPY_iu)}+bgr%#LVzt3S67}2_y^(e$aHU5Wcs-CIaFbWvXIt+3Ny619IvV)MpFrndmJWN$&8{hrVN%rAz8X7j;xpv>{m<("
    "nimtI)9M?@R~5$G-t~3O`>~7Bb;5=9xVWj|l&<J4#ZBj_%Lhx15Oj%^_Fs}m5@DsYZ}e&joYal2r4w^S?&KxySVZAYyIHx|2e0x1"
    "$ot>{mmiTWM|sP4Sw+*B`#ie9H?sk@b<`!_uWA)^kC-;#$R41O_z%GVPj&Iu*W#=83vK!SdaL1?$qGBvjxzrEIQcIGocosngJ>(e"
    "A^J&qp(?6neqckR=je2uCwmtiR6MKn(QwOTuZ@rtAbtOSzxL6Z{8(f9`(RLSw;^4FEP2;Jq3v7kfC3l%w%OyiZ3wy!h>Y<21Y!8&"
    "rW#oHkM%oXe6U<B29h7PUH%rfKZKj|J7>l`<5j-~#Sg4`m(P+<p#^N_;riY3VY?g=uFK!bSCM~OJ_O5$AS%B_t%1o%<qvlzftvzR"
    "!R?nHQb2uXShxI9eTk|80&dg?ItMOP<sHO9k#un#d<@I11A`_OOgciV(IqoxANQ{B>UtO{Kqi(0Q9<;*F2AGCr~u&N+jX7fx*9oy"
    "4sWOsaBC?`=Y+>SVEEW5`q!^{CJ|Qqq!qzIebd@4@^&H9q|;Wd<34X&+s5a!CF+rV50|S?FlZJk%!H1+FjV$NpK4+BVp}pf!7k(k"
    "B`<^}C}qP#z1ihp4M)_piw~Jw!h3djgP4=~910sLDf>d+FR!x0D>Ag~T)UTG@NHu|H&&)=A!&qJ+tPb(Z0cnq6=-u2MeoOe2~}`V"
    "J5<53B?R8#{cTH|4^^P;M)*(#$Wl<p5eHxLgENL|$JOj0Jb;~i$uwATmiLU8jT322ry4KPLRI$F0qyn6<v0CglEYMVcka=)8TM@3"
    "%nBx`F<=C3^8gHF<^foKiCpHp%4V=Un`um9g@|+19>h?^-wtIny&H=)Qo_bJT!#17u47x)RCXQP0^jK1By{k8<+jn&hr@iZLp-ow"
    "jsKOzg!GDN`#WY7`&}MdjZNte)Iq`U8<`^Rcxe>m`J<e?gXrxr2d{B~lzME`cWg83@14zT^sP~>`rcJfX(AK`<gQI2EEtw%^S>2p"
    "nXFI?jno=ns)Y)tql0)3Tdu{n28F@(7r?&d<tXFgztx;mN@(ZN8Lv;0-6N{6fvDE?_SCiORC6i6P$ZPxApy=EQ6I-YPHj8Cku16n"
    "e6S4HlHg3|m?d_<!T$!yP`r!I^@m5L_dQl=Qi$rUq8x2uKx>2xVm2$DsP*^Gq#607l4BZZBot=qkuMa*DdEw7ju(uDBq3Mgyy$yd"
    "jjxiBlybOph5AV+JXhnH>X0A&^Lp?sR2yf@tu!rFARq1OfpHgiOiXCf#Dr?2DXU1yI{LHv)RDPe)-xvZ(x0^>Fp<Z+0+}$+Dnb<b"
    "?Fddh*@-L?wTfD$ah}rPRq7`4+t5S0h{gX%-9}ZIDr7=fncv{@5nl$#<};|IiAsFYj@$G!2$aS{J*c}rg4DCSB1k<pEp1E$>DaJn"
    "(0CPBZG5OMgk9k?^&D0>>ded|sf!qC=t^(~GO3r+vQfP5d8eX|J#Vt8V`{!+?Fbe_q2FGmVX*#waD@`Tt3t`+nQ4}EWp$d|#4HC+"
    "lA}@Wg{&}EV}THyK#uObB!d^RLlRfwfWota9ix(hyKgNuW>9<zl4QYr-D%L!Y28V>y$SMgw!?z8AS1oR%MH?(!IyZ?Xu<TQN*gXA"
    "SG2!4fO^SI^pE!s9t)31BPYe@o_uejs1_d-OIL3~XCIJT+6ZL>ivw<k(u%9Mgj82TVi4)>x`dEMot0i4b&UW=MT<4oVUBxo_R^Pe"
    "oD}9#d<4G)+o=5g<dNi=J_+<9g_PQ8DUB2-Yth`6vBFUJ(3$I5El$hZ3iK_4*O=xt!V>>dydXKpVT)1IF_u-|lhtSmQnv|*Udjri"
    "8<S_>@+ciuT~+tixND`%&^>;6rcox`>Oc>wG$43p{JP*BSeK+q^7w@fZ(n|B1nutMK7RGX8{{5(_1ztUB`ta_zEiB#dq<qRM4yBL"
    "dE-xfU}rePd)>Ci9fIZ5WA|S72tWQI*WMus884d((!qLNrH;uonbz+99AsB-!u<Q=I`~GYTq5lMP(H=jpJfV5e@7#r0-U67`aa#M"
    "<KmN!65Vm4E-*YUJ_yt~m>q@-!?azY7)4Wdd!;SW#YwFc_2y5A)eWmPnJoS2kG?P<Ssktwza?xEJ{kfwzGGT|tEr?Fui#W#g;*K7"
    "7+c=j(iCFQVS%nOsyX&n^}CfhccSF#f@CTDzLhEJfWv0T>Qb*&)+dGLo5;+q%*&z*EK~{LYyb|>S8*|I%gKR}h54&=izhA!Q(F|M"
    "riIGVCEvYpUidGbYBH1C(_f}Ra<yG$c!9gJ{CSXOVeyNx6sE~ku@rWBak<Ze)yK;;-bd?la&gJFDuS-F^{OmrPTv}}HySt{nOGj<"
    "`CuJ{X5JBlJgn(jy*f<w%d73>73tuC2yWY8WsyH+)F!k~t<40Gy&+)%F9a|u7MyYEULyLw{gQ-55Xk(=4?n(m`uoebAD+E>`NNs!"
    "$+1vZ<D6)w5Z2=>(d0W!j6I;awrKKeizYZX)n#4s-Cqja0bt~mKcxX-m*Rx3#ZPD#6I#mfB~@((fibTWJe_<89kI)eTTE-~rgg_o"
    ">mGDbp5TA=$(o>UQh)5Ez7{c@$Hm6pcyuZ)lDx*!4-v1=@gD(Cz&K8Yhb9v>m;MI-wkYNnrb2g^VY#-95;;QZuskMYMp{70m=_zO"
    "LO%@H`e!t9z-<T3AU0q{5*&bkT(DKvY=&=cBmpmWH6_*p7=WreXB|w{nU<-#j*O`~B~x`<Ociu8Rc8cKbzSArf9E=$=eueq<V?<l"
    "oC(&cU_!2UAYS7ikouy7(so;9SOxyAbhA2>@vEAnc(RBd?tm(KZ&QvroaQf&M)PTuVkgaivr6OLZV=UPz1pAddr$@-8mLsGsg-KR"
    "g^5f}CuT7ztxZr^feM_PKs)#B!D)KER&$WciVixueH=m~O-}2gDB>yWsEX$t^^jTO2)gJ(ADZQ=;siC|JuH8`4$|N{`(B{$c&q0v"
    "GZ-uJ6q*^@_-%<t6nL19m-W&8)d#Ga@|>T)=;(n4&2GMCTg8ulO5=UPLL}_{a=_kqw~w3F#_3y{OXZCxmp(WkNq{okv_5N9Xmqz}"
    "sLJXP9@Xf;CH_{I)R}~~`lhP$vwfb&QEw5ddTqc}uyuCc&BnTz8C2Dp8KjaRNg;7s6dVjN2G>jOtF`)$N@DDY<_6tjW9JB_q2s!|"
    "bdw$7^06iKT}as$_Q@Y0S$D8er(mN{vyTN=bPmNC>zjRi&bS13lmslHjs!q&gV>7wYsQdOeR!eCsp3BL=x9g0^Gh`F&co4n9^R)r"
    "zjP<N^Iz57_Q!e0dnh+ch3&_*YD$SJ&r6zMIw`QM{*e)@t8n%4>2CL?2#yQ0lkV1@kcOh^n-q@GQ~O7y+{hzRGGdD!)b-Hk7i}v#"
    "Iz!|fd#Pg7P_<kP0qJ}wDJ)}<wNaqLd=+FR_}c33k_ZrObXt=tdGP2oz#os>T_9JRyJ*0G96bZ7QbkP|kz>w?#BDiOCn-t_$qq?U"
    "gtli^9kwG$v8Ew?nqBgsu)Qw*{=|>!o%-CZX36<HkLR0R98^UB)b%gSXgt2IzlCLjWY)^IqOu@H>_z>(SwyBj*H=Dp0ml#9EZGHL"
    "ehD!qt=hm8<c0m#5R{@qKP~jC8*ct&9Yz`6lCu}}$on0$(T`gL7oU@pzz4#e1C7TAok!oD^`Nf;2)QP_?aVrDIg*PY3r~gy+^U0q"
    "B~i9m%no)vVqPtNg`PIZ@N=9NHy7e7oL1aZRbWAxj=;4f*^$=0Cdu+bb_#{rSM{;u`8in1N^StLin&y03fk5aR?8}#|4rOMWmBo@"
    "7dU{45Kx2<RPENJQ3RD8$F9N|EVl55QS-QyHbk^x8)6kd&3M|f9(7kZ#&+Z|!?a6uNKxf3RsH5`aX<*Bs>J~zV&a@-wwwe=2>5yN"
    "L+OzNf2rS5<`qL|k7Z`BgVo32GW<2T9!}yU^*`{`r}?KXDb#sdt?Kj*5i98IU0D%4Itg1slr2*Bpn%-0_ff}@&^?s~-xMN_T{xl)"
    "NV^hhOn8eDhbQO8;J9kN)HGkLz40fic}3*%Mj_V*<7{>%!Px;)pCrGtBYEHQ4qyJn?e?#AjxgMYHFYr)1i>W5Ob~><a}lrdJozci"
    "Ph|R$j3{x3?{O$b{g9&K??b&Er0MSjRY*~Q6Jb8_`)@D15rBDGb{+=hawX%$Nf=?q8R6N8r}Po?ee;EuNm>#sLSnV&`WYV!KOWN}"
    "Ypv^$1(^m}>vn%ES2!`TA=<i&?rFfJwm9<p+wFB2lP+KaCGzdDQ~ZW6f@XY2DX)_B-TBi?On12|RxBHRTe8rn6~!jOw5Qe#Q;B&+"
    "B{Xc5k;=Lkf~Bo2f1Q#d9=Tb2L2<pVj$vp)DAno&??CuGUaRbXf?Vf&ynnk;cve2sim%#-x*Oj{bc>gI5?txtgPyFZ+lB{;$%E7L"
    "(5@{xkCHtxvV}oiKXDr`TA%h3g8ikIq~VdD?Khh+4c7#%TdBqhGaL&F_m0Hr_50fwb6-GM#{UKwlb3V?j)rpk(WeMlZQoQZU!1A>"
    "LO}ebrP2a=HuOqB&xT$U0Kg+OER$LqVU@rZkfJbkd%Abe`B50v#<sfb!peOk^1;cw=bbSxRgd4MPbTCcvN?8bYr}yP>Z-DhdvLvb"
    "etzEFb&G=InAOhZ=h7!nBTev|&FC9szp7@jk6Wk2!ss!5A7Q6ZAv-`)C_a>+nLlj(BT5Lf9XXded1K8s<XkcW2j6>>wr{GePDyQb"
    "azed@SWC0l+iX?-uHL+68c7)kpa8SsT&<>>8^sb_`#?+Z8QgMh*%Abs<Z{V(Ii=|>T$j^C=0R|mO;_x;^eB7ZVsNQda6_oGN!_l^"
    "98z^bjV12pFk9R}R!<|}V!b}qtE&v3UC$F?2Pw;2ly9X)xaJ3<lW3*c{8Jd_nd*_!BbhNmtwf3_EwvENl=euD78UhL2u<6kDVDd1"
    "xc<v_x7%hXkNznmKA*PhuoZqzH$j?I?hfeL>Govt0_k=c-SQX>CSCb?c;q}Pdj;N<O{{SyyEFp$_&|%W9HuL#E2<Sm_7Xt8uS%1v"
    "x24mZ*4IR004GIl=Wy4kUU;^@nD1gdQ005_A4~3-G~duBSa#jkbSp=ZONnv7N4wDM`L;14l-*yaBW8lXyLHgAJS4)vx<esc4kafX"
    "U9~Fj*V;!UC~&<As~YggZYRw)P9dfKMNkn~M#RZrfv%+?1jlWU3)HT5P^6^e|CUA&{c{)q>Xdb##_SzrGw4wO8Rqx|aR{j)^{f;O"
    "cUd5pny5SN-RmDEG&*jGcM!WOZO0!})oRHrs>@nQ2(*muxcIHE&VgtZgoC0NV>KW<qr??WG}%><$$<Ey(}Ga2g4%-Mu8l;;me-p)"
    "(F4Z)&Q=qseEjaLL%_K!=k9by?wv>Z6jhrLV+ztO+T6%O)yn2Tm1_hO;S=QX2~vFWEse6m;uEcT!6xDaOw33Vsi8+Cct`rjcWiQB"
    "L;~HZs#7A8(?%p^Zla?v!q^Lu)HMi~K)cEMDv;0OcozndIUH@1A!(P?1XV40uYkPBhb6&pSvVCNDaC|SH54{rf}vms?pp_ESd1ZV"
    "36$%<4oC=hL}YVGuNk1POyRVnSO%Qz9|lLu#>*`?a#|%hOB&q8DhE{#;_}uHh=~$jZjP$PCl+UP4v^N#9Wqwu0JW{ofvv9A%dFV5"
    "cpGP6OKqHjb=6}G#K8eod0}SM9i(q&5rbnbV({1&u|y{pEUv;}mtW~!^T%cJiDh7}p86IkgGG;R@e;3_eYk4^RTeM!SaOFPg@0ka"
    "kviWKYk*JL>Uq5++@ptqNo}8(q}1I7{BLJB9>@aJF}?kjkb*8I$n-E=Z)Cw!JT|V8J(G2_q~#Enj2_>ze)cY(FSbtUs7ehidvF)V"
    "VM&Ja1j7{;Fw+w;^VI3?Iz$Vb8}=M(>Yyv)RDk6wor8qhpDh*udZ!lt3(kDcb+o=h-9a0qVKn*jt*nPKfuofP!Voz=6U38bV<-x7"
    "FikJ*VD>glulJw1)~*b+w1lPB8`>j-q(>3XlM=c|ni|9HR+=3dLgZgn=LrK7u#C*<Tr_>Un)ONREQ9s?cg$e%-B$=fo!geA;U?46"
    "nh?Hua}}iF`ZaznOiA8MW|%=N-m8Sh*?(9CtE*6te-Ap6o`u2zYIuu~$HO@b0Dm@1ee+n}g5w4T5!!v+3pVdwu*In=SOE|nnkyOo"
    "wtG4>ZM}uUz~3h!<(;v~UDL)%PJS<X*qw9|gyOMYM-QOtjF<eANE?7y#t)%DhZho9yD-Dy${g5bc@GtgwkA;1R)SD%a=GcmtlF2#"
    "Iy@Y#GSh-scv30`xZNcQI{fbwmLzbM5gVPPJBm}%nfK3dLMZ6Qd5RDSaf^Lr#7-1kw}?7@eyQ1VZ}_&4-U3ffXbSiBI?Pt-wy=x|"
    "3xZaM(;D5<f>bBPBbry0vUl#Jh~;Pt7amr`V$8GD%cC&Qt{C&I>o7sVzJl5}cS@{xVLzrFBP7wPh-ci;5rS8JxnUPHajulgOJh<2"
    "WP@;np%NwuwWR8-M$R0`YH7A-YaLb4?Pg-8i8!WN6`HKPe*#>~UR7@<W15I>n`J2?89Z%~PIN>i1~UFKFO=PiDy2kzE8GpgXvS%w"
    "tm<mm(l%O$DY12k=7w=iWu<kt*zxWDsmvU_9l_VY9%V!tQ9Rn9Ja8Hk41Zddl9p_b?Tj*j8T9@fYXq}zqaqBQ+tWIf6>4c!S4q-9"
    "(7X!%0MjDsU8+q>j)Bm9(e{tMBE|<dwjvvnRb)dQ$~ay6QW^HF*M^W(zdM9B#6@ZYdB;U(U^Q~*FxAL`&~nk$w_G$YNv*9?4jd@X"
    "JD+Ca&gO@J$<}F-5VX>SH(67zX4WN{HPFqv96PJNXPY-!d$WT8zwC^vE`rlNI@hQ&=|G;o<c+F1?dxk!Q~lK+T9Z~>geR?L@8422"
    "d#`dP(Er??3&m&lOORfYCdcwK^K~W}Bb;c@crvI0FK{hYrb^%Dbnf)c>3}@9L1N~TGEZ+f1D(#UMOOkfw(_a!1^T>q!><)&S6=PG"
    "9}v&wj|w<h)&<f5(#1)er|nD?C#}!pIc|2N&MZ2k)dHo?UZ%4!?XU<QX?EH>Xc~!jbs{W>$=wugBV!3v6}D;8H>d0U2$+VObu|dD"
    "Z2su`tyV~$uKA-mX!7QdfSNy<mdf6tTPhoZJ)osBkVm?EMm?3i$=g|a6P%n%2T=C2G*mQtl+6e3@-E8<o-Pg5p7`c^Ky!1Qb`vvn"
    "(3|T)C2RN&{O}aKfNDhdCr5N&yHI}=qAU9|9stojN9nYd`XME|-yx3H`*926DDRi>R4fk-igj@{yCU`yuHs>8@Ai7lL+9OTqT_ev"
    "h)zj#mWLuET*ll1Nd)T7svS%sd~iGx;WMeL>$PFepH3u22S8F^P0on&h3f89D^^h`b%`|-&sqhLBFDU0)v`<zaJxw2#J9zFWh~n5"
    "+gaTlG}Ybmj&--(2^OKeTfWS|Zr_qUj>aUr)FwBo7dY^B5m9Jb!m*V3^V|b_O4*79Z4Vd*U29XKP{V<}cTi{V9fSV$c$5)+cQo0A"
    "hUYs?V>qxJ+BMUjWE1T>u!%3@=+a;#g~!CILv_8rL0;q$(GrLT>P<%zXncT4pbc?`G?4-9mM}6&;dt*GvO*eR{J7rcKWu|td|C1V"
    "E^dX3q(io{{QeLJv2_>+F|vJayPTn22fG}^i1GNh>Q8GqCz!awHJKK5I%yBv;d=C%fZ&zXR|u|KxKm-l9_?F2@?Z!_Yj$#nhyc>N"
    "Eqndq033IKK7o!3_DI(|N#B&nlQ<UaK&CbXk4*Xvs#lMX;^%E-F7G1;8a4;+JR5k3vqAdAK5gUgKG}z7MTd>-Y_SMG2iM6iJWak}"
    "5+4Q8mrqw=8lK`iIG}CtsFSf<mG=KEs-;&I#P}M>iu#nd7UHa}x0ZmT#SSA{FH?ve7Prt-hM2K#a`pkoz-Vbx$>$b~mbR9b*qs>L"
    "%XWYqe@vX-Ep8JUd9nL#6Aj5|Q1M6|oRKnw!cuUSF>|3V<6e*?i>JFVt;FVsT~QN)kxw<i07m1gh^?zg1h)C6id8DTtZ$-HK4`8)"
    "I~f3Ri7udH{;G(W%P_r)F;*G<T0W`gj17zpc=}-5?&Bd>W}ELq^_?+B5)(GyIvS8IV~~}oKMGiDaD!&Q)4l;q8Q!D|9v;oy&Y>cP"
    "$}dEnKpJb%YE>#XoYO9yYX(Ps4QsL5O>>Nn`E{Ia@j}CA`#g^$C5j5Pr5x*=+7Cs;))+M5`(D_Vud78=Qw3XAg9w7&)%xT;C$;<d"
    "Yj_#lgMD0@G(OcVwCI7VdXURxuxVOKU*i(#hW4s(pJ!6*lFN4(?6fZRWxmz{nJ@H}l@huOw%7{x_rTmpb!&{ulHWooX-QSZP`^_F"
    "(vcOVtc;@-UYbn|l09QDE^QI=NkQkN>vo&x_F3tt5p5J5Jk8S^D-1cKXU-W#KBr8hwb})Oj4<&$53jS6cXyMJA{!l%kRp3PVkt3p"
    "oJZ^M^Q(=*JFKUw(DLq<okj3u_*$M`HO11Uvku5Ahg=$CRnw^I?#LHYww7H)`7o9tzGV}z6!pwOsG(kZD+U~1Goz=y0_ywwO_U3v"
    "F8bbVQhEP`ss=SGHqVQmx{9UAQ{wrKHGs*8hg{+!S$8{uumXz^DUK+-kG`AH?J7Ub+LR*B@rH!!SsXo2LrgT9+Ztz!XZvVf^@Zjr"
    "1>~hlmQd`IFl~3uWr$qk#_5`r6(xt#BErecg)<wDsSt2M$oubGA+Ov<<0=~Pl_r_7?J;9Z8mTjbJ6(L|!C(Ie+PLY5RG9$)"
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
