from django.db import models


class Transaction(models.Model):
    id = models.AutoField(primary_key=True)
    idCredit = models.ForeignKey(
        "Asset.Asset",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="credited_transactions",
    )
    idDebit = models.ForeignKey(
        "Asset.Asset",
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="debited_transactions",
    )
    idPeriodicTransaction = models.ForeignKey(
        "PeriodicTransaction", on_delete=models.CASCADE, null=True, blank=True
    )
    idCategories = models.ForeignKey(
        "TransactionCategories", on_delete=models.CASCADE, null=True, blank=True
    )
    name = models.CharField(max_length=100)
    date = models.DateField()
    amount = models.DecimalField(max_digits=10, decimal_places=2)


class PeriodicTransaction(models.Model):
    id = models.AutoField(primary_key=True)
    idCredit = models.ForeignKey(
        "Asset.Asset",
        on_delete=models.CASCADE,
        related_name="credited_periodic_transactions",
    )
    idDebit = models.ForeignKey(
        "Asset.Asset",
        on_delete=models.CASCADE,
        related_name="debited_periodic_transactions",
    )
    idCategories = models.ForeignKey(
        "TransactionCategories", on_delete=models.CASCADE, null=True, blank=True
    )
    name = models.CharField(max_length=100)
    frequency = models.IntegerField(help_text="Frequency in days")
    startingDate = models.DateField()
    endingDate = models.DateField(null=True, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2)


class TransactionCategories(models.Model):
    id = models.AutoField(primary_key=True)
    idutilisateur = models.ForeignKey(
        "authentification.FinanceUser", on_delete=models.CASCADE
    )
    type = models.CharField(
        max_length=100,
        help_text="Type of transaction category e.g.,"
        " 'sport', 'travel', 'interest', 'salary', etc.",
    )
    typePrecision = models.CharField(
        max_length=100,
        null=True,
        blank=True,
        help_text=""
        "Name of the transaction category e.g. : 'dance', 'La Plagne trip 27', 'dividends "
        "of GE', 'salary from Thales', etc.",
    )


class HistoryEvent(models.Model):
    class EventType(models.TextChoices):
        TRANSACTION = "transaction", "Transaction"
        ASSET_CREATED = "asset_created", "Asset created"
        ASSET_CLOSED = "asset_closed", "Asset closed"

    user = models.ForeignKey(
        "authentification.FinanceUser",
        on_delete=models.CASCADE,
        related_name="history_events",
    )
    date = models.DateField()
    from_name = models.CharField(max_length=150, blank=True)
    to_name = models.CharField(max_length=150, blank=True)
    name = models.CharField(max_length=100)
    category = models.CharField(max_length=100, blank=True)
    sub_category = models.CharField(max_length=100, blank=True)
    amount = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    source_transaction = models.OneToOneField(
        "Transaction",
        on_delete=models.SET_NULL,
        null=True,
        blank=True,
        related_name="history_event",
    )
    event_type = models.CharField(
        max_length=20,
        choices=EventType.choices,
        default=EventType.TRANSACTION,
    )

    class Meta:
        ordering = ("-date", "-pk")
