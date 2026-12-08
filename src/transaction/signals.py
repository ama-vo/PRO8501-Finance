from decimal import Decimal

from django.db.models.signals import post_delete, post_save
from django.dispatch import receiver
from django.utils import timezone

from Asset.models import Asset

from .models import HistoryEvent, Transaction


def _asset_label(asset):
    return asset.name


@receiver(post_save, sender=Transaction)
def record_transaction_history(sender, instance, created, **kwargs):
    if not created:
        return

    debit = instance.idDebit
    credit = instance.idCredit
    category = instance.idCategories
    if debit:
        user = debit.user
    elif credit:
        user = credit.user
    elif category:
        user = category.idutilisateur
    else:
        raise ValueError(
            "A transaction needs an asset or category to identify its user."
        )

    amount = Decimal(str(instance.amount))
    if debit and not credit:
        amount = -amount

    HistoryEvent.objects.create(
        user=user,
        date=instance.date,
        from_name=_asset_label(debit) if debit else "",
        to_name=_asset_label(credit) if credit else "",
        name=instance.name,
        category=category.type if category else "",
        sub_category=(category.typePrecision or "") if category else "",
        amount=amount,
        source_transaction=instance,
        event_type=HistoryEvent.EventType.TRANSACTION,
    )


@receiver(post_save)
def record_asset_creation(sender, instance, created, **kwargs):
    if not created or not isinstance(instance, Asset):
        return
    if sender is Asset and instance.__class__ is not Asset:
        return

    HistoryEvent.objects.create(
        user=instance.user,
        date=instance.Opendate,
        to_name=_asset_label(instance),
        name="Account creation",
        amount=Decimal(str(instance.value)),
        event_type=HistoryEvent.EventType.ASSET_CREATED,
    )



def record_asset_closed(asset, previous_value, closed_date):
    HistoryEvent.objects.create(
        user=asset.user,
        date=closed_date,
        from_name=_asset_label(asset),
        name="Account closure",
        amount=-Decimal(str(previous_value)),
        event_type=HistoryEvent.EventType.ASSET_CLOSED,
    )
