from django.db import models


class Room(models.Model):
    """住宅内の「部屋・階」を管理するモデル。"""
    room_id = models.CharField(max_length=50, unique=True)  # 例: 'kitchen', 'laundry', 'secondfloor'
    name = models.CharField(max_length=50)  # 例: '1F キッチン', 'B1 洗面所'

    def __str__(self):
        return f"{self.room_id} ({self.name})"


class Device(models.Model):
    """すべてのIoTデバイス（家電、センサー等）を統合管理するマスターモデル。"""
    DEVICE_TYPE_CHOICES = [
        ("washer", "Washer (洗濯機)"),
        ("dishwasher", "Dishwasher (食洗機)"),
        ("room_sensor", "Room Sensor (環境センサー)"),
        ("solar", "Solar Power Generation (住宅用太陽光発電)"),
        ("smart_meter", "Smart Meter (スマートメーター/電力量計)"),
        ("battery", "Storage Battery (住宅用蓄電池)"),
    ]

    """このデバイスがメインで取り扱う計測の種類（マスタ登録時に選べるようにする）"""
    METRIC_TYPE_CHOICES = [
        ("temperature", "Temperature (温度)"),
        ("weight", "Weight (洗剤重量)"),
        ("motion", "Human Detection (人検知)"),
        ("operating_status", "Operating Status (稼働状態)"),
        ("humidity", "Humidity (湿度)"),
        ("instantaneous_generation", "Instantaneous Generation (瞬時発電電力)"),
        ("cumulative_energy", "Cumulative Energy (積算電力量)"),
        ("battery_level", "Battery Level (蓄電残量: %)"),
        ("instantaneous_power", "Instantaneous Charge/Discharge Power (瞬時充放電電力: W)"),
    ]

    device_id = models.CharField(max_length=50, unique=True)  # 例: 'washer', 'b1-motion'
    device_type = models.CharField(max_length=50, choices=DEVICE_TYPE_CHOICES)
    name = models.CharField(max_length=50, blank=True, null=True)  # 例: 'B1人感センサー'

    """Admin画面からデバイスを追加する際、何のセンサーかを選べるようにフィールドを追加"""
    metric_type = models.CharField(
        max_length=50,
        choices=METRIC_TYPE_CHOICES,
        blank=True,
        null=True,
        help_text="センサーの場合、何の値を測るセンサーか選択してください（家電本体は空欄でOK）"
    )

    room = models.ForeignKey(Room, on_delete=models.SET_NULL, null=True, blank=True, related_name="devices")
    raw_eoj = models.CharField(max_length=6, unique=True, blank=True, null=True)  # 例: '000701', '001101'

    def __str__(self):
        return f"{self.device_id} [{self.get_device_type_display()}]"


class MetricEvent(models.Model):
    """すべてのデバイスから送られてくる時系列データを一元管理する万能ログモデル。"""
    METRIC_CHOICES = [
        ("temperature", "Temperature (温度)"),
        ("weight", "Weight (洗剤重量)"),
        ("motion", "Human Detection (人検知)"),
        ("operating_status", "Operating Status (稼働状態: 1=RUNNING, 0=PAUSED)"),
        ("humidity", "Humidity (湿度)"),
        ("instantaneous_generation", "Instantaneous Generation (瞬時発電電力: W)"),
        ("cumulative_energy", "Cumulative Energy (積算電力量: kWh)"),
    ]

    device = models.ForeignKey(Device, on_delete=models.CASCADE, related_name="metric_events")
    metric_type = models.CharField(max_length=50, choices=METRIC_CHOICES)
    value = models.FloatField()
    unit = models.CharField(max_length=50, blank=True, null=True)  # 例: '°C', 'kg'
    timestamp = models.DateTimeField(auto_now_add=True)

    def __str__(self):
        unit_str = self.unit if self.unit else ""
        return f"[{self.timestamp.strftime('%Y-%m-%d %H:%M:%S')}] {self.device.device_id} - {self.metric_type}: {self.value} {unit_str}"