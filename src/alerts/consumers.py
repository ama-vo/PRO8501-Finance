from uuid import uuid4

from channels.generic.websocket import AsyncJsonWebsocketConsumer

from .services import SYMBOL_PATTERN, WORKER_CHANNEL, tick_group

MAX_WATCHED_SYMBOLS = 5


class AlertConsumer(AsyncJsonWebsocketConsumer):

    async def connect(self):
        user = self.scope["user"]

        if not user.is_authenticated:
            await self.close()
            return

        self.group = f"user_{user.pk}"
        self.watch_id = str(uuid4())
        self.symbol_groups = set()

        await self.channel_layer.group_add(
            self.group, self.channel_name
        )

        await self.accept()

    async def disconnect(self, code):
        if not hasattr(self, "group"):
            return

        await self.send_watch_request([])

        groups = self.symbol_groups | {self.group}

        for group in groups:
            await self.channel_layer.group_discard(
                group, self.channel_name
            )

    async def receive_json(self, content):
        if content.get("action") == "watch":
            await self.watch(content.get("symbols", []))

    async def watch(self, symbols):
        symbols = {
            symbol.strip().upper()
            for symbol in symbols
        }

        symbols = [
            symbol for symbol in sorted(symbols)
            if SYMBOL_PATTERN.fullmatch(symbol)
        ][:MAX_WATCHED_SYMBOLS]

        wanted_groups = {
            tick_group(symbol) for symbol in symbols
        }

        for group in self.symbol_groups - wanted_groups:
            await self.channel_layer.group_discard(
                group, self.channel_name
            )

        for group in wanted_groups - self.symbol_groups:
            await self.channel_layer.group_add(
                group, self.channel_name
            )

        self.symbol_groups = wanted_groups

        await self.send_watch_request(symbols)

    async def send_watch_request(self, symbols):
        await self.channel_layer.send(
            WORKER_CHANNEL,
            {
                "type": "watch",
                "watch_id": self.watch_id,
                "symbols": symbols,
            },
        )

    async def alert_triggered(self, event):
        await self.send_json(event["payload"])

    async def price_tick(self, event):
        await self.send_json(event["payload"])
