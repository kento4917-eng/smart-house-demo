from django.contrib import admin
# 古い DeviceEvent, DeviceStatusLog を削除し、新しいモデルだけにする
from .models import Room, Device, MetricEvent

# 管理画面で各データを一覧・管理できるように登録
@admin.register(Room)
class RoomAdmin(admin.ModelAdmin):
    list_display = ("room_id", "name")

@admin.register(Device)
class DeviceAdmin(admin.ModelAdmin):
    list_display = ("device_id", "device_type", "name", "room", "raw_eoj")
    list_filter = ("device_type", "room")

@admin.register(MetricEvent)
class MetricEventAdmin(admin.ModelAdmin):
    list_display = ("timestamp", "device", "metric_type", "value", "unit")
    list_filter = ("metric_type", "device")
    ordering = ("-timestamp",)