import json
from datetime import timedelta
from django.shortcuts import render
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils import timezone
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from .models import Room, Device, MetricEvent


# =========================================================
# 1. 状態判定・ヘルパー関数（ビジネスロジック）
# =========================================================

def get_inventory_state(metric_type, value):
    """洗剤残量などの重量からインベントリ状態を判定"""
    if metric_type != "weight" or value is None:
        return "UNKNOWN"
    if value <= 1:
        return "EMPTY"
    elif value <= 5:
        return "LOW"
    else:
        return "NORMAL"


def get_communication_state(latest_timestamp, now=None):
    """最終通信時刻からオンライン/オフラインを判定（30秒閾値）"""
    if latest_timestamp is None:
        return "OFFLINE"
    if now is None:
        now = timezone.now()
    if latest_timestamp >= now - timedelta(seconds=30):
        return "ONLINE"
    return "OFFLINE"


def get_alarm_state(communication_state, inventory_state):
    """デバイスの各種状態からアラートレベルを判定"""
    if communication_state == "OFFLINE":
        return {
            "level": "ALARM",
            "message": "Communication lost",
        }
    if inventory_state in ["EMPTY", "LOW"]:
        return {
            "level": "WARNING",
            "message": f"Inventory {inventory_state.lower()}",
        }
    return {
        "level": "NORMAL",
        "message": ""
    }


def build_device_payload(device):
    """
    特定のDeviceレコードを元に最新ステータスを組み立てる。
    グラフ用に、過去10件分の重量の履歴（時系列データ）もあわせて返します。
    """
    latest_weight = None
    weight_history_data = []

    if device.room:
        latest_weight = MetricEvent.objects.filter(
            device__room=device.room,
            metric_type="weight"
        ).order_by("-timestamp").first()

        history_events = MetricEvent.objects.filter(
            device__room=device.room,
            metric_type="weight"
        ).order_by("-timestamp")[:10]

        weight_history_data = reversed(list(history_events))

    latest_status = MetricEvent.objects.filter(
        device=device, metric_type="operating_status"
    ).order_by("-timestamp").first()

    weight_value = latest_weight.value if latest_weight else None
    weight_timestamp = latest_weight.timestamp if latest_weight else None

    operating_str = "UNKNOWN"
    if latest_status:
        operating_str = "RUNNING" if latest_status.value == 1.0 else "PAUSED"
    status_timestamp = latest_status.timestamp if latest_status else None

    timestamps = [t for t in [weight_timestamp, status_timestamp] if t is not None]
    latest_timestamp = max(timestamps) if timestamps else None
    power_str = "ON" if latest_status else "OFF"

    comm_state = get_communication_state(latest_timestamp)
    inv_state = get_inventory_state("weight", weight_value)
    alarm = get_alarm_state(comm_state, inv_state)

    history_list = []
    for h in weight_history_data:
        local_time = timezone.localtime(h.timestamp).strftime("%H:%M:%S")
        history_list.append({
            "time": local_time,
            "value": h.value
        })

    return {
        "weight": {
            "value": weight_value,
            "timestamp": weight_timestamp.isoformat() if weight_timestamp else None,
            "history": history_list
        },
        "status": {
            "power_status": power_str,
            "operating_status": operating_str,
            "timestamp": status_timestamp.isoformat() if status_timestamp else None,
        },
        "communication": {
            "state": comm_state,
            "timestamp": latest_timestamp.isoformat() if latest_timestamp else None,
        },
        "inventory": {
            "state": inv_state,
        },
        "alarm": alarm,
    }


# =========================================================
# 2. Node-RED データ受信エンドポイント
# =========================================================

@csrf_exempt
def receive_room_metric(request):
    """Node-REDからのデータを受け取り、保存してWebSocketでリアルタイムプッシュを行う"""
    if request.method != "POST":
        return JsonResponse({"error": "POST only"}, status=405)

    try:
        body = request.body.decode("utf-8")
        data = json.loads(body)

        # 1. EOJからデバイスを特定
        raw_eoj = data.get("raw_eoj")
        raw_eoj = (raw_eoj or "").upper()
        if not raw_eoj:
            return JsonResponse({"error": "raw_eoj is required"}, status=400)

        device = Device.objects.filter(raw_eoj=raw_eoj).first()
        if not device:
            return JsonResponse({"error": f"Device {raw_eoj} not found"}, status=444)

        # 2. metric_type の特定
        metric_type = data.get("metric_type")
        if not metric_type:
            return JsonResponse({"error": "metric_type is required"}, status=400)

        metric_type = metric_type.lower()

        # 3. 値の抽出
        value = float(data.get("value", 0))
        unit = data.get("unit") or None

        # 4. データベースへ保存
        event = MetricEvent.objects.create(
            device=device,
            metric_type=metric_type,
            value=value,
            unit=unit
        )

        # =========================================================
        # 📊 リアルタイムWebSocket配信処理（エネルギー・センサー・家電）
        # =========================================================
        channel_layer = get_channel_layer()
        ws_payload = None

        # --- ① HEMS・エネルギー系データの判定（4つの計測タイプを一元管理） ---
        if metric_type == "instantaneous_generation":
            # ☀️ 太陽光発電：WからkWに変換
            kw_value = value / 1000.0
            ws_payload = {
                "type": "energy_metric",
                "metric_type": "solar-power",
                "value": kw_value
            }

        elif metric_type == "cumulative_energy":
            # ⚡ スマートメーター：kWhのまま
            ws_payload = {
                "type": "energy_metric",
                "metric_type": "smart-meter",
                "value": value
            }

        elif metric_type == "battery_level":
            # 🔋 蓄電池残量：%のまま
            ws_payload = {
                "type": "energy_metric",
                "metric_type": "battery-level",
                "value": value
            }

        elif metric_type == "instantaneous_power":
            # 🔋 蓄電池充放電電力：WからkWに変換
            kw_value = value / 1000.0
            ws_payload = {
                "type": "energy_metric",
                "metric_type": "battery-power",
                "value": kw_value
            }

        # エネルギー系データが生成された場合は、ここでグループ送信して即時終了
        if ws_payload:
            async_to_sync(channel_layer.group_send)(
                "status_updates",
                {
                    "type": "status_message",
                    "data": ws_payload
                }
            )
            return JsonResponse({"message": "Success (Energy)", "device_id": device.device_id, "metric_type": metric_type})

        # --- ② 標準ルームセンサー（温度、人検知、湿度）の判定 ---
        if metric_type in ["temperature", "motion", "humidity"]:
            room_id = device.room.room_id if device.room else "kitchen"
            ws_payload = {
                "type": "room_metric",
                "room_id": room_id,
                "device_id": device.device_id,
                "metric_type": metric_type,
                "value": event.value
            }
            async_to_sync(channel_layer.group_send)(
                "status_updates",
                {
                    "type": "status_message",
                    "data": ws_payload
                }
            )

        # --- ③ 家電（洗濯機、食洗機）の稼働状態 / 重量の判定 ---
        else:
            target_rooms = [device.room] if device.room else Room.objects.all()
            related_appliances = Device.objects.filter(
                room__in=target_rooms,
                device_type__in=["washer", "dishwasher"]
            )
            for app in related_appliances:
                ws_payload = {
                    "type": "device_status",
                    "device_id": app.device_id,
                    "payload": build_device_payload(app)
                }
                async_to_sync(channel_layer.group_send)(
                    "status_updates",
                    {
                        "type": "status_message",
                        "data": ws_payload
                    }
                )

        return JsonResponse({"message": "Success", "device_id": device.device_id, "metric_type": metric_type})

    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)


# =========================================================
# 3. 画面描画用 View (初期ロード用)
# =========================================================

def overview_view(request):
    """すべての部屋 of 最新環境データと人検知状態、HEMSデータを初期画面に埋め込む"""
    rooms = Room.objects.all()
    context = {}

    # --- ルームセンサーデータの取得 ---
    for room in rooms:
        # 1. 温度の取得
        latest_temp = MetricEvent.objects.filter(
            device__room=room,
            metric_type="temperature"
        ).order_by("-timestamp").first()
        context[f"{room.room_id}_temp"] = latest_temp.value if latest_temp else "--"

        # 2. 人検知の取得
        latest_motion = MetricEvent.objects.filter(
            device__room=room,
            metric_type="motion"
        ).order_by("-timestamp").first()
        context[f"{room.room_id}_motion"] = int(latest_motion.value) if latest_motion else 0

        # 3. 湿度の取得
        latest_humidity = MetricEvent.objects.filter(
            device__room=room,
            metric_type="humidity"
        ).order_by("-timestamp").first()
        context[f"{room.room_id}_humidity"] = latest_humidity.value if latest_humidity else "--"

    # --- HEMS エネルギーデータの取得 (初期表示用) ---
    # ☀️ 瞬時発電電力（W）を取得して kW に変換
    latest_solar = MetricEvent.objects.filter(
        metric_type="instantaneous_generation"
    ).order_by("-timestamp").first()
    if latest_solar:
        context["solar_power_value"] = latest_solar.value / 1000.0
    else:
        context["solar_power_value"] = "--"

    # ⚡ 積算電力量（kWh）を取得
    latest_energy = MetricEvent.objects.filter(
        metric_type="cumulative_energy"
    ).order_by("-timestamp").first()
    if latest_energy:
        context["smart_meter_value"] = latest_energy.value
    else:
        context["smart_meter_value"] = "--"

    # 🔋 蓄電池残量（%）を取得
    latest_battery_level = MetricEvent.objects.filter(
        metric_type="battery_level"
    ).order_by("-timestamp").first()
    context["battery_level_value"] = int(latest_battery_level.value) if latest_battery_level else "--"

    # 🔋 蓄電池充放電電力（W）を取得して kW に変換
    latest_battery_power = MetricEvent.objects.filter(
        metric_type="instantaneous_power"
    ).order_by("-timestamp").first()
    context["battery_power_value"] = latest_battery_power.value / 1000.0 if latest_battery_power else "--"

    return render(request, "inventory/overview.html", context)


def dashboard_view(request, device_type=None):
    return render(request, "inventory/dashboard.html", {"device_type": device_type})


# =========================================================
# 4. REST API（ダッシュボード用初期ロード）
# =========================================================

def dashboard_api(request):
    response_data = {}
    for d_type in ["washer", "dishwasher"]:
        device = Device.objects.filter(device_id=d_type).first()
        if device:
            response_data[d_type] = build_device_payload(device)
        else:
            response_data[d_type] = None
    return JsonResponse(response_data)


def latest_room_metric(request, room_id, metric_type=None):
    try:
        room = Room.objects.filter(room_id=room_id).first()
        if not room:
            return JsonResponse({"message": "Room not found"}, status=404)

        events = MetricEvent.objects.filter(device__room=room)
        if metric_type:
            events = events.filter(metric_type=metric_type.lower())

        latest_event = events.select_related("device").order_by("-timestamp").first()
        if not latest_event:
            return JsonResponse({"message": "No metric data found"}, status=404)

        return JsonResponse({
            "room_id": room.room_id,
            "room_name": room.name,
            "message": "ok",
            "data": {
                "device_id": latest_event.device.device_id,
                "device_type": latest_event.device.device_type,
                "metric_type": latest_event.metric_type,
                "value": latest_event.value,
                "unit": latest_event.unit,
                "timestamp": latest_event.timestamp.isoformat(),
            }
        })
    except Exception as e:
        return JsonResponse({"error": str(e)}, status=400)