"""
Paneles (dashboards) del administrador:
- Panel general: como va toda la pagina (vendedores, productos, ofertas y lo que pasa cada dia).
- Panel de compradores: lo que hace cada comprador (consultas por chat, favoritos, listas, contraofertas y compras).
- Ficha del comprador: su recorrido por la web dia por dia, sus consultas, su lista y sus compras.
Solo los ve el personal del admin (se registran con admin.site.admin_view en admin.py).
"""
from datetime import timedelta
from decimal import Decimal

from django.contrib import admin
from django.contrib.auth.models import User
from django.db.models import Count, F, Q, Sum
from django.db.models.functions import ExtractHour, TruncDate
from django.shortcuts import get_object_or_404, render
from django.utils import timezone

from .models import (
    CompraTerminada, Conversacion, Favorito, ItemCarrito, Mensaje, OfertaNegociacion, PagoComision,
    PerfilUsuario, Producto, Puesto, VentaPuesto, VisitaPagina,
)

DIAS = 14


def _por_dia(consulta, campo, desde):
    """{fecha: cantidad} de una consulta agrupada por dia."""
    filas = (consulta.filter(**{f'{campo}__gte': desde}).annotate(dia=TruncDate(campo))
             .values('dia').annotate(n=Count('id')))
    return {f['dia']: f['n'] for f in filas}


def _barras(series, dias):
    """Arma las filas del grafico de barras por dia: cada serie con su alto en % del maximo."""
    filas = []
    maximo = max([1] + [sum(s.get(d, 0) for s in series.values()) for d in dias])
    for dia in dias:
        partes = [(nombre, s.get(dia, 0), round(100 * s.get(dia, 0) / maximo, 1)) for nombre, s in series.items()]
        filas.append({'dia': dia, 'partes': partes, 'total': sum(p[1] for p in partes)})
    return filas


def _ranking(filas, clave, limite=8):
    filas = sorted(filas, key=lambda f: f[clave], reverse=True)[:limite]
    maximo = max([1] + [f[clave] for f in filas])
    for f in filas:
        f['ancho'] = round(100 * f[clave] / maximo, 1)
    return filas


def panel_general(request):
    ahora = timezone.now()
    desde = ahora - timedelta(days=DIAS - 1)
    dias = [timezone.localdate() - timedelta(days=i) for i in range(DIAS - 1, -1, -1)]
    publicados = Producto.objects.publicados()
    vendedores = PerfilUsuario.objects.filter(rol='PRODUCTOR', usuario__puesto__isnull=False)

    tarjetas = [
        ('Vendedores con puesto', vendedores.count(), 'bi-shop'),
        ('Puestos verificados', vendedores.filter(estado_verificacion='VERIFICADO').count(), 'bi-patch-check'),
        ('Compradores', PerfilUsuario.objects.filter(rol='COMPRADOR').count(), 'bi-people'),
        ('Productos publicados', publicados.count(), 'bi-basket'),
        ('Ofertas premium activas', Producto.objects.ofertas_premium().count(), 'bi-star'),
        ('Ofertas normales activas', Producto.objects.ofertas_activas().filter(tipo_oferta='NORMAL').count(), 'bi-tag'),
        ('Consultas por chat', Conversacion.objects.count(), 'bi-chat-dots'),
        ('Mensajes', Mensaje.objects.count(), 'bi-envelope'),
        ('Favoritos', Favorito.objects.count(), 'bi-heart'),
        ('Compras terminadas', CompraTerminada.objects.count(), 'bi-bag-check'),
    ]
    vendido = VentaPuesto.objects.filter(fecha__gte=desde).aggregate(
        n=Count('id'), unidades=Sum('cantidad'))
    total_vendido = sum((v.total() for v in VentaPuesto.objects.filter(fecha__gte=desde)), Decimal('0'))
    cobrado = PagoComision.objects.filter(estado='CONFIRMADO').aggregate(t=Sum('monto'))['t'] or Decimal('0')

    # Actividad diaria de toda la pagina (compradores y vendedores)
    actividad = _barras({
        'Productos publicados': _por_dia(Producto.objects.all(), 'fecha_publicacion', desde),
        'Ventas': _por_dia(VentaPuesto.objects.all(), 'fecha', desde),
        'Mensajes': _por_dia(Mensaje.objects.all(), 'fecha', desde),
        'Favoritos': _por_dia(Favorito.objects.all(), 'fecha', desde),
        'Agregados a lista': _por_dia(ItemCarrito.objects.all(), 'fecha_agregado', desde),
    }, dias)

    # Interacciones de los vendedores
    filas_vendedores = []
    for perfil in vendedores.select_related('usuario', 'usuario__puesto'):
        u = perfil.usuario
        filas_vendedores.append({
            'nombre': u.get_full_name() or u.username, 'puesto': u.puesto.nombre, 'numero': u.puesto.numero,
            'productos': publicados.filter(productor=u).count(),
            'ventas': VentaPuesto.objects.filter(vendedor=u, fecha__gte=desde).count(),
            'respuestas': Mensaje.objects.filter(autor=u, conversacion__vendedor=u).count(),
            'chats': Conversacion.objects.filter(vendedor=u).count(),
            'favoritos': Favorito.objects.filter(producto__productor=u).count(),
            'en_listas': ItemCarrito.objects.filter(producto__productor=u).count(),
            'verificado': perfil.estado_verificacion == 'VERIFICADO',
        })
    for f in filas_vendedores:
        f['interacciones'] = f['ventas'] + f['respuestas'] + f['chats'] + f['favoritos'] + f['en_listas']

    # Productos con mas interes (favoritos + listas + chats)
    interes = (publicados.annotate(
        n_fav=Count('favoritos', distinct=True), n_chat=Count('conversaciones', distinct=True),
        n_lista=Count('itemcarrito', distinct=True)).select_related('productor__puesto'))
    filas_productos = [{'nombre': p.nombre, 'puesto': p.productor.puesto.nombre if hasattr(p.productor, 'puesto') else '',
                        'favoritos': p.n_fav, 'chats': p.n_chat, 'listas': p.n_lista,
                        'interes': p.n_fav + p.n_chat + p.n_lista} for p in interes]

    categorias = _ranking([{'nombre': f['categoria__nombre'] or 'Sin categoría', 'n': f['n']}
                           for f in publicados.values('categoria__nombre').annotate(n=Count('id'))], 'n', 10)
    mercados = _ranking([{'nombre': f['mercado__nombre'] or 'Otro lugar', 'n': f['n']}
                         for f in Puesto.objects.values('mercado__nombre').annotate(n=Count('id'))], 'n', 8)

    return render(request, 'admin/tablero_general.html', {
        **admin.site.each_context(request), 'title': 'Panel general de la página',
        'tarjetas': tarjetas, 'actividad': actividad, 'leyenda': [p[0] for p in actividad[0]['partes']],
        'dias': DIAS, 'vendido': vendido, 'total_vendido': total_vendido, 'cobrado': cobrado,
        'vendedores': _ranking(filas_vendedores, 'interacciones', 15),
        'productos': _ranking(filas_productos, 'interes', 10),
        'categorias': categorias, 'mercados': mercados,
    })


def panel_compradores(request):
    ahora = timezone.now()
    desde = ahora - timedelta(days=DIAS - 1)
    dias = [timezone.localdate() - timedelta(days=i) for i in range(DIAS - 1, -1, -1)]

    # Comprador: cuenta de comprador o cualquiera que haya consultado, guardado o comprado algo
    activos = (Q(perfil__rol='COMPRADOR') | Q(chats_como_comprador__isnull=False) | Q(favoritos__isnull=False)
               | Q(items_carrito__isnull=False) | Q(compras_terminadas__isnull=False))
    compradores = User.objects.filter(activos, is_staff=False).distinct().select_related('perfil')

    filas = []
    for u in compradores:
        mensajes = Mensaje.objects.filter(autor=u, conversacion__comprador=u)
        compras = CompraTerminada.objects.filter(comprador=u)
        ultima = max(filter(None, [
            mensajes.order_by('-fecha').values_list('fecha', flat=True).first(),
            Favorito.objects.filter(usuario=u).order_by('-fecha').values_list('fecha', flat=True).first(),
            ItemCarrito.objects.filter(comprador=u).order_by('-fecha_agregado').values_list('fecha_agregado', flat=True).first(),
            compras.values_list('fecha', flat=True).first(),
        ]), default=None)
        fila = {
            'id': u.id, 'nombre': u.get_full_name() or u.username,
            'zona': getattr(getattr(u, 'perfil', None), 'ubicacion', '') or '',
            'consultas': Conversacion.objects.filter(comprador=u).count(),
            'mensajes': mensajes.count(),
            'favoritos': Favorito.objects.filter(usuario=u).count(),
            'lista': ItemCarrito.objects.filter(comprador=u).count(),
            'contraofertas': OfertaNegociacion.objects.filter(comprador=u).count(),
            'compras': compras.count(),
            'gastado': compras.aggregate(t=Sum('total'))['t'] or Decimal('0'),
            'ultima': ultima,
        }
        fila['interacciones'] = (fila['consultas'] + fila['mensajes'] + fila['favoritos'] + fila['lista']
                                 + fila['contraofertas'] + fila['compras'])
        filas.append(fila)
    filas.sort(key=lambda f: f['interacciones'], reverse=True)
    maximo = max([1] + [f['interacciones'] for f in filas])
    for f in filas:
        f['ancho'] = round(100 * f['interacciones'] / maximo, 1)

    totales = {clave: sum(f[clave] for f in filas) for clave in
               ('consultas', 'mensajes', 'favoritos', 'lista', 'contraofertas', 'compras')}
    tipos = _ranking([{'nombre': n, 'n': totales[c]} for n, c in (
        ('Abrir un chat con el vendedor', 'consultas'), ('Escribir mensajes', 'mensajes'), ('Guardar en favoritos', 'favoritos'),
        ('Agregar a su lista', 'lista'), ('Pedir mejor precio', 'contraofertas'), ('Terminar una compra', 'compras'))], 'n', 6)

    # Mensajes escritos por el comprador de cada chat (no las respuestas del vendedor)
    mensajes_compradores = Mensaje.objects.filter(autor=F('conversacion__comprador'))
    actividad = _barras({
        'Mensajes a vendedores': _por_dia(mensajes_compradores, 'fecha', desde),
        'Favoritos': _por_dia(Favorito.objects.all(), 'fecha', desde),
        'Agregados a su lista': _por_dia(ItemCarrito.objects.all(), 'fecha_agregado', desde),
        'Compras': _por_dia(CompraTerminada.objects.all(), 'fecha', desde),
    }, dias)

    # A que hora consultan los compradores (hora de Lima)
    horas = {f['h']: f['n'] for f in mensajes_compradores.annotate(h=ExtractHour('fecha')).values('h').annotate(n=Count('id'))}
    max_hora = max([1] + list(horas.values()))
    por_hora = [{'hora': h, 'n': horas.get(h, 0), 'alto': round(100 * horas.get(h, 0) / max_hora, 1)} for h in range(5, 23)]

    # Ultimas consultas: que pregunto cada comprador y sobre que producto
    consultas = (mensajes_compradores.select_related('autor', 'conversacion__producto', 'conversacion__vendedor__puesto')
                 .order_by('-fecha')[:15])

    buscados = _ranking([{'nombre': f['conversacion__producto__nombre'], 'n': f['n']} for f in
                         mensajes_compradores.values('conversacion__producto__nombre').annotate(n=Count('conversacion', distinct=True))], 'n', 8)

    return render(request, 'admin/tablero_compradores.html', {
        **admin.site.each_context(request), 'title': 'Interacciones de los compradores',
        'filas': filas, 'totales': totales, 'tipos': tipos, 'actividad': actividad,
        'leyenda': [p[0] for p in actividad[0]['partes']], 'dias': DIAS, 'por_hora': por_hora,
        'consultas': consultas, 'buscados': buscados,
        'gastado': sum((f['gastado'] for f in filas), Decimal('0')),
    })



# Como se ve cada tipo de accion en el recorrido del comprador (clase de color e icono de texto)
TIPOS = {
    'visita': ('Miró', '👀'), 'busqueda': ('Buscó', '🔎'), 'producto': ('Vio un producto', '🥔'),
    'chat': ('Consultó', '💬'), 'favorito': ('Favorito', '❤️'), 'lista': ('A su lista', '📝'),
    'contraoferta': ('Pidió precio', '🤝'), 'compra': ('Compró', '🛍️'),
}


def ficha_comprador(request, usuario_id):
    """Todo lo que hizo un comprador en la web: su recorrido dia por dia, sus consultas, su lista y sus compras."""
    u = get_object_or_404(User.objects.select_related('perfil'), pk=usuario_id, is_staff=False)
    visitas = VisitaPagina.objects.filter(usuario=u).select_related('producto')
    charlas = (Conversacion.objects.filter(comprador=u).select_related('producto', 'vendedor__puesto')
               .prefetch_related('mensajes__autor').order_by('-actualizada'))
    favoritos = Favorito.objects.filter(usuario=u).select_related('producto__productor__puesto').order_by('-fecha')
    lista = ItemCarrito.objects.filter(comprador=u).select_related('producto__productor__puesto').order_by('-fecha_agregado')
    contraofertas = OfertaNegociacion.objects.filter(comprador=u).select_related('producto__productor').order_by('-fecha_oferta')
    compras = (CompraTerminada.objects.filter(comprador=u)
               .prefetch_related('ventas__producto', 'ventas__vendedor__puesto').order_by('-fecha'))

    # Una sola linea de tiempo con todo lo que hizo
    eventos = []
    for v in visitas:
        tipo = 'busqueda' if v.busqueda else 'producto' if v.producto_id else 'visita'
        eventos.append((v.fecha, tipo, v.titulo, ''))
    for c in charlas:
        primera = next((m for m in c.mensajes.all() if m.autor_id == u.id), None)
        if primera:
            eventos.append((primera.fecha, 'chat', f'Le preguntó a {_nombre(c.vendedor)} por {c.producto.nombre}',
                            f'“{primera.texto}”'))
    for f in favoritos:
        eventos.append((f.fecha, 'favorito', f'Guardó {f.producto.nombre} en sus favoritos', ''))
    for i in lista:
        eventos.append((i.fecha_agregado, 'lista', f'Agregó {i.cantidad} {i.producto.unidad_corta()} de {i.producto.nombre} a su lista', ''))
    for o in contraofertas:
        eventos.append((o.fecha_oferta, 'contraoferta',
                        f'Ofreció S/ {o.precio_unitario_ofrecido} por {o.producto.nombre} ({o.cantidad} {o.producto.unidad_corta()})',
                        f'Respuesta: {o.get_estado_display().lower()}'))
    for c in compras:
        eventos.append((c.fecha, 'compra', f'Terminó su compra: {c.productos} productos en {c.puestos} puestos por S/ {c.total}', ''))
    eventos.sort(key=lambda e: e[0])

    dias = {}
    for fecha, tipo, texto, extra in eventos:
        local = timezone.localtime(fecha)
        dias.setdefault(local.date(), []).append({
            'hora': local, 'tipo': tipo, 'etiqueta': TIPOS[tipo][0], 'icono': TIPOS[tipo][1],
            'texto': texto, 'extra': extra})
    recorrido = [{'dia': d, 'eventos': ev, 'resumen': _resumen_dia(ev)} for d, ev in sorted(dias.items(), reverse=True)]

    busquedas = _ranking([{'nombre': f['busqueda'], 'n': f['n']} for f in
                          visitas.exclude(busqueda='').values('busqueda').annotate(n=Count('id'))], 'n', 8)
    mas_vistos = _ranking([{'nombre': f['producto__nombre'], 'n': f['n']} for f in
                           visitas.filter(producto__isnull=False).values('producto__nombre').annotate(n=Count('id'))], 'n', 8)

    gastado = compras.aggregate(t=Sum('total'))['t'] or Decimal('0')
    tarjetas = [
        (visitas.count(), 'Páginas que abrió'), (visitas.exclude(busqueda='').count(), 'Búsquedas'),
        (charlas.count(), 'Consultas a vendedores'), (favoritos.count(), 'Favoritos'),
        (lista.count(), 'Productos en su lista'), (contraofertas.count(), 'Pidió mejor precio'),
        (compras.count(), 'Compras terminadas'),
    ]
    return render(request, 'admin/tablero_comprador.html', {
        **admin.site.each_context(request), 'title': f'Ficha de {_nombre(u)}',
        'comprador': u, 'nombre': _nombre(u), 'zona': getattr(getattr(u, 'perfil', None), 'ubicacion', ''),
        'tarjetas': tarjetas, 'gastado': gastado, 'recorrido': recorrido, 'tipos': TIPOS,
        'busquedas': busquedas, 'mas_vistos': mas_vistos, 'charlas': charlas, 'favoritos': favoritos,
        'lista': lista, 'contraofertas': contraofertas, 'compras': compras,
        'ultima': eventos[-1][0] if eventos else None,
    })


def _nombre(usuario):
    return usuario.get_full_name() or usuario.username


def _resumen_dia(eventos):
    """'Abrió 12 páginas · 2 búsquedas · 1 compra' para el titulo de cada dia."""
    cuenta = {}
    for e in eventos:
        cuenta[e['tipo']] = cuenta.get(e['tipo'], 0) + 1
    partes = []
    paginas = cuenta.get('visita', 0) + cuenta.get('producto', 0) + cuenta.get('busqueda', 0)
    if paginas:
        partes.append(f"abrió {paginas} página{'s' if paginas != 1 else ''}")
    for tipo, uno, varios in (('chat', 'consulta', 'consultas'), ('favorito', 'favorito', 'favoritos'),
                              ('lista', 'a su lista', 'a su lista'), ('contraoferta', 'pidió precio', 'pidió precio'),
                              ('compra', 'compra', 'compras')):
        n = cuenta.get(tipo, 0)
        if n:
            partes.append(f'{n} {uno if n == 1 else varios}')
    return ' · '.join(partes).capitalize()
