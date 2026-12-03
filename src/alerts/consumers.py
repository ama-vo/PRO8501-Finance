from channels.db import database_sync_to_async
from channels.exceptions import ChannelFull
from channels.generic.websocket import AsyncJsonWebsocketConsumer
from django.utils import timezone

from .models import AlertTrigger
from .services import SYMBOL_PATTERN, WORKER_CHANNEL, tick_group, trigger_message

MAX_WATCHED_SYMBOLS = 5


class AlertConsumer(AsyncJsonWebsocketConsumer):
    async def connect(self):
        user = self.scope['user']
        if not user.is_authenticated:
            await self.close()
            return

        self.group = f'user_{user.pk}'
        self.symbol_groups = set()
        await self.channel_layer.group_add(self.group, self.channel_name)
        await self.accept()
        await self.send_json({'type': 'alert.backlog', 'items': await self.unseen_triggers()})

    async def disconnect(self, code):
        if hasattr(self, 'group'):
            for group in {self.group} | self.symbol_groups:
                await self.channel_layer.group_discard(group, self.channel_name)

    async def receive_json(self, content):
        if not isinstance(content, dict):
            return
        action = content.get('action')
        if action == 'ack':
            await self.mark_seen(content.get('trigger_id'))
        elif action == 'watch':
            await self.watch(content.get('symbols'))

    async def watch(self, symbols):
        if not isinstance(symbols, list):
            return
        symbols = [symbol.upper() for symbol in symbols if isinstance(symbol, str)]
        symbols = [symbol for symbol in symbols if SYMBOL_PATTERN.fullmatch(symbol)][:MAX_WATCHED_SYMBOLS]

        wanted = {tick_group(symbol) for symbol in symbols}
        for group in self.symbol_groups - wanted:
            await self.channel_layer.group_discard(group, self.channel_name)
        for group in wanted - self.symbol_groups:
            await self.channel_layer.group_add(group, self.channel_name)
        self.symbol_groups = wanted

        if symbols:
            try:
                await self.channel_layer.send(WORKER_CHANNEL, {'type': 'watch', 'symbols': symbols})
            except ChannelFull:
                pass

    async def alert_triggered(self, event):
        await self.send_json(event['payload'])

    async def price_tick(self, event):
        await self.send_json(event['payload'])

    @database_sync_to_async
    def unseen_triggers(self):
        triggers = (
            AlertTrigger.objects
            .filter(alert__user=self.scope['user'], seen_at__isnull=True)
            .select_related('alert')[:20]
        )
        return [trigger_message(trigger) for trigger in triggers]

    @database_sync_to_async
    def mark_seen(self, trigger_id):
        AlertTrigger.objects.filter(
            pk=trigger_id, alert__user=self.scope['user'], seen_at__isnull=True,
        ).update(seen_at=timezone.now())
