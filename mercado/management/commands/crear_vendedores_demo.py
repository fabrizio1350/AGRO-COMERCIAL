"""
Crea 10 vendedores de ejemplo en mercados de Arequipa para mostrar la web como si estuviera en uso.
Cada uno tiene sus 3 ofertas gratis (1 premium y 2 normales). Solo fotos de productos, sin personas.

Uso:
    python manage.py crear_vendedores_demo          # crea o actualiza los vendedores de ejemplo
    python manage.py crear_vendedores_demo --borrar # los elimina con sus productos y fotos

Internamente quedan con es_demo=True: no pueden iniciar sesion, no reciben la insignia
"Puesto verificado" y no salen en el sitemap de Google.
"""
from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.contrib.auth.models import User
from django.core.files import File
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from mercado.fotos_demo import foto
from mercado.models import CATEGORIAS_AGRICOLAS, Categoria, Mercado, PerfilUsuario, Producto, Puesto

HORTALIZAS = 'Hortalizas y Verduras'
FRUTAS = 'Frutas de Estación'
TUBERCULOS = 'Tubérculos y Raíces'
GRANOS = 'Granos y Cereales'
AJIES = 'Ajíes, Rocotos y Condimentos'
SECOS = 'Frutos Secos y Deshidratados'
IMG = '/static/imagenes/'


def prod(nombre, categoria, precio, oferta, unidad, stock, imagen, descripcion, dias=0):
    return dict(nombre=nombre, categoria=categoria, precio=precio, oferta=oferta, unidad=unidad,
                stock=stock, imagen=imagen, descripcion=descripcion, dias=dias)


# El primer producto de cada vendedor es su oferta premium; los otros dos, sus ofertas normales.
VENDEDORES = [
    dict(usuario='demo_rosa', nombre='Rosa', apellido='Quispe', negocio='Verduras Rosita',
         mercado='Mercado San Camilo', numero='112', referencia='Pasillo de verduras',
         lat='-16.401750', lng='-71.533180', foto='tomate.jpg', tarjeta=False,
         productos=[
             prod('Tomate italiano', HORTALIZAS, '3.50', '2.80', 'KG', 35, IMG + 'tomate.jpg',
                  'Tomate firme y maduro, para ensalada y salsa.'),
             prod('Zanahoria', HORTALIZAS, '2.00', '1.70', 'KG', 40, IMG + 'zanahoria.jpg',
                  'Zanahoria dulce y lavada.', 1),
             prod('Cebolla roja', HORTALIZAS, '2.20', '1.80', 'KG', 60, foto('cebolla'),
                  'Cebolla roja arequipeña, firme y de buen tamaño.', 3),
         ]),
    dict(usuario='demo_julian', nombre='Julián', apellido='Condori', negocio='Granos Don Julián',
         mercado='Mercado San Camilo', numero='48', referencia='Zona de abarrotes y granos',
         lat='-16.401420', lng='-71.532760', foto='quinua_blanca.jpg', tarjeta=True,
         productos=[
             prod('Quinua blanca', GRANOS, '12.00', '9.90', 'KG', 25, IMG + 'quinua_blanca.jpg',
                  'Quinua lavada y lista para cocinar.', 8),
             prod('Papa huayro', TUBERCULOS, '3.80', '3.20', 'KG', 60, IMG + 'papa_amarilla.jpg',
                  'Papa harinosa para sancochado y puré.', 4),
             prod('Maíz morado', GRANOS, '5.00', '4.20', 'KG', 30, foto('maiz_morado'),
                  'Maíz morado para la chicha y la mazamorra.', 10),
         ]),
    dict(usuario='demo_hugo', nombre='Hugo', apellido='Valdivia', negocio='Frutas Hugo',
         mercado='Mercado 4 de Agosto', numero='305', referencia='Nave de frutas',
         lat='-16.423650', lng='-71.520790', foto='palta_hass.jpg', tarjeta=True,
         productos=[
             prod('Palta fuerte', FRUTAS, '8.00', '6.50', 'KG', 18, IMG + 'palta_hass.jpg',
                  'Palta cremosa, madura para hoy y mañana.', 2),
             prod('Mandarina', FRUTAS, '4.00', '3.40', 'KG', 45, IMG + 'mandarina.jpg',
                  'Mandarina jugosa y dulce.', 3),
             prod('Plátano de seda', FRUTAS, '3.00', '2.50', 'KG', 50, foto('platano'),
                  'Plátano maduro y dulce.', 2),
         ]),
    dict(usuario='demo_marisol', nombre='Marisol', apellido='Flores', negocio='Puesto Marisol',
         mercado='Mercado Mayorista Metropolitano Río Seco', numero='17', referencia='Al lado de las juguerías',
         lat='-16.360800', lng='-71.567900', foto='papa_amarilla.jpg', tarjeta=False,
         productos=[
             prod('Papa amarilla', TUBERCULOS, '4.50', '3.60', 'KG', 30, IMG + 'papa_amarilla.jpg',
                  'Papa amarilla para causa y frituras.', 5),
             prod('Tomate redondo', HORTALIZAS, '3.00', '2.50', 'KG', 12, IMG + 'tomate.jpg',
                  'Tomate redondo de buen color.'),
             prod('Choclo', GRANOS, '1.00', '0.80', 'UNIDAD', 100, foto('choclo'),
                  'Choclo tierno para sancochado y humitas.', 1),
         ]),
    dict(usuario='demo_elena', nombre='Elena', apellido='Huamaní', negocio='Frutería Elena',
         mercado='Mercado San Camilo', numero='201', referencia='Nave de frutas, segundo pasillo',
         lat='-16.401980', lng='-71.533560', foto='mandarina.jpg', tarjeta=True,
         productos=[
             prod('Mandarina sin pepa', FRUTAS, '5.00', '4.00', 'KG', 50, IMG + 'mandarina.jpg',
                  'Mandarina dulce, fácil de pelar.', 1),
             prod('Uva negra', FRUTAS, '8.00', '6.50', 'KG', 25, foto('uva'),
                  'Uva de Majes, dulce y jugosa.', 1),
             prod('Manzana roja', FRUTAS, '5.50', '4.80', 'KG', 40, foto('manzana'),
                  'Manzana crocante.', 4),
         ]),
    dict(usuario='demo_teofilo', nombre='Teófilo', apellido='Mamani', negocio='Papas Don Teófilo',
         mercado='Mercado Mayorista Señor de Huanca', numero='9', referencia='Nave de tubérculos',
         lat='-16.372000', lng='-71.548000', foto='papa_amarilla.jpg', tarjeta=False,
         productos=[
             prod('Papa blanca por saco', TUBERCULOS, '2.20', '1.80', 'KG', 120, IMG + 'papa_amarilla.jpg',
                  'Papa blanca para el día a día. Por saco o por kilo.', 5),
             prod('Camote amarillo', TUBERCULOS, '2.80', '2.30', 'KG', 45, foto('camote'),
                  'Camote dulce para el chicharrón y los postres.', 4),
             prod('Habas verdes', 'Legumbres y Menestras', '4.00', '3.30', 'KG', 25, foto('habas'),
                  'Habas tiernas para el chupe y la sarza.', 1),
         ]),
    dict(usuario='demo_carmen', nombre='Carmen', apellido='Ccama', negocio='Verduras Doña Carmen',
         mercado='Mercado El Palomar', numero='56', referencia='Pasillo de verduras',
         lat='-16.410900', lng='-71.528400', foto='zanahoria.jpg', tarjeta=False,
         productos=[
             prod('Brócoli', HORTALIZAS, '3.50', '2.80', 'KG', 20, foto('brocoli'),
                  'Brócoli verde y compacto.', 1),
             prod('Lechuga', HORTALIZAS, '1.50', '1.20', 'UNIDAD', 35, foto('lechuga'),
                  'Lechuga crespa cosechada esta mañana.'),
             prod('Zanahoria por saco', HORTALIZAS, '1.50', '1.20', 'KG', 150, IMG + 'zanahoria.jpg',
                  'Zanahoria mediana, precio especial por cantidad.', 2),
         ]),
    dict(usuario='demo_justina', nombre='Justina', apellido='Huanca', negocio='Ajíes y Hierbas Justina',
         mercado='Mercado San Camilo', numero='87', referencia='Pasillo de condimentos',
         lat='-16.401600', lng='-71.533900', foto='tomate.jpg', tarjeta=False,
         productos=[
             prod('Rocoto arequipeño', AJIES, '6.00', '5.00', 'KG', 20, foto('rocoto'),
                  'Rocoto carnoso para el rocoto relleno.', 1),
             prod('Ají amarillo', AJIES, '7.00', '6.00', 'KG', 15, foto('aji'),
                  'Ají amarillo fresco para la ocopa.', 2),
             prod('Huacatay', 'Hierbas Aromáticas y Medicinales', '1.00', '0.80', 'ATADO', 40, foto('huacatay'),
                  'Atado de huacatay fresco.'),
         ]),
    dict(usuario='demo_saturnino', nombre='Saturnino', apellido='Ccori', negocio='Granja Don Satu',
         mercado='Mercado Mayorista Señor de Huanca', numero='44', referencia='Zona de lácteos y huevos',
         lat='-16.372300', lng='-71.548400', foto='finca_productor.jpg', tarjeta=False,
         productos=[
             prod('Queso fresco', 'Lácteos y Quesos', '18.00', '15.00', 'KG', 10, foto('queso'),
                  'Queso fresco del día, para el desayuno.'),
             prod('Huevos de granja', 'Huevos y Animales Menores', '0.60', '0.50', 'UNIDAD', 180, foto('huevos'),
                  'Huevos de gallina de chacra. También por bandeja.'),
             prod('Limón sutil', FRUTAS, '4.00', '3.40', 'KG', 50, foto('limon'),
                  'Limón con bastante jugo.', 1),
         ]),
    dict(usuario='demo_rocio', nombre='Rocío', apellido='Turpo', negocio='Puesto Rocío',
         mercado='Mercado Ciudad Mi Trabajo', numero='73', referencia='Zona de frutas secas',
         lat='-16.430900', lng='-71.506600', foto='palta_hass.jpg', tarjeta=True,
         productos=[
             prod('Palta criolla', FRUTAS, '6.00', '4.50', 'KG', 15, IMG + 'palta_hass.jpg',
                  'Palta criolla madura.', 3),
             prod('Pasas negras', SECOS, '14.00', '12.00', 'KG', 12, foto('pasas'),
                  'Pasas para el panetón y la mazamorra.', 20),
             prod('Higos secos', SECOS, '20.00', '17.00', 'KG', 8, foto('higos'),
                  'Higos secos dulces, por kilo o por cuarto.', 20),
         ]),
]

USUARIOS_DEMO = [v['usuario'] for v in VENDEDORES]


class Command(BaseCommand):
    help = 'Crea (o borra con --borrar) 10 vendedores de ejemplo con 3 ofertas cada uno.'

    def add_arguments(self, parser):
        parser.add_argument('--borrar', action='store_true', help='Elimina los vendedores de ejemplo y sus productos.')

    @transaction.atomic
    def handle(self, *args, **opciones):
        if opciones['borrar']:
            # Uno por uno para que tambien se borren las fotos guardadas (señales de limpieza)
            usuarios = list(User.objects.filter(username__in=USUARIOS_DEMO, perfil__es_demo=True))
            for usuario in usuarios:
                usuario.delete()
            self.stdout.write(self.style.WARNING(f'Se eliminaron {len(usuarios)} vendedores de ejemplo.'))
            return

        for nombre, descripcion in CATEGORIAS_AGRICOLAS:
            Categoria.objects.get_or_create(nombre=nombre, defaults={'descripcion': descripcion})

        ahora = timezone.now()
        total = 0
        for datos in VENDEDORES:
            usuario = self.crear_usuario(datos)
            puesto = self.crear_puesto(usuario, datos)
            nombres = []
            for orden, p in enumerate(datos['productos']):
                Producto.objects.update_or_create(productor=usuario, nombre=p['nombre'], defaults=dict(
                    categoria=Categoria.objects.get(nombre=p['categoria']),
                    descripcion=p['descripcion'],
                    precio=Decimal(p['precio']),
                    precio_oferta=Decimal(p['oferta']),
                    en_oferta=True,
                    tipo_oferta='PREMIUM' if orden == 0 else 'NORMAL',
                    oferta_pendiente_pago=False,
                    oferta_inicio=ahora,
                    oferta_fin=None,
                    unidad=p['unidad'],
                    stock=p['stock'],
                    minimo_compra=1,
                    stock_actualizado=ahora,
                    origen=puesto.nombre,
                    imagen_url=p['imagen'],
                    disponible=True,
                    fecha_vencimiento=ahora + timedelta(days=30),
                    fecha_cosecha=timezone.localdate() - timedelta(days=p['dias']),
                ))
                nombres.append(p['nombre'])
            Producto.objects.filter(productor=usuario).exclude(nombre__in=nombres).delete()
            total += len(nombres)

        self.stdout.write(self.style.SUCCESS(
            f'Listo: {len(VENDEDORES)} vendedores y {total} ofertas (1 premium y 2 normales cada uno). '
            f'Para quitarlos: crear_vendedores_demo --borrar'
        ))

    def crear_usuario(self, datos):
        usuario, creado = User.objects.get_or_create(username=datos['usuario'])
        if not creado and not PerfilUsuario.objects.filter(usuario=usuario, es_demo=True).exists():
            raise CommandError(f"El usuario {datos['usuario']} ya existe y no es de ejemplo: no se toca.")
        usuario.first_name = datos['nombre']
        usuario.last_name = datos['apellido']
        usuario.set_unusable_password()
        usuario.save()
        PerfilUsuario.objects.update_or_create(usuario=usuario, defaults=dict(
            rol='PRODUCTOR', es_demo=True, ubicacion=f"{datos['mercado']}, Arequipa",
            nombre_finca=datos['negocio'], ofertas_premium_regalo=0, ofertas_normal_regalo=0,
        ))
        return usuario

    def crear_puesto(self, usuario, datos):
        mercado = Mercado.objects.filter(nombre=datos['mercado']).first()
        puesto, _ = Puesto.objects.update_or_create(vendedor=usuario, defaults=dict(
            mercado=mercado, nombre=datos['mercado'], numero=datos['numero'], referencia=datos['referencia'],
            horario='Lunes a domingo, 6 a. m. a 5 p. m.',
            direccion=f"{mercado.direccion}, {mercado.distrito}" if mercado else 'Arequipa',
            latitud=Decimal(datos['lat']), longitud=Decimal(datos['lng']),
            efectivo=True, tarjeta=datos['tarjeta'], yape_plin=True,
        ))
        if not puesto.foto:
            origen = settings.BASE_DIR / 'static' / 'imagenes' / datos['foto']
            with open(origen, 'rb') as archivo:
                puesto.foto.save(f"demo_{usuario.username}.jpg", File(archivo), save=True)
        return puesto
