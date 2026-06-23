from django.urls import path
from . import views

urlpatterns = [
    # 1. 画面描画（テンプレート表示）用
    path('', views.overview_view, name='overview'),
    path('dashboard/', views.dashboard_view, name='dashboard_all'),
    path('dashboard/<str:device_type>/', views.dashboard_view, name='dashboard_single'),

    # 2. Node-REDからのデータ受信（ここを新関数に一本化！）
    path('api/receive_room_metric/', views.receive_room_metric, name='receive_room_metric'),

    # 3. フロントエンド初期ロード・データ取得用 REST API
    path('api/dashboard/', views.dashboard_api, name='dashboard_api'),
    path('api/room/<str:room_id>/', views.latest_room_metric, name='latest_room_metric_all'),
    path('api/room/<str:room_id>/<str:metric_type>/', views.latest_room_metric, name='latest_room_metric'),
]