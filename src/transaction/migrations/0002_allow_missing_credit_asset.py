import django.db.models.deletion
from django.db import migrations, models


class Migration(migrations.Migration):

    dependencies = [
        ("Asset", "0001_initial"),
        ("transaction", "0001_initial"),
    ]

    operations = [
        migrations.AlterField(
            model_name="transaction",
            name="idCredit",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="credited_transactions",
                to="Asset.asset",
            ),
        ),
        migrations.AlterField(
            model_name="transaction",
            name="idDebit",
            field=models.ForeignKey(
                blank=True,
                null=True,
                on_delete=django.db.models.deletion.CASCADE,
                related_name="debited_transactions",
                to="Asset.asset",
            ),
        ),
        migrations.AlterField(
            model_name="transactioncategories",
            name="type",
            field=models.CharField(
                help_text="Type of transaction category e.g., 'sport', 'travel', 'interest', 'salary', etc.",
                max_length=100,
            ),
        ),
        migrations.AlterField(
            model_name="transactioncategories",
            name="typePrecision",
            field=models.CharField(
                blank=True,
                help_text="Name of the transaction category e.g. : 'dance', 'La Plagne trip 27', 'dividends of GE', 'salary from Thales', etc.",
                max_length=100,
                null=True,
            ),
        ),
    ]
