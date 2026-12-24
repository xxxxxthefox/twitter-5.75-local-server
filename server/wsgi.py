# -*- coding: utf-8 -*-
"""نقطة دخول WSGI للاستضافة الدائمة المجانية (PythonAnywhere / alwaysdata).

في PythonAnywhere: اجعل ملف WSGI الخاص بتطبيق الويب يشير إلى هذا المجلد
ويستورد application من هنا، أو انسخ محتوى هذا الملف إليه مع ضبط المسار.
اضبط متغيرات البيئة في إعدادات الاستضافة (لا تكتبها هنا ولا تنشرها):
  TW_HOSTED=1
  TW_ADMIN_PASSWORD=<كلمة مرور قوية 12 حرفًا على الأقل، ليست كلمة مرورك الحقيقية>
  TW_PUBLIC_BASE_URL=https://username.pythonanywhere.com
  TW_LOCAL_DATA_DIR=/home/username/twitter75-data
  TW_REGISTRATION_OPEN=0   (اختياري؛ الافتراضي مغلق في وضع الاستضافة)
  TW_SERVER_NAME=اسم خادمك            (اختياري؛ يظهر في شاشة الخوادم)
  TW_SERVER_DESCRIPTION=وصف قصير      (اختياري؛ يتقدمان على إعداد الأدمن)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("TW_HOSTED", "1")

from twitter_local_server import application  # noqa: E402,F401
