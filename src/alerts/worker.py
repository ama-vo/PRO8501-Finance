import asyncio
import logging

import yfinance as yf
from asgiref.sync import sync_to_async
from channels.layers import get_channel_layer

from . import services
from .models import format_price

yf.config.debug.hide_exceptions = False

logger = logging.getLogger(__name__)

REFRESH_SECONDS = 5

class Watcher:
    def __init__(self):
        self.channel_layer = get_channel_layer()
        self.websocket = None
        self.symbols = set()
        self.watches = {}

    async def run(self):
        async with yf.AsyncWebSocket(verbose=False) as websocket:
            self.websocket = websocket

            async with asyncio.TaskGroup() as tasks:
                tasks.create_task(websocket.listen(self.on_price))
                tasks.create_task(self.keep_subscriptions_up_to_date())
                tasks.create_task(self.read_watch_requests())

    def watched_symbols(self):
        symbols = set()

        for watched in self.watches.values():
            symbols.update(watched)

        return symbols

    async def refresh_subscriptions(self):
        alert_symbols = await sync_to_async(services.active_symbols)()
        wanted = alert_symbols | self.watched_symbols()

        removed = self.symbols - wanted

        if removed:
            await self.websocket.unsubscribe(sorted(removed))
            self.symbols -= removed

        added = wanted - self.symbols

        if added:
            await self.websocket.subscribe(sorted(added))
            self.symbols.update(added)

    async def keep_subscriptions_up_to_date(self):
        while True:
            await self.refresh_subscriptions()
            await asyncio.sleep(REFRESH_SECONDS)

    async def read_watch_requests(self):
        while True:
            message = await self.channel_layer.receive(
                services.WORKER_CHANNEL
            )

            watch_id = message["watch_id"]
            symbols = set(message["symbols"])

            if symbols:
                self.watches[watch_id] = symbols
            else:
                self.watches.pop(watch_id, None)

    async def on_price(self, data):
        symbol = data.get("id")
        price = services.to_price(data.get("price"))

        if symbol not in self.symbols or price is None:
            return

        if symbol in self.watched_symbols() :
            await self.publish_tick(symbol, price)

        await sync_to_async(services.check_price)(symbol, price)

    async def publish_tick(self, symbol, price):
        await self.channel_layer.group_send(
            services.tick_group(symbol),
            {
                "type": "price.tick",
                "payload": {
                    "type": "tick",
                    "symbol": symbol,
                    "price": format_price(price),
                },
            },
        )
