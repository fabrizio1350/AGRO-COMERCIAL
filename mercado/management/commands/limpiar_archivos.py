"""Busca fotos y documentos que quedaron en el disco sin pertenecer a nadie (de cuentas ya borradas).
python manage.py limpiar_archivos          -> solo cuenta
python manage.py limpiar_archivos --borrar -> los borra"""
from pathlib import Path

from django.conf import settings
from django.core.management.base import BaseCommand

from mercado.limpieza import CAMPOS


class Command(BaseCommand):
    help = 'Borra del disco las fotos y documentos que ya no pertenecen a ningun registro'

    def add_arguments(self, parser):
        parser.add_argument('--borrar', action='store_true')

    def handle(self, *args, **opciones):
        usados = set()
        for modelo, campos in CAMPOS.items():
            for fila in modelo.objects.all():
                for campo in campos:
                    archivo = getattr(fila, campo)
                    if archivo and archivo.name:
                        usados.add(Path(archivo.storage.path(archivo.name)).resolve())
        carpetas = [Path(settings.MEDIA_ROOT) / 'productos', Path(settings.MEDIA_ROOT) / 'puestos',
                    Path(settings.BASE_DIR) / 'privado' / 'verificaciones']
        huerfanos = [a for c in carpetas if c.exists() for a in c.rglob('*')
                     if a.is_file() and a.resolve() not in usados]
        self.stdout.write(f'Archivos en uso: {len(usados)} | sin dueño: {len(huerfanos)}')
        if opciones['borrar']:
            for archivo in huerfanos:
                archivo.unlink()
            self.stdout.write(f'Borrados: {len(huerfanos)}')
