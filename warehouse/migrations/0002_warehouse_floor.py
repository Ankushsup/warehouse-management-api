from django.db import migrations


def create_floor(apps, schema_editor):
    Location = apps.get_model("warehouse", "Location")
    Shuttle = apps.get_model("warehouse", "Shuttle")
    Location.objects.bulk_create([
        Location(code=f"{column}{row}")
        for row in range(1, 6)
        for column in "ABCDE"
        if (column, row) != ("A", 1)
    ])
    Shuttle.objects.create(identifier="SH-01", status="Idle", battery_percentage=86)


class Migration(migrations.Migration):
    dependencies = [("warehouse", "0001_initial")]
    operations = [migrations.RunPython(create_floor, migrations.RunPython.noop)]
