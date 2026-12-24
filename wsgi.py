import os

os.environ.setdefault("TW_HOSTED", "1")
os.environ.setdefault(
    "TW_LOCAL_DATA_DIR",
    os.path.join(os.path.dirname(os.path.abspath(__file__)), "data"),
)

from twitter_local_server_en import application  # noqa: E402,F401
