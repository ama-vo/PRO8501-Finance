import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


def copy_existing_transactions(apps, schema_editor):
    Transaction = apps.get_model("transaction", "Transaction")
    HistoryEvent = apps.get_model("transaction", "HistoryEvent")
    events = []
    for transaction in Transaction.objects.select_related(
        "idDebit", "idCredit", "idCategories"
    ).iterator():
        debit = transaction.idDebit
        credit = transaction.idCredit
        category = transaction.idCategories
        user_id = (
            debit.user_id if debit else None
        ) or (credit.user_id if credit else None) or (
            category.idutilisateur_id if category else None
        )
        if user_id is None:
            raise RuntimeError(
                f"Transaction {transaction.pk} has no user and cannot be added to history."
            )

        events.append(
            HistoryEvent(
                user_id=user_id,
                date=transaction.date,
                from_name=(
                    f"{debit.get_type_display()} (#{debit.pk})" if debit else ""
                ),
                to_name=(
                    f"{credit.get_type_display()} (#{credit.pk})" if credit else ""
                ),
                name=transaction.name,
                category=category.type if category else "",
                sub_category=(
                    (category.typePrecision or "") if category else ""
                ),
                amount=-transaction.amount if debit else transaction.amount,
                event_type="transaction",
            )
        )
    HistoryEvent.objects.bulk_create(events, batch_size=500)


class Migration(migrations.Migration):
    dependencies = [
        ("transaction", "0002_allow_missing_credit_asset"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="HistoryEvent",
            fields=[
                (
                    "id",
                    models.BigAutoField(
                        auto_created=True,
                        primary_key=True,
                        serialize=False,
                        verbose_name="ID",
                    ),
                ),
                ("date", models.DateField()),
                ("from_name", models.CharField(blank=True, max_length=150)),
                ("to_name", models.CharField(blank=True, max_length=150)),
                ("name", models.CharField(max_length=100)),
                ("category", models.CharField(blank=True, max_length=100)),
                ("sub_category", models.CharField(blank=True, max_length=100)),
                (
                    "amount",
                    models.DecimalField(
                        blank=True, decimal_places=2, max_digits=10, null=True
                    ),
                ),
                (
                    "event_type",
                    models.CharField(
                        choices=[
                            ("transaction", "Transaction"),
                            ("asset_created", "Asset created"),
                            ("asset_deleted", "Asset deleted"),
                        ],
                        default="transaction",
                        max_length=20,
                    ),
                ),
                (
                    "user",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="history_events",
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
            options={"ordering": ("-date", "-pk")},
        ),
        migrations.RunPython(
            copy_existing_transactions,
            migrations.RunPython.noop,
        ),
    ]
