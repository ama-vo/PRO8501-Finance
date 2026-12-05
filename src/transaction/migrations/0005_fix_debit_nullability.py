from django.db import migrations


def make_id_debit_nullable(apps, schema_editor):
    if schema_editor.connection.vendor != "postgresql":
        return

    quote = schema_editor.quote_name
    schema_editor.execute(
        f"ALTER TABLE {quote('transaction_transaction')} "
        f"ALTER COLUMN {quote('idDebit_id')} DROP NOT NULL"
    )


class Migration(migrations.Migration):
    dependencies = [
        ("transaction", "0004_link_and_backfill_transaction_history"),
    ]

    operations = [
        migrations.RunPython(
            make_id_debit_nullable,
            migrations.RunPython.noop,
        ),
    ]
