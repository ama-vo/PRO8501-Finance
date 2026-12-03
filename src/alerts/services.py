import logging
import math
import re
from decimal import Decimal

import yfinance as yf
from asgiref.sync import async_to_sync
from channels.layers import get_channel_layer
from django.core.mail import send_mail
from django.db import close_old_connections
from django.db.models import Q
from django.utils import timezone

from .models import AlertTrigger, PriceAlert, format_price

logger = logging.getLogger(__name__)

SYMBOL_PATTERN = re.compile(r'[A-Z0-9.^=\-]{1,20}')
WORKER_CHANNEL = 'price-worker'


def tick_group(symbol):
    return 'ticks_' + symbol.replace('^', '_I_').replace('=', '_E_')


def active_symbols():
    close_old_connections()
    return set(
        PriceAlert.objects.filter(status=PriceAlert.Status.ACTIVE)
        .values_list('symbol', flat=True)
    )


def current_price(symbol):
    try:
        price = yf.Ticker(symbol).fast_info['last_price']
    except Exception:
        return None
    if price is None or not math.isfinite(price) or price <= 0:
        return None
    return Decimal(f'{price:.7g}')


def check_price(symbol, price):
    close_old_connections()
    price = Decimal(str(price))

    threshold_reached = (
        Q(direction=PriceAlert.Direction.ABOVE, target_price__lte=price)
        | Q(direction=PriceAlert.Direction.BELOW, target_price__gte=price)
    )
    alerts = (
        PriceAlert.objects
        .filter(symbol=symbol, status=PriceAlert.Status.ACTIVE)
        .filter(threshold_reached)
        .select_related('user')
    )

    triggers = []
    for alert in alerts:
        trigger = trigger_alert(alert, price)
        if trigger:
            triggers.append(trigger)
    return triggers


def trigger_alert(alert, price):
    updated = PriceAlert.objects.filter(
        pk=alert.pk, status=PriceAlert.Status.ACTIVE,
    ).update(status=PriceAlert.Status.PAUSED, last_triggered_at=timezone.now())
    if updated == 0:
        return None

    trigger = AlertTrigger.objects.create(alert=alert, price=price)
    logger.info('Alert triggered: %s (price received: %s)', alert, format_price(price))
    push_to_browser(trigger)
    send_trigger_email(trigger)
    return trigger


def trigger_message(trigger):
    alert = trigger.alert
    return {
        'type': 'alert.triggered',
        'trigger_id': trigger.pk,
        'symbol': alert.symbol,
        'direction': alert.direction,
        'target': format_price(alert.target_price),
        'price': format_price(trigger.price),
        'triggered_at': trigger.triggered_at.isoformat(),
    }


def push_to_browser(trigger):
    alert = trigger.alert
    try:
        async_to_sync(get_channel_layer().group_send)(
            f'user_{alert.user_id}',
            {'type': 'alert.triggered', 'payload': trigger_message(trigger)},
        )
    except Exception:
        logger.exception('Could not push the browser notification for alert %s', alert.pk)


def send_trigger_email(trigger):
    alert = trigger.alert
    if not alert.user.email:
        return

    if alert.direction == PriceAlert.Direction.ABOVE:
        verb = 'has risen above'
    else:
        verb = 'has dropped below'

    subject = f'Taurus Capital alert: {alert.symbol} at {format_price(trigger.price)}'
    body = (
        f'Hello {alert.user.username},\n\n'
        f'{alert.symbol} {verb} your target of {format_price(alert.target_price)} '
        f'(current price: {format_price(trigger.price)}).\n\n'
        'The alert is now paused. You can reactivate it from Taurus Capital.\n'
    )

    try:
        send_mail(subject, body, None, [alert.user.email])
    except Exception:
        logger.exception('Could not send the email for alert %s', alert.pk)
        return

    trigger.email_sent_at = timezone.now()
    trigger.save(update_fields=['email_sent_at'])
