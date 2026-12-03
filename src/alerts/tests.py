import asyncio
import base64
import json
import time
from decimal import Decimal
from unittest.mock import patch

from asgiref.sync import sync_to_async
from channels.layers import get_channel_layer
from channels.testing import WebsocketCommunicator
from django.contrib.auth import get_user_model
from django.contrib.auth.models import AnonymousUser
from django.core import mail
from django.test import TestCase, override_settings
from django.urls import reverse
from redis.exceptions import TimeoutError as RedisTimeoutError
from websockets.asyncio.server import serve
from yfinance.pricing_pb2 import PricingData

from . import services, worker
from .consumers import AlertConsumer
from .models import AlertTrigger, PriceAlert

IN_MEMORY_LAYER = {'default': {'BACKEND': 'channels.layers.InMemoryChannelLayer'}}


@override_settings(CHANNEL_LAYERS=IN_MEMORY_LAYER)
class AlertTests(TestCase):
    def setUp(self):
        self.user = get_user_model().objects.create_user(
            username='oscar', email='oscar@example.com', password='x',
        )

    def make_alert(self, direction, target, symbol='BTC-USD', status=PriceAlert.Status.ACTIVE):
        return PriceAlert.objects.create(
            user=self.user, symbol=symbol, direction=direction,
            target_price=Decimal(target), status=status,
        )

    def test_above_alert_triggers(self):
        alert = self.make_alert('above', '100')

        triggers = services.check_price('BTC-USD', 100.5)

        self.assertEqual(len(triggers), 1)
        alert.refresh_from_db()
        self.assertEqual(alert.status, PriceAlert.Status.PAUSED)
        self.assertIsNotNone(alert.last_triggered_at)
        self.assertEqual(AlertTrigger.objects.get().price, Decimal('100.5'))

    def test_below_alert_triggers(self):
        self.make_alert('below', '100')
        self.assertEqual(len(services.check_price('BTC-USD', 99)), 1)

    def test_threshold_not_reached_does_nothing(self):
        self.make_alert('above', '100')
        self.make_alert('below', '50')

        self.assertEqual(services.check_price('BTC-USD', 75), [])
        self.assertEqual(PriceAlert.objects.filter(status=PriceAlert.Status.ACTIVE).count(), 2)
        self.assertEqual(len(mail.outbox), 0)

    def test_alert_triggers_only_once(self):
        self.make_alert('above', '100')

        services.check_price('BTC-USD', 101)
        services.check_price('BTC-USD', 102)

        self.assertEqual(AlertTrigger.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_paused_alert_or_other_symbol_is_ignored(self):
        self.make_alert('above', '100', status=PriceAlert.Status.PAUSED)
        self.make_alert('above', '100', symbol='AAPL')

        self.assertEqual(services.check_price('BTC-USD', 200), [])

    def test_email_is_sent_and_recorded(self):
        self.make_alert('above', '97000')

        services.check_price('BTC-USD', 97012.4)

        self.assertEqual(len(mail.outbox), 1)
        self.assertEqual(mail.outbox[0].to, ['oscar@example.com'])
        self.assertIn('97012.4', mail.outbox[0].subject)
        self.assertIsNotNone(AlertTrigger.objects.get().email_sent_at)

    def test_alert_is_recorded_even_without_email_address(self):
        self.user.email = ''
        self.user.save()
        self.make_alert('above', '100')

        services.check_price('BTC-USD', 101)

        self.assertEqual(AlertTrigger.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 0)
        self.assertIsNone(AlertTrigger.objects.get().email_sent_at)

    def test_symbol_is_uppercased(self):
        alert = self.make_alert('above', '100', symbol=' btc-usd ')
        self.assertEqual(alert.symbol, 'BTC-USD')

    def test_failed_browser_push_does_not_block_the_alert(self):
        self.make_alert('above', '100')

        with patch.object(services, 'get_channel_layer', side_effect=ConnectionError('Redis is down')):
            services.check_price('BTC-USD', 101)

        self.assertEqual(AlertTrigger.objects.count(), 1)
        self.assertEqual(len(mail.outbox), 1)

    def test_symbols_to_listen_to(self):
        self.make_alert('above', '100', symbol='BTC-USD')
        self.make_alert('below', '50', symbol='AAPL')
        self.make_alert('above', '10', symbol='MSFT', status=PriceAlert.Status.PAUSED)

        self.assertEqual(services.active_symbols(), {'BTC-USD', 'AAPL'})


@override_settings(CHANNEL_LAYERS=IN_MEMORY_LAYER)
class WatcherTests(TestCase):
    async def make_alert(self):
        user = await get_user_model().objects.acreate(username='oscar', email='o@example.com')
        await PriceAlert.objects.acreate(
            user=user, symbol='BTC-USD', direction='above', target_price=Decimal('100'),
        )

    async def test_received_price_triggers_alert(self):
        await self.make_alert()

        await worker.Watcher().on_price('BTC-USD', 150.0)

        self.assertEqual(await AlertTrigger.objects.acount(), 1)

    async def test_float32_price_is_rounded_cleanly(self):
        await self.make_alert()

        await worker.Watcher().on_price('BTC-USD', 189.32000732421875)

        self.assertEqual((await AlertTrigger.objects.aget()).price, Decimal('189.32'))

    async def test_worker_reconnects_after_a_clean_close(self):
        await self.make_alert()
        connections = []

        async def fake_yahoo(ws):
            connections.append(ws)
            async for _ in ws:
                if len(connections) == 1:
                    await ws.close(1000)
                else:
                    data = PricingData(id='BTC-USD', price=150.0).SerializeToString()
                    await ws.send(json.dumps({'message': base64.b64encode(data).decode()}))

        async with serve(fake_yahoo, '127.0.0.1', 0) as server:
            port = server.sockets[0].getsockname()[1]
            with patch.object(worker, 'REFRESH_SECONDS', 0.1), patch.object(worker, 'RETRY_SECONDS', 0.1):
                task = asyncio.create_task(worker.Watcher(f'ws://127.0.0.1:{port}').run())
                try:
                    async with asyncio.timeout(10):
                        while not await AlertTrigger.objects.aexists():
                            await asyncio.sleep(0.1)
                finally:
                    task.cancel()

        self.assertEqual(len(connections), 2)


@override_settings(CHANNEL_LAYERS=IN_MEMORY_LAYER)
class LivePriceTests(TestCase):
    async def connect(self):
        user = await get_user_model().objects.acreate(username='oscar')
        communicator = WebsocketCommunicator(AlertConsumer.as_asgi(), '/ws/alerts/')
        communicator.scope['user'] = user
        await communicator.connect()
        await communicator.receive_json_from()
        return communicator

    async def asked_symbols(self):
        message = await asyncio.wait_for(get_channel_layer().receive(services.WORKER_CHANNEL), 2)
        return message['symbols']

    def test_group_names_are_valid_for_every_kind_of_ticker(self):
        for symbol in ['AAPL', 'AIR.PA', 'BTC-USD', '^FCHI', 'EURUSD=X']:
            self.assertRegex(services.tick_group(symbol), r'^[a-zA-Z\d\-_.]+$')

    async def test_watching_a_symbol_asks_the_worker_and_receives_its_ticks(self):
        communicator = await self.connect()

        await communicator.send_json_to({'action': 'watch', 'symbols': ['aapl']})

        self.assertEqual(await self.asked_symbols(), ['AAPL'])
        watcher = worker.Watcher()
        watcher.watched['AAPL'] = time.monotonic()
        await watcher.on_price('AAPL', 189.32000732421875)
        tick = await communicator.receive_json_from()
        self.assertEqual((tick['type'], tick['symbol'], tick['price']), ('tick', 'AAPL', '189.32'))
        await communicator.disconnect()

    async def test_symbols_nobody_watches_are_not_published(self):
        communicator = await self.connect()
        await communicator.send_json_to({'action': 'watch', 'symbols': ['AAPL']})
        await self.asked_symbols()

        await worker.Watcher().on_price('AAPL', 150.0)

        self.assertTrue(await communicator.receive_nothing())
        await communicator.disconnect()

    async def test_invalid_symbols_are_ignored_and_the_list_is_capped(self):
        communicator = await self.connect()

        await communicator.send_json_to({
            'action': 'watch',
            'symbols': ['AAPL;DROP', 'x' * 30, 123, 'A', 'B', 'C', 'D', 'E', 'F'],
        })

        self.assertEqual(await self.asked_symbols(), ['A', 'B', 'C', 'D', 'E'])
        await communicator.disconnect()

    async def test_changing_symbol_stops_the_old_ticks(self):
        communicator = await self.connect()
        layer = get_channel_layer()
        await communicator.send_json_to({'action': 'watch', 'symbols': ['AAPL']})
        await self.asked_symbols()
        await communicator.send_json_to({'action': 'watch', 'symbols': ['MSFT']})
        await self.asked_symbols()

        payload = {'type': 'tick', 'symbol': 'AAPL', 'price': '1', 'ts': ''}
        await layer.group_send(services.tick_group('AAPL'), {'type': 'price.tick', 'payload': payload})

        self.assertTrue(await communicator.receive_nothing())
        await communicator.disconnect()

    async def test_watch_requests_keep_a_symbol_alive_then_it_expires(self):
        watcher = worker.Watcher()
        await get_channel_layer().send(services.WORKER_CHANNEL, {'type': 'watch', 'symbols': ['AAPL']})

        task = asyncio.create_task(watcher.read_watch_requests())
        await asyncio.sleep(0.2)
        task.cancel()

        self.assertEqual(watcher.watched_symbols(), {'AAPL'})
        watcher.watched['AAPL'] -= worker.WATCH_SECONDS + 1
        self.assertEqual(watcher.watched_symbols(), set())

    async def test_an_idle_redis_timeout_is_not_treated_as_an_error(self):
        class IdleThenMessage:
            calls = 0

            async def receive(self, channel):
                self.calls += 1
                if self.calls == 1:
                    raise RedisTimeoutError('network:TimeoutError')
                if self.calls == 2:
                    return {'type': 'watch', 'symbols': ['AAPL']}
                await asyncio.sleep(10)

        watcher = worker.Watcher()
        with patch.object(worker, 'get_channel_layer', return_value=IdleThenMessage()):
            task = asyncio.create_task(watcher.read_watch_requests())
            await asyncio.sleep(0.5)
            task.cancel()

        self.assertEqual(watcher.watched_symbols(), {'AAPL'})

    async def test_a_watched_symbol_is_subscribed_at_yahoo_without_any_alert(self):
        subscriptions = []

        async def fake_yahoo(ws):
            async for raw in ws:
                subscriptions.append(json.loads(raw))

        async with serve(fake_yahoo, '127.0.0.1', 0) as server:
            port = server.sockets[0].getsockname()[1]
            watcher = worker.Watcher(f'ws://127.0.0.1:{port}')
            watcher.watched['BTC-USD'] = time.monotonic()
            with patch.object(worker, 'REFRESH_SECONDS', 0.1):
                task = asyncio.create_task(watcher.run())
                try:
                    async with asyncio.timeout(10):
                        while not subscriptions:
                            await asyncio.sleep(0.1)
                finally:
                    task.cancel()

        self.assertEqual(subscriptions[0], {'subscribe': ['BTC-USD']})


@override_settings(CHANNEL_LAYERS=IN_MEMORY_LAYER)
class ConsumerTests(TestCase):
    async def setUp_user(self, username='oscar'):
        return await get_user_model().objects.acreate(username=username, email=f'{username}@example.com')

    async def connect(self, user):
        communicator = WebsocketCommunicator(AlertConsumer.as_asgi(), '/ws/alerts/')
        communicator.scope['user'] = user
        connected, _ = await communicator.connect()
        return communicator, connected

    async def make_trigger(self, user, price='150'):
        alert = await PriceAlert.objects.acreate(
            user=user, symbol='BTC-USD', direction='above', target_price=Decimal('100'),
        )
        return await AlertTrigger.objects.acreate(alert=alert, price=Decimal(price))

    async def test_anonymous_visitor_is_refused(self):
        communicator, connected = await self.connect(AnonymousUser())

        self.assertFalse(connected)

    async def test_triggered_alert_reaches_the_browser(self):
        user = await self.setUp_user()
        await PriceAlert.objects.acreate(
            user=user, symbol='BTC-USD', direction='above', target_price=Decimal('100'),
        )
        communicator, connected = await self.connect(user)
        self.assertTrue(connected)
        self.assertEqual(await communicator.receive_json_from(), {'type': 'alert.backlog', 'items': []})

        await sync_to_async(services.check_price)('BTC-USD', 150)

        message = await communicator.receive_json_from()
        self.assertEqual(message['type'], 'alert.triggered')
        self.assertEqual(message['symbol'], 'BTC-USD')
        self.assertEqual(message['direction'], 'above')
        self.assertEqual(message['target'], '100')
        self.assertEqual(message['price'], '150')
        await communicator.disconnect()

    async def test_other_users_alerts_are_not_received(self):
        oscar = await self.setUp_user('oscar')
        other = await self.setUp_user('autre')
        await PriceAlert.objects.acreate(
            user=other, symbol='BTC-USD', direction='above', target_price=Decimal('100'),
        )
        communicator, _ = await self.connect(oscar)
        await communicator.receive_json_from()

        await sync_to_async(services.check_price)('BTC-USD', 150)

        self.assertTrue(await communicator.receive_nothing())
        await communicator.disconnect()

    async def test_missed_alerts_are_replayed_on_connect(self):
        user = await self.setUp_user()
        trigger = await self.make_trigger(user)

        communicator, _ = await self.connect(user)
        backlog = await communicator.receive_json_from()

        self.assertEqual([item['trigger_id'] for item in backlog['items']], [trigger.pk])
        await communicator.disconnect()

    async def test_seen_alert_is_not_replayed(self):
        user = await self.setUp_user()
        trigger = await self.make_trigger(user)
        communicator, _ = await self.connect(user)
        await communicator.receive_json_from()

        await communicator.send_json_to({'action': 'ack', 'trigger_id': trigger.pk})
        await communicator.disconnect()

        communicator, _ = await self.connect(user)
        self.assertEqual((await communicator.receive_json_from())['items'], [])
        await communicator.disconnect()

    async def test_cannot_mark_another_users_alert_as_seen(self):
        oscar = await self.setUp_user('oscar')
        other = await self.setUp_user('autre')
        trigger = await self.make_trigger(other)
        communicator, _ = await self.connect(oscar)
        await communicator.receive_json_from()

        await communicator.send_json_to({'action': 'ack', 'trigger_id': trigger.pk})
        await communicator.disconnect()

        self.assertIsNone((await AlertTrigger.objects.aget(pk=trigger.pk)).seen_at)


class PageTests(TestCase):
    def setUp(self):
        User = get_user_model()
        self.user = User.objects.create_user(username='oscar', email='oscar@example.com', password='x')
        self.other = User.objects.create_user(username='autre', password='x')
        self.client.force_login(self.user)

    def make_alert(self, user=None, symbol='BTC-USD', direction='above', target='62000', status='active'):
        return PriceAlert.objects.create(
            user=user or self.user, symbol=symbol, direction=direction,
            target_price=Decimal(target), status=status,
        )

    def post_alert(self, symbol='BTC-USD', direction='above', price='62000', current='60000'):
        found = Decimal(current) if current else None
        with patch.object(services, 'current_price', return_value=found) as lookup:
            response = self.client.post(
                reverse('alerts'), {'symbol': symbol, 'direction': direction, 'target_price': price},
            )
        return response, lookup

    def test_page_requires_login(self):
        self.client.logout()

        response = self.client.get(reverse('alerts'))

        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response['Location'])

    def test_create_an_alert(self):
        response, _ = self.post_alert(symbol=' btc-usd ')

        self.assertRedirects(response, reverse('alerts'))
        alert = PriceAlert.objects.get()
        self.assertEqual((alert.user, alert.symbol, alert.direction), (self.user, 'BTC-USD', 'above'))
        self.assertEqual(alert.target_price, Decimal('62000'))
        self.assertEqual(alert.status, PriceAlert.Status.ACTIVE)

    def test_unknown_ticker_is_refused(self):
        response, _ = self.post_alert(symbol='ZZZZZ', current=None)

        self.assertContains(response, 'Ticker not found')
        self.assertEqual(PriceAlert.objects.count(), 0)

    def test_invalid_ticker_is_refused_without_calling_yahoo(self):
        response, lookup = self.post_alert(symbol='AAPL; DROP TABLE')

        self.assertContains(response, 'Invalid ticker')
        lookup.assert_not_called()
        self.assertEqual(PriceAlert.objects.count(), 0)

    def test_negative_target_price_is_refused(self):
        response, _ = self.post_alert(price='-5')

        self.assertContains(response, 'greater than 0')
        self.assertEqual(PriceAlert.objects.count(), 0)

    def test_limit_of_20_active_alerts(self):
        for _ in range(20):
            self.make_alert()

        response, _ = self.post_alert()

        self.assertContains(response, '20 active alerts')
        self.assertEqual(PriceAlert.objects.count(), 20)

    def test_warned_when_the_condition_is_already_met(self):
        response, _ = self.post_alert(price='62000', current='70000')

        page = self.client.get(response['Location'])
        self.assertContains(page, 'trigger right away')

    def test_pause_then_reactivate(self):
        alert = self.make_alert()

        self.client.post(reverse('alert_toggle', args=[alert.pk]))
        alert.refresh_from_db()
        self.assertEqual(alert.status, PriceAlert.Status.PAUSED)

        self.client.post(reverse('alert_toggle', args=[alert.pk]))
        alert.refresh_from_db()
        self.assertEqual(alert.status, PriceAlert.Status.ACTIVE)

    def test_reactivation_is_blocked_at_the_limit(self):
        for _ in range(20):
            self.make_alert()
        paused = self.make_alert(status='paused')

        self.client.post(reverse('alert_toggle', args=[paused.pk]))

        paused.refresh_from_db()
        self.assertEqual(paused.status, PriceAlert.Status.PAUSED)

    def test_delete(self):
        alert = self.make_alert()

        self.client.post(reverse('alert_delete', args=[alert.pk]))

        self.assertEqual(PriceAlert.objects.count(), 0)

    def test_other_users_alerts_cannot_be_touched(self):
        alert = self.make_alert(user=self.other)

        toggle = self.client.post(reverse('alert_toggle', args=[alert.pk]))
        delete = self.client.post(reverse('alert_delete', args=[alert.pk]))

        self.assertEqual((toggle.status_code, delete.status_code), (404, 404))
        alert.refresh_from_db()
        self.assertEqual(alert.status, PriceAlert.Status.ACTIVE)

    def test_pause_and_delete_reject_get(self):
        alert = self.make_alert()

        self.assertEqual(self.client.get(reverse('alert_toggle', args=[alert.pk])).status_code, 405)
        self.assertEqual(self.client.get(reverse('alert_delete', args=[alert.pk])).status_code, 405)

    def test_list_only_shows_my_alerts(self):
        self.make_alert(symbol='AAPL')
        self.make_alert(user=self.other, symbol='MSFT')

        response = self.client.get(reverse('alerts'))

        self.assertContains(response, 'AAPL')
        self.assertNotContains(response, 'MSFT')

    def test_history_is_shown(self):
        alert = self.make_alert(symbol='AAPL', status='paused')
        AlertTrigger.objects.create(alert=alert, price=Decimal('63000.5'))

        response = self.client.get(reverse('alerts'))

        self.assertContains(response, 'History')
        self.assertContains(response, '63000.5')

    def test_ticker_is_prefilled_from_the_research_page(self):
        response = self.client.get(reverse('alerts'), {'symbol': 'air.pa'})

        self.assertContains(response, 'value="AIR.PA"')

    def test_current_price(self):
        with patch.object(services, 'current_price', return_value=Decimal('60279.18')):
            ok = self.client.get(reverse('alert_price', args=['btc-usd']))
        with patch.object(services, 'current_price', return_value=None):
            inconnu = self.client.get(reverse('alert_price', args=['ZZZZZ']))
        invalide = self.client.get(reverse('alert_price', args=['AAPL;DROP']))

        self.assertEqual(ok.json(), {'symbol': 'BTC-USD', 'price': '60279.18'})
        self.assertEqual((inconnu.status_code, invalide.status_code), (404, 400))

    def test_already_met_condition_is_detected(self):
        above = self.make_alert(direction='above', target='100')
        below = self.make_alert(direction='below', target='100')

        self.assertTrue(above.is_reached_by(Decimal('100')))
        self.assertFalse(above.is_reached_by(Decimal('99')))
        self.assertTrue(below.is_reached_by(Decimal('100')))
        self.assertFalse(below.is_reached_by(Decimal('101')))
