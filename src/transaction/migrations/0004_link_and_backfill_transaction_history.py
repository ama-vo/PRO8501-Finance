from collections import defaultdict

import django.db.models.deletion
from django.db import migrations, models


def _transaction_values(transaction):
    debit = transaction.idDebit
    credit = transaction.idCredit
    category = transaction.idCategories
    user_id = (
        (debit.user_id if debit else None)
        or (credit.user_id if credit else None)
        or (category.idutilisateur_id if category else None)
    )
    if user_id is None:
        raise RuntimeError(
            f"Transaction {transaction.pk} has no user and cannot be added to history."
        )

    return {
        "user_id": user_id,
        "date": transaction.date,
        "from_name": (f"{debit.get_type_display()} (#{debit.pk})" if debit else ""),
        "to_name": (f"{credit.get_type_display()} (#{credit.pk})" if credit else ""),
        "name": transaction.name,
        "category": category.type if category else "",
        "sub_category": ((category.typePrecision or "") if category else ""),
        "amount": -transaction.amount if debit else transaction.amount,
        "event_type": "transaction",
    }


def _event_key(values):
    return tuple(
        values[field]
        for field in (
            "user_id",
            "date",
            "from_name",
            "to_name",
            "name",
            "category",
            "sub_category",
            "amount",
            "event_type",
        )
    )


def link_and_backfill_transactions(apps, schema_editor):
    Transaction = apps.get_model("transaction", "Transaction")
    HistoryEvent = apps.get_model("transaction", "HistoryEvent")
    unlinked_events = defaultdict(list)

    for event in (
        HistoryEvent.objects.filter(
            event_type="transaction",
            source_transaction__isnull=True,
        )
        .order_by("pk")
        .iterator()
    ):
        unlinked_events[
            _event_key(
                {
                    "user_id": event.user_id,
                    "date": event.date,
                    "from_name": event.from_name,
                    "to_name": event.to_name,
                    "name": event.name,
                    "category": event.category,
                    "sub_category": event.sub_category,
                    "amount": event.amount,
                    "event_type": event.event_type,
                }
            )
        ].append(event.pk)

    for transaction in (
        Transaction.objects.select_related("idDebit", "idCredit", "idCategories")
        .order_by("pk")
        .iterator()
    ):
        values = _transaction_values(transaction)
        matching_events = unlinked_events[_event_key(values)]
        if matching_events:
            HistoryEvent.objects.filter(pk=matching_events.pop()).update(
                source_transaction_id=transaction.pk
            )
        else:
            HistoryEvent.objects.create(
                **values,
                source_transaction_id=transaction.pk,
            )


class Migration(migrations.Migration):
    dependencies = [
        ("transaction", "0003_historyevent"),
    ]

    operations = [
        migrations.AddField(
            model_name="historyevent",
            name="source_transaction",
            field=models.OneToOneField(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.SET_NULL,
                related_name="history_event",
                to="transaction.transaction",
            ),
        ),
        migrations.RunPython(
            link_and_backfill_transactions,
            migrations.RunPython.noop,
        ),
    ]
