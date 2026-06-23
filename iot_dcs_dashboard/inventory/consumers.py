import json
from channels.generic.websocket import AsyncWebsocketConsumer


class IoTConsumer(AsyncWebsocketConsumer):
    async def connect(self):
        """
        ブラウザ（フロントエンド）から WebSocket 接続が要求されたときに呼ばれる関数
        """
        # 全てのデバイス・センサーの更新情報を共有する共通のグループ名
        self.group_name = "status_updates"

        # 1. この接続を「status_updates」グループに参加させる
        await self.channel_layer.group_add(
            self.group_name,
            self.channel_name
        )

        # 2. WebSocket 接続を受け入れる
        await self.accept()
        print(f"[WebSocket] Connected: {self.channel_name} joined to {self.group_name}")

    async def disconnect(self, close_code):
        """
        ブラウザが閉じられたり、通信が切断されたときに呼ばれる関数
        """
        # 接続が切れたら、グループから離脱させる（メモリリーク防止）
        await self.channel_layer.group_discard(
            self.group_name,
            self.channel_name
        )
        print(f"[WebSocket] Disconnected: {self.channel_name} left {self.group_name}")

    async def receive(self, text_data):
        """
        ブラウザ側から WebSocket を通じてメッセージが送られてきた場合に呼ばれる関数
        （今回は双方向通信ではなく、サーバーからのプッシュ(一斉配信)がメインなので、
         デバッグ用として中身をオウム返し、またはログ出力する形にしています）
        """
        try:
            text_data_json = json.loads(text_data)
            message = text_data_json.get("message", "")

            print(f"[WebSocket] Received from client: {message}")

            # 必要であればクライアントへの応答をここに書くことも可能
            # await self.send(text_data=json.dumps({"message": f"Echo: {message}"}))
        except Exception as e:
            print(f"[WebSocket] Error receiving data: {str(e)}")

    async def status_message(self, event):
        """
        views.py 側の `group_send("status_updates", {"type": "status_message", "data": ...})`
        によって呼び出されるカスタムイベント。

        サーバー内部（views.py）から届いた最新データを、
        接続している全てのブラウザ（クライアント）へ一斉にプッシュ送信します。
        """
        # 1. views.py の ws_payload に相当するデータを取り出す
        payload_data = event["data"]

        # 2. JSON 文字列に変換して、接続中のブラウザへ送信！
        await self.send(text_data=json.dumps(payload_data))