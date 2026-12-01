"""
Recorrido de los usuarios por la web: que paginas abren, que buscan y que productos miran.
Lo guarda un middleware (solo usuarios con sesion que no son del personal, solo visitas GET que salieron bien)
y lo ve el administrador en la ficha de cada comprador (tablero.ficha_comprador).
"""
import logging
from datetime import timedelta

from django.utils import timezone

from .models import Conversacion, Producto, VisitaPagina

log = logging.getLogger(__name__)

# Nombre de la url -> como se lee en la ficha del comprador
PAGINAS = {
    'inicio': 'Entró a la página de inicio',
    'catalogo': 'Miró la lista de productos',
    'ventas_por_oferta': 'Miró las ofertas',
    'productores': 'Miró el mapa de puestos',
    'carrito': 'Revisó su lista de compras',
    'panel_comprador': 'Revisó su lista de compras',
    'mis_favoritos': 'Revisó sus favoritos',
    'mensajes': 'Abrió sus mensajes',
    'informacion': 'Leyó cómo funciona la página',
    'notificaciones': 'Revisó sus avisos',
    'perfil': 'Entró a su perfil',
    'mis_pedidos': 'Revisó sus pedidos',
    'detalle_producto': 'Vio un producto',
    'perfil_productor': 'Vio un puesto',
    'conversacion': 'Abrió un chat',
}
REPETIDA = timedelta(minutes=2)  # la misma pagina recargada en ese tiempo no se vuelve a anotar


def describir(url_name, kwargs, parametros, usuario=None):
    """(titulo, producto, busqueda) de una visita."""
    titulo, producto, busqueda = PAGINAS[url_name], None, ''
    if url_name in ('catalogo', 'ventas_por_oferta'):
        busqueda = (parametros.get('q') or '').strip()[:100]
        if busqueda:
            titulo = f'Buscó «{busqueda}»'
    elif url_name == 'detalle_producto':
        producto = Producto.objects.filter(pk=kwargs.get('producto_id')).first()
        if producto:
            titulo = f'Vio el producto {producto.nombre}'
    elif url_name == 'perfil_productor':
        from django.contrib.auth.models import User
        vendedor = User.objects.filter(pk=kwargs.get('usuario_id')).select_related('puesto').first()
        if vendedor:
            puesto = getattr(vendedor, 'puesto', None)
            titulo = f'Vio el puesto de {vendedor.get_full_name() or vendedor.username}'
            if puesto and puesto.numero:
                titulo += f' (puesto {puesto.numero})'
    elif url_name == 'conversacion' and usuario is not None:
        charla = Conversacion.objects.filter(pk=kwargs.get('conversacion_id'), comprador=usuario).select_related('producto').first()
        if charla:
            producto = charla.producto
            titulo = f'Leyó su chat sobre {producto.nombre}'
    return titulo[:150], producto, busqueda


def anotar(request, respuesta):
    usuario = getattr(request, 'user', None)
    coincidencia = getattr(request, 'resolver_match', None)
    if (request.method != 'GET' or respuesta.status_code != 200 or not coincidencia
            or coincidencia.url_name not in PAGINAS or not usuario or not usuario.is_authenticated
            or usuario.is_staff or request.headers.get('X-Requested-With') == 'XMLHttpRequest'):
        return
    ruta = request.get_full_path()[:200]
    ultima = VisitaPagina.objects.filter(usuario=usuario).order_by('-fecha').values('ruta', 'fecha').first()
    if ultima and ultima['ruta'] == ruta and timezone.now() - ultima['fecha'] < REPETIDA:
        return
    titulo, producto, busqueda = describir(coincidencia.url_name, coincidencia.kwargs, request.GET, usuario)
    VisitaPagina.objects.create(usuario=usuario, ruta=ruta, titulo=titulo, producto=producto, busqueda=busqueda)


class RecorridoMiddleware:
    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        respuesta = self.get_response(request)
        try:
            anotar(request, respuesta)
        except Exception:  # anotar el recorrido nunca debe romper la pagina
            log.exception('No se pudo anotar la visita')
        return respuesta
