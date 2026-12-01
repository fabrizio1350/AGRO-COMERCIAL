"""robots.txt y sitemap.xml para que Google pueda leer la web."""
from django.conf import settings
from django.http import HttpResponse
from django.urls import reverse
from django.utils.html import escape
from django.views.decorators.cache import cache_control
from django.views.decorators.http import require_GET

from .models import PerfilUsuario, Producto


def _sitio():
    return settings.SITIO_URL.rstrip('/')


@require_GET
@cache_control(max_age=3600, public=True)
def robots_txt(request):
    # El admin no se pone aqui para no mostrar su ruta; ya manda noindex por su cuenta
    privadas = [
        '/carrito/', '/panel-comprador/', '/panel-productor/', '/pasarela-pago/', '/comprobante/',
        '/pagos/', '/perfil/', '/login/', '/logout/', '/mis-pedidos/', '/favoritos/',
        '/notificaciones/', '/mensajes/', '/chat/', '/vendedor/', '/verificacion/',
        '/quiero-vender/', '/producto/nuevo/', '/stock/',
    ]
    lineas = ['User-agent: *', 'Allow: /']
    lineas += ['Disallow: ' + ruta for ruta in privadas]
    lineas += ['', 'Sitemap: %s%s' % (_sitio(), reverse('sitemap_xml')), '']
    return HttpResponse('\n'.join(lineas), content_type='text/plain; charset=utf-8')


@require_GET
@cache_control(max_age=3600, public=True)
def sitemap_xml(request):
    sitio = _sitio()
    paginas = [
        (reverse('inicio'), None, 'daily', '1.0'),
        (reverse('catalogo'), None, 'daily', '0.9'),
        (reverse('ventas_por_oferta'), None, 'daily', '0.9'),
        (reverse('productores'), None, 'weekly', '0.7'),
        (reverse('informacion'), None, 'monthly', '0.5'),
        (reverse('registro'), None, 'monthly', '0.4'),
    ]
    productos = Producto.objects.publicados().exclude(productor__perfil__es_demo=True).only('id', 'fecha_publicacion', 'stock_actualizado')
    vendedores = set()
    for producto in productos:
        fecha = producto.stock_actualizado or producto.fecha_publicacion
        paginas.append((reverse('detalle_producto', args=[producto.id]), fecha, 'daily', '0.8'))
        vendedores.add(producto.productor_id)
    for perfil in PerfilUsuario.objects.filter(usuario_id__in=vendedores):
        if perfil.puede_vender_publicamente():
            paginas.append((reverse('perfil_productor', args=[perfil.usuario_id]), None, 'weekly', '0.6'))

    partes = ['<?xml version="1.0" encoding="UTF-8"?>',
              '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">']
    for ruta, fecha, frecuencia, prioridad in paginas:
        partes.append('  <url>')
        partes.append('    <loc>%s</loc>' % escape(sitio + ruta))
        if fecha:
            partes.append('    <lastmod>%s</lastmod>' % fecha.date().isoformat())
        partes.append('    <changefreq>%s</changefreq>' % frecuencia)
        partes.append('    <priority>%s</priority>' % prioridad)
        partes.append('  </url>')
    partes.append('</urlset>')
    return HttpResponse('\n'.join(partes) + '\n', content_type='application/xml; charset=utf-8')


@require_GET
@cache_control(max_age=86400, public=True)
def favicon_ico(request):
    """Google y algunos navegadores buscan el icono en /favicon.ico."""
    with open(settings.BASE_DIR / 'static' / 'favicon.ico', 'rb') as archivo:
        return HttpResponse(archivo.read(), content_type='image/x-icon')
