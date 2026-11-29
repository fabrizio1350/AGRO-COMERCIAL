"""Borra del disco las fotos y documentos que ya no se usan.
Asi, si una cuenta se elimina o alguien cambia su foto, no quedan copias de su DNI
ni de sus fotos guardadas en el servidor."""
from django.db.models.signals import post_delete, pre_save

from .models import FotoProducto, Producto, Puesto, VerificacionVendedor

CAMPOS = {
    Puesto: ('foto',),
    Producto: ('imagen',),
    FotoProducto: ('imagen',),
    VerificacionVendedor: ('foto_documento', 'foto_en_puesto', 'constancia_puesto',
                           'documento_organizacion', 'certificado_organico'),
}


def borrar_archivo(archivo):
    if archivo and archivo.name:
        try:
            archivo.storage.delete(archivo.name)
        except OSError:
            pass


def _al_borrar(sender, instance, **kwargs):
    for campo in CAMPOS[sender]:
        borrar_archivo(getattr(instance, campo))


def _al_cambiar(sender, instance, **kwargs):
    if not instance.pk:
        return
    anterior = sender.objects.filter(pk=instance.pk).first()
    if anterior is None:
        return
    for campo in CAMPOS[sender]:
        viejo = getattr(anterior, campo)
        if viejo and viejo.name != getattr(instance, campo).name:
            borrar_archivo(viejo)


for modelo in CAMPOS:
    post_delete.connect(_al_borrar, sender=modelo, dispatch_uid=f'limpieza-borrar-{modelo.__name__}')
    pre_save.connect(_al_cambiar, sender=modelo, dispatch_uid=f'limpieza-cambiar-{modelo.__name__}')
