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
DEFAULT_VERSION_CODE = 4040013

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
URL_OVERRIDES = [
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
BARE_HOSTS = [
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
    for pat, repl in URL_OVERRIDES:
        text = re.sub(pat, repl.replace("\\", "\\\\"), text)
    text = HOST_RE.sub(LOCAL, text)
    for old, new in BARE_HOSTS:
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
                      'const-string/jumbo v0, "http"', 1)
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
                             'const-string/jumbo v1, "http"', 1))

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
    print("اكتملت التعديلات الخفية كلها")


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
    args = ap.parse_args()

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
