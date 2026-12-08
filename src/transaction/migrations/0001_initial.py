import django.db.models.deletion
from django.conf import settings
from django.db import migrations, models


class Migration(migrations.Migration):

    initial = True

    dependencies = [
        ("Asset", "0001_initial"),
        migrations.swappable_dependency(settings.AUTH_USER_MODEL),
    ]

    operations = [
        migrations.CreateModel(
            name="PeriodicTransaction",
            fields=[
                ("id", models.AutoField(primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=100)),
                ("frequency", models.IntegerField(help_text="Frequency in days")),
                ("startingDate", models.DateField()),
                ("endingDate", models.DateField(blank=True, null=True)),
                ("amount", models.DecimalField(decimal_places=2, max_digits=10)),
                (
                    "idCredit",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="credited_periodic_transactions",
                        to="Asset.asset",
                    ),
                ),
                (
                    "idDebit",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="debited_periodic_transactions",
                        to="Asset.asset",
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="TransactionCategories",
            fields=[
                ("id", models.AutoField(primary_key=True, serialize=False)),
                (
                    "type",
                    models.CharField(
                        help_text="Type of transaction category e.g. : 'life expenses', 'investment', 'interest', 'salary', etc.",
                        max_length=100,
                    ),
                ),
                (
                    "typePrecision",
                    models.CharField(
                        blank=True,
                        help_text="Name of the transaction category e.g. : 'dance', 'bricks.co', 'dividends of GE', 'salary from Thales', etc.",
                        max_length=100,
                        null=True,
                    ),
                ),
                (
                    "idutilisateur",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        to=settings.AUTH_USER_MODEL,
                    ),
                ),
            ],
        ),
        migrations.CreateModel(
            name="Transaction",
            fields=[
                ("id", models.AutoField(primary_key=True, serialize=False)),
                ("name", models.CharField(max_length=100)),
                ("date", models.DateField()),
                ("amount", models.DecimalField(decimal_places=2, max_digits=10)),
                (
                    "idCredit",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="credited_transactions",
                        to="Asset.asset",
                    ),
                ),
                (
                    "idDebit",
                    models.ForeignKey(
                        on_delete=django.db.models.deletion.CASCADE,
                        related_name="debited_transactions",
                        to="Asset.asset",
                    ),
                ),
                (
                    "idPeriodicTransaction",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        to="transaction.periodictransaction",
                    ),
                ),
                (
                    "idCategories",
                    models.ForeignKey(
                        blank=True,
                        null=True,
                        on_delete=django.db.models.deletion.CASCADE,
                        to="transaction.transactioncategories",
                    ),
                ),
            ],
        ),
        migrations.AddField(
            model_name="periodictransaction",
            name="idCategories",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                to="transaction.transactioncategories",
            ),
        ),
    ]
