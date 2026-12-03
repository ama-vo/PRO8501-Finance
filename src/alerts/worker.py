import asyncio
import base64
import json
import logging
import time
from decimal import Decimal

from asgiref.sync import sync_to_async
from channels.layers import get_channel_layer
from django.utils import timezone
from redis.exceptions import TimeoutError as RedisTimeoutError
from websockets.asyncio.client import connect
from websockets.exceptions import WebSocketException
from yfinance.pricing_pb2 import PricingData

from . import services
from .models import format_price

logger = logging.getLogger(__name__)

YAHOO_URL = 'wss://streamer.finance.yahoo.com/?version=2'
REFRESH_SECONDS = 5
RETRY_SECONDS = 5
WATCH_SECONDS = 90


class Watcher:
    def __init__(self, url=YAHOO_URL):
        self.url = url
        self.symbols = set()
        self.watched = {}

    async def run(self):
        while True:
            try:
                await self.listen()
            except* (OSError, WebSocketException) as errors:
                logger.warning('Lost connection to Yahoo (%s), retrying in %s s',
                               errors.exceptions[0], RETRY_SECONDS)
            except* Exception:
                logger.exception('Unexpected error, retrying in %s s', RETRY_SECONDS)
            await asyncio.sleep(RETRY_SECONDS)

    async def listen(self):
        self.symbols = set()
        async with connect(self.url) as ws, asyncio.TaskGroup() as group:
            group.create_task(self.keep_subscriptions_up_to_date(ws))
            group.create_task(self.read_prices(ws))
            group.create_task(self.read_watch_requests())

    def watched_symbols(self):
        limit = time.monotonic() - WATCH_SECONDS
        self.watched = {symbol: seen for symbol, seen in self.watched.items() if seen > limit}
        return set(self.watched)

    async def keep_subscriptions_up_to_date(self, ws):
        while True:
            alert_symbols = await sync_to_async(services.active_symbols)()
            wanted = alert_symbols | self.watched_symbols()

            removed = self.symbols - wanted
            if removed:
                await ws.send(json.dumps({'unsubscribe': sorted(removed)}))
                logger.info('Stopped listening to %s', ', '.join(sorted(removed)))

            added = wanted - self.symbols
            if added:
                logger.info('Listening to %s', ', '.join(sorted(added)))
            if wanted:
                await ws.send(json.dumps({'subscribe': sorted(wanted)}))

            self.symbols = wanted
            await asyncio.sleep(REFRESH_SECONDS)

    async def read_prices(self, ws):
        async for message in ws:
            encoded = json.loads(message).get('message', '')
            data = PricingData()
            data.ParseFromString(base64.b64decode(encoded))
            await self.on_price(data.id, data.price)
        raise ConnectionError('Yahoo closed the connection')

    async def read_watch_requests(self):
        while True:
            try:
                message = await get_channel_layer().receive(services.WORKER_CHANNEL)
            except RedisTimeoutError:
                continue
            except Exception as error:
                logger.warning('Cannot reach Redis (%r), live prices on the Research page are paused', error)
                await asyncio.sleep(RETRY_SECONDS)
                continue
            now = time.monotonic()
            for symbol in message['symbols']:
                self.watched[symbol] = now

    async def on_price(self, symbol, price):
        if symbol and price:
            price = Decimal(f'{price:.7g}')
            if symbol in self.watched:
                await self.publish_tick(symbol, price)
            await sync_to_async(services.check_price)(symbol, price)

    async def publish_tick(self, symbol, price):
        payload = {
            'type': 'tick',
            'symbol': symbol,
            'price': format_price(price),
            'ts': timezone.now().isoformat(),
        }
        try:
            await get_channel_layer().group_send(
                services.tick_group(symbol), {'type': 'price.tick', 'payload': payload},
            )
        except Exception:
            logger.debug('Could not publish the tick for %s', symbol, exc_info=True)
