import re
from decimal import Decimal

from django.db import migrations


ASSET_ID_PATTERN = re.compile(r"\(#(?P<asset_id>\d+)\)$")


def fix_asset_creation_history(apps, schema_editor):
    Asset = apps.get_model("Asset", "Asset")
    HistoryEvent = apps.get_model("transaction", "HistoryEvent")
    database = schema_editor.connection.alias

    events = HistoryEvent.objects.using(database).filter(
        event_type="asset_created"
    )
    asset_ids = set()
    for event in events.iterator():
        match = ASSET_ID_PATTERN.search(event.to_name)
        if match:
            asset_ids.add(int(match.group("asset_id")))

    assets = Asset.objects.using(database).filter(pk__in=asset_ids)
    assets_by_owner_and_id = {
        (asset.user_id, asset.pk): asset
        for asset in assets.iterator()
    }

    for event in events.iterator():
        match = ASSET_ID_PATTERN.search(event.to_name)
        if not match:
            continue

        asset_id = int(match.group("asset_id"))
        asset = assets_by_owner_and_id.get((event.user_id, asset_id))
        if asset is None:
            continue

        HistoryEvent.objects.using(database).filter(pk=event.pk).update(
            to_name=asset.name,
            amount=Decimal(str(asset.value)),
        )


class Migration(migrations.Migration):
    dependencies = [
        ("Asset", "0004_taxwrapper_tax_wrapper_type_alter_asset_type_and_more"),
        ("transaction", "0005_fix_debit_nullability"),
    ]

    operations = [
        migrations.RunPython(
            fix_asset_creation_history,
            migrations.RunPython.noop,
        ),
    ]
