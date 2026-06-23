# inventory/routing.py の修正イメージ

from django.urls import re_path
from . import consumers

websocket_urlpatterns = [
    # 🛠️ クラス名を StatusConsumer から IoTConsumer に修正！
    # 🛠️ パスも overview.html の要求（/ws/iot/）に合わせます
    re_path(r"ws/iot/$", consumers.IoTConsumer.as_asgi()),
]