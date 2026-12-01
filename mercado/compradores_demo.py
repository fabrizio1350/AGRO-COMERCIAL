"""
Compradores de ejemplo y lo que hacen en la web durante la ultima semana: su recorrido por las paginas,
consultas por chat a los vendedores, favoritos, productos en su lista, contraofertas de precio y compras
terminadas (cada compra queda como venta del vendedor y baja su stock). Tambien las ventas que marcan
los vendedores de ejemplo. Lo usa el comando crear_vendedores_demo para que los paneles del admin tengan datos.

Todo queda con es_demo=True (cuentas sin contraseña) y se borra con: crear_vendedores_demo --borrar
"""
import random
from datetime import timedelta
from decimal import Decimal, ROUND_HALF_UP

from django.contrib.auth.models import User
from django.db import transaction
from django.db.models import F
from django.urls import reverse
from django.utils import timezone

from .models import (
    CompraTerminada, Conversacion, Favorito, ItemCarrito, Mensaje, OfertaNegociacion, PerfilUsuario, Producto,
    VentaPuesto, VisitaPagina,
)
from .recorrido import describir

# (usuario, nombre, apellido, distrito, que tan activo es de 1 a 10)
COMPRADORES = [
    ('demo_comp_andrea', 'Andrea', 'Paredes', 'Yanahuara', 10),
    ('demo_comp_luis', 'Luis', 'Mamani', 'Cerro Colorado', 9),
    ('demo_comp_carmen', 'Carmen', 'Torres', 'Cayma', 8),
    ('demo_comp_patricia', 'Patricia', 'Salas', 'Miraflores', 7),
    ('demo_comp_jhon', 'Jhon', 'Chávez', 'Arequipa (Cercado)', 6),
    ('demo_comp_milagros', 'Milagros', 'Pari', 'Paucarpata', 6),
    ('demo_comp_ronald', 'Ronald', 'Quispe', 'Socabaya', 5),
    ('demo_comp_gloria', 'Gloria', 'Zúñiga', 'Sachaca', 4),
    ('demo_comp_diego', 'Diego', 'Apaza', 'Mariano Melgar', 4),
    ('demo_comp_lucia', 'Lucía', 'Ccahuana', 'Alto Selva Alegre', 3),
    ('demo_comp_kevin', 'Kevin', 'Huamán', 'Cerro Colorado', 2),
    ('demo_comp_sonia', 'Sonia', 'Mendoza', 'José Luis Bustamante y Rivero', 2),
]
USUARIOS_COMPRADORES = [c[0] for c in COMPRADORES]

# Consultas tipicas al puesto y la respuesta del vendedor ({precio}, {ref} y {num} se completan)
CONSULTAS = [
    ('Buenas, ¿hasta qué hora atiende hoy?', 'Hasta las 6 de la tarde, casera.'),
    ('¿Me hace precio si llevo 5 kilos?', 'Sí, se lo dejo a S/ {precio} el kilo.'),
    ('¿Todavía tiene? Paso en la tarde.', 'Sí hay, le separo.'),
    ('¿Acepta Yape?', 'Sí, Yape y Plin. También efectivo.'),
    ('¿En qué parte del mercado está su puesto?', 'En la {ref}, puesto {num}.'),
    ('¿Está fresco? ¿Llegó hoy?', 'Sí, llegó hoy temprano.'),
    ('¿Vende por saco?', 'Sí, por saco le sale más barato. Pregunte nomás.'),
    ('¿Me separa 3 kilos para mañana temprano?', 'Listo, se lo tengo a las 7.'),
    ('¿Cuánto me cobra por 10 kilos?', 'Por 10 kilos le hago S/ {precio} el kilo.'),
    ('Hola, ¿mañana va a tener?', 'Sí, mañana llega más.'),
]
SEGUNDA = ['Ya, gracias. Paso a las 4.', 'Perfecto, voy en un rato.', 'Ok, mañana paso.', 'Gracias casera.']
CONTRAOFERTAS = ['Llevo para mi restaurante, ¿me hace precio?', 'Si me deja a ese precio llevo más.',
                 'Compro cada semana, ¿me hace descuento?']
RESPUESTAS_CONTRA = {'ACEPTADA': 'Ya, trato hecho. Pase por el puesto.', 'RECHAZADA': 'A ese precio no me sale, casero.',
                     'PENDIENTE': ''}


def _momento(rng, desde, ahora):
    """Un momento al azar entre 'desde' y 'ahora', entre las 6 a. m. y las 9 p. m. de Lima."""
    for _ in range(20):
        t = desde + (ahora - desde) * rng.random()
        if 6 <= timezone.localtime(t).hour <= 20:
            return t
    return ahora - timedelta(minutes=rng.randint(5, 90))


def _fechar(modelo, pk, campo, valor):
    # Los campos auto_now_add no se pueden dar al crear: se ajustan despues
    modelo.objects.filter(pk=pk).update(**{campo: valor})


class Recorrido:
    """Junta las visitas a la web de un comprador y las guarda al final con su fecha."""

    def __init__(self):
        self.visitas = []

    def ver(self, usuario, momento, pagina, **datos):
        q = datos.pop('q', '')
        ruta = reverse(pagina, kwargs=datos or None) + (f'?q={q}' if q else '')
        titulo, producto, busqueda = describir(pagina, datos, {'q': q}, usuario)
        self.visitas.append((momento, VisitaPagina(usuario=usuario, ruta=ruta, titulo=titulo,
                                                   producto=producto, busqueda=busqueda)))

    def guardar(self, ahora):
        for momento, visita in self.visitas:
            visita.save()
            _fechar(VisitaPagina, visita.pk, 'fecha', min(momento, ahora))


@transaction.atomic
def crear_compradores(productos, ahora=None):
    """Crea (o rehace) los compradores de ejemplo y sus interacciones con 'productos' (lista de Producto)."""
    ahora = ahora or timezone.now()
    rng = random.Random(2026)
    semana = ahora - timedelta(days=7)
    productos = list(productos)

    compradores = []
    for usuario, nombre, apellido, distrito, actividad in COMPRADORES:
        u, creado = User.objects.get_or_create(username=usuario)
        if not creado and not PerfilUsuario.objects.filter(usuario=u, es_demo=True).exists():
            continue  # nunca se toca una cuenta real con el mismo nombre
        u.first_name, u.last_name = nombre, apellido
        u.set_unusable_password()
        u.save()
        PerfilUsuario.objects.update_or_create(usuario=u, defaults=dict(
            rol='COMPRADOR', es_demo=True, ubicacion=f'{distrito}, Arequipa',
            ofertas_premium_regalo=0, ofertas_normal_regalo=0))
        compradores.append((u, actividad))

    # Se rehace todo cada vez para que no se duplique
    usuarios = [u for u, _ in compradores]
    VisitaPagina.objects.filter(usuario__in=usuarios).delete()
    Conversacion.objects.filter(comprador__in=usuarios).delete()
    Favorito.objects.filter(usuario__in=usuarios).delete()
    ItemCarrito.objects.filter(comprador__in=usuarios).delete()
    OfertaNegociacion.objects.filter(comprador__in=usuarios).delete()
    CompraTerminada.objects.filter(comprador__in=usuarios).delete()
    VentaPuesto.objects.filter(producto__in=productos).delete()

    from .presencial import registrar_ventas_de_compra
    recorrido = Recorrido()

    def llego_al_producto(u, producto, t):
        """Antes de cada accion el comprador entro a la web y abrio el producto (a veces buscandolo)."""
        t -= timedelta(minutes=rng.randint(2, 9))
        recorrido.ver(u, t - timedelta(minutes=rng.randint(1, 3)), 'inicio')
        if rng.random() < 0.5:
            recorrido.ver(u, t - timedelta(seconds=50), 'catalogo', q=producto.nombre.split()[0].lower())
        elif rng.random() < 0.5:
            recorrido.ver(u, t - timedelta(seconds=50), 'ventas_por_oferta')
        recorrido.ver(u, t, 'detalle_producto', producto_id=producto.pk)

    cuenta = {'visitas': 0, 'chats': 0, 'mensajes': 0, 'favoritos': 0, 'lista': 0, 'contraofertas': 0, 'compras': 0, 'ventas': 0}
    for u, actividad in compradores:
        elegidos = rng.sample(productos, min(len(productos), actividad + 3))

        # Consultas por chat
        for producto in elegidos[:max(1, actividad // 2 + 1)]:
            desde = max(semana, producto.fecha_publicacion)
            pregunta, respuesta = rng.choice(CONSULTAS)
            puesto = getattr(producto.productor, 'puesto', None)
            respuesta = respuesta.format(
                precio=(producto.precio_actual() * Decimal('0.9')).quantize(Decimal('0.10'), ROUND_HALF_UP),
                ref=(puesto.referencia if puesto else 'entrada').lower(), num=puesto.numero if puesto else '')
            charla = Conversacion.objects.create(producto=producto, comprador=u, vendedor=producto.productor)
            t = _momento(rng, desde, ahora - timedelta(minutes=30))
            llego_al_producto(u, producto, t)
            _fechar(Conversacion, charla.pk, 'creada', t)
            textos = [(u, pregunta)]
            if rng.random() < 0.85:  # casi siempre el vendedor responde
                textos.append((producto.productor, respuesta))
                if rng.random() < 0.5:
                    textos.append((u, rng.choice(SEGUNDA)))
            for autor, texto in textos:
                m = Mensaje.objects.create(conversacion=charla, autor=autor, texto=texto, leido=True)
                _fechar(Mensaje, m.pk, 'fecha', min(t, ahora))
                t += timedelta(minutes=rng.randint(3, 40))
                cuenta['mensajes'] += 1
            Conversacion.objects.filter(pk=charla.pk).update(actualizada=min(t, ahora))
            if len(textos) > 1:  # vuelve a ver la respuesta del vendedor
                recorrido.ver(u, t - timedelta(minutes=2), 'conversacion', conversacion_id=charla.pk)
            cuenta['chats'] += 1

        # Favoritos
        for producto in elegidos[:actividad]:
            f = Favorito.objects.create(usuario=u, producto=producto)
            t = _momento(rng, max(semana, producto.fecha_publicacion), ahora)
            llego_al_producto(u, producto, t)
            _fechar(Favorito, f.pk, 'fecha', t)
            cuenta['favoritos'] += 1

        # Lo que tiene ahora en su lista de compras
        for producto in elegidos[-max(1, actividad // 3):]:
            item = ItemCarrito.objects.create(comprador=u, producto=producto, cantidad=rng.randint(1, 5))
            t = _momento(rng, max(semana, producto.fecha_publicacion), ahora)
            llego_al_producto(u, producto, t)
            recorrido.ver(u, t + timedelta(minutes=1), 'carrito')
            _fechar(ItemCarrito, item.pk, 'fecha_agregado', t)
            cuenta['lista'] += 1

        # Contraofertas de precio (los mas activos compran por cantidad)
        for producto in elegidos[1:1 + actividad // 4]:
            estado = rng.choice(['ACEPTADA', 'ACEPTADA', 'RECHAZADA', 'PENDIENTE'])
            precio = (producto.precio_actual() * Decimal('0.85')).quantize(Decimal('0.10'), ROUND_HALF_UP)
            o = OfertaNegociacion.objects.create(
                producto=producto, comprador=u, cantidad=rng.choice([10, 15, 20, 25]), precio_unitario_ofrecido=precio,
                mensaje=rng.choice(CONTRAOFERTAS), respuesta_vendedor=RESPUESTAS_CONTRA[estado], estado=estado)
            t = _momento(rng, max(semana, producto.fecha_publicacion), ahora)
            llego_al_producto(u, producto, t)
            _fechar(OfertaNegociacion, o.pk, 'fecha_oferta', t)
            cuenta['contraofertas'] += 1

        # Compras terminadas: arma su lista, va al mercado y toca "Terminar compra".
        # Cada producto queda como venta del vendedor y baja su stock.
        for _ in range(actividad // 3):
            items = rng.sample(productos, rng.randint(2, 4))
            t = _momento(rng, max([semana] + [p.fecha_publicacion for p in items]), ahora)
            por_puesto, vendidos = {}, []
            for producto in items:
                cantidad = rng.randint(1, 4)
                precio = producto.precio_actual()
                puesto = producto.productor.puesto.nombre + ' · ' + producto.productor.puesto.titulo_puesto()
                grupo = por_puesto.setdefault(puesto, {'puesto': puesto, 'total': Decimal('0'), 'items': []})
                grupo['items'].append({'nombre': producto.nombre, 'cantidad': cantidad,
                                       'unidad': producto.get_unidad_display(), 'precio': str(precio),
                                       'subtotal': str(precio * cantidad)})
                grupo['total'] += precio * cantidad
                vendidos.append((producto, cantidad, precio))
                llego_al_producto(u, producto, max(t - timedelta(hours=rng.randint(2, 20)),
                                                   producto.fecha_publicacion + timedelta(minutes=15)))
            recorrido.ver(u, t - timedelta(minutes=3), 'carrito')
            total = sum((g['total'] for g in por_puesto.values()), Decimal('0'))
            detalle = [{**g, 'total': str(g['total'])} for g in por_puesto.values()]
            c = CompraTerminada.objects.create(comprador=u, total=total, productos=len(items),
                                               puestos=len(por_puesto), detalle=detalle)
            _fechar(CompraTerminada, c.pk, 'fecha', t)
            for venta in registrar_ventas_de_compra(c, vendidos, fecha=t):
                _fechar(VentaPuesto, venta.pk, 'fecha', t)
                cuenta['ventas'] += 1
            cuenta['compras'] += 1

        # Visitas sueltas: entra a mirar ofertas, el mapa de puestos o sus favoritos sin hacer nada mas
        for _ in range(actividad):
            t = _momento(rng, semana, ahora)
            recorrido.ver(u, t, 'inicio')
            for pagina in rng.sample(['ventas_por_oferta', 'productores', 'catalogo', 'mis_favoritos', 'informacion'], 2):
                t += timedelta(minutes=rng.randint(1, 4))
                recorrido.ver(u, t, pagina)
            if rng.random() < 0.6:
                producto = rng.choice(productos)
                t += timedelta(minutes=rng.randint(1, 3))
                recorrido.ver(u, t, 'perfil_productor', usuario_id=producto.productor_id)

    # Ventas a clientes que llegaron al puesto sin la web: el vendedor las marco con "Vendí" (tambien bajan el stock)
    for producto in productos:
        for _ in range(rng.randint(1, 4)):
            cantidad = rng.randint(1, 5)
            t = _momento(rng, max(semana, producto.fecha_publicacion), ahora)
            if not Producto.objects.filter(pk=producto.pk, stock__gte=cantidad + 8).update(stock=F('stock') - cantidad):
                continue
            v = VentaPuesto.objects.create(producto=producto, vendedor=producto.productor,
                                           cantidad=cantidad, precio_unitario=producto.precio_actual())
            _fechar(VentaPuesto, v.pk, 'fecha', t)
            cuenta['ventas'] += 1

    recorrido.guardar(ahora)
    cuenta['visitas'] = len(recorrido.visitas)
    return len(compradores), cuenta
