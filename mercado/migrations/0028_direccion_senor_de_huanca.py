from decimal import Decimal

from django.db import migrations

NOMBRE = 'Mercado Mayorista Señor de Huanca'


def corregir(apps, schema_editor):
    # Direccion y punto segun Google Maps
    apps.get_model('mercado', 'Mercado').objects.filter(nombre=NOMBRE).update(
        direccion='Vía de Evitamiento 04014',
        latitud=Decimal('-16.378632'), longitud=Decimal('-71.574717'),
    )


def volver(apps, schema_editor):
    apps.get_model('mercado', 'Mercado').objects.filter(nombre=NOMBRE).update(
        direccion='Vía de Evitamiento, Alto Libertad', latitud=None, longitud=None,
    )


class Migration(migrations.Migration):
    dependencies = [('mercado', '0027_mercados')]
    operations = [migrations.RunPython(corregir, volver)]
