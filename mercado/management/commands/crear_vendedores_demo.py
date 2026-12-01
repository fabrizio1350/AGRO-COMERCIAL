"""
Crea 10 vendedores de ejemplo en el Mercado Mayorista Señor de Huanca (Cerro Colorado) para mostrar la web como si estuviera en uso.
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
IMG = settings.STATIC_URL + 'imagenes/'  # en la VPS es /estaticos/
# Todos los vendedores de ejemplo atienden en este mercado
HUANCA = 'Mercado Mayorista Señor de Huanca'  # Google Maps: -16.3786324, -71.5747173


def prod(nombre, categoria, precio, oferta, unidad, stock, imagen, descripcion, dias=0):
    return dict(nombre=nombre, categoria=categoria, precio=precio, oferta=oferta, unidad=unidad,
                stock=stock, imagen=imagen, descripcion=descripcion, dias=dias)


# El primer producto de cada vendedor es su oferta premium; los otros dos, sus ofertas normales.
VENDEDORES = [
    dict(usuario='demo_rosa', nombre='Rosa', apellido='Quispe', negocio='Verduras Rosita',
         mercado=HUANCA, numero='112', referencia='Nave de verduras',
         lat='-16.378632', lng='-71.574717', foto='tomate_mercado.jpg', tarjeta=False,
         productos=[
             prod('Tomate italiano', HORTALIZAS, '3.50', '2.80', 'KG', 35, IMG + 'mercado/tomate_mercado.jpg',
                  'Tomate firme y maduro, para ensalada y salsa.'),
             prod('Zanahoria', HORTALIZAS, '2.00', '1.70', 'KG', 40, IMG + 'mercado/zanahoria_mercado.jpg',
                  'Zanahoria dulce y lavada.', 1),
             prod('Cebolla roja', HORTALIZAS, '2.20', '1.80', 'KG', 60, IMG + 'mercado/cebolla_mercado.jpg',
                  'Cebolla roja arequipeña, firme y de buen tamaño.', 3),
         ]),
    dict(usuario='demo_julian', nombre='Julián', apellido='Condori', negocio='Granos Don Julián',
         mercado=HUANCA, numero='48', referencia='Nave de abarrotes y granos',
         lat='-16.378482', lng='-71.574617', foto='quinua_mercado.jpg', tarjeta=True,
         productos=[
             prod('Quinua blanca', GRANOS, '12.00', '9.90', 'KG', 25, IMG + 'mercado/quinua_mercado.jpg',
                  'Quinua lavada y lista para cocinar.', 8),
             prod('Papa huayro', TUBERCULOS, '3.80', '3.20', 'KG', 60, IMG + 'mercado/papa_huancayo_5.jpg',
                  'Papa harinosa para sancochado y puré.', 4),
             prod('Maíz morado', GRANOS, '5.00', '4.20', 'KG', 30, IMG + 'mercado/maiz_morado_mercado.jpg',
                  'Maíz morado para la chicha y la mazamorra.', 10),
         ]),
    dict(usuario='demo_hugo', nombre='Hugo', apellido='Valdivia', negocio='Frutas Hugo',
         mercado=HUANCA, numero='305', referencia='Nave de frutas',
         lat='-16.378782', lng='-71.574597', foto='frutas_tocache.jpg', tarjeta=True,
         productos=[
             prod('Palta fuerte', FRUTAS, '8.00', '6.50', 'KG', 18, IMG + 'mercado/palta_pucallpa.jpg',
                  'Palta cremosa, madura para hoy y mañana.', 2),
             prod('Mandarina', FRUTAS, '4.00', '3.40', 'KG', 45, IMG + 'mercado/mandarinas_caqueta.jpg',
                  'Mandarina jugosa y dulce.', 3),
             prod('Plátano de seda', FRUTAS, '3.00', '2.50', 'KG', 50, IMG + 'mercado/platano_tarapoto.jpg',
                  'Plátano maduro y dulce.', 2),
         ]),
    dict(usuario='demo_marisol', nombre='Marisol', apellido='Flores', negocio='Puesto Marisol',
         mercado=HUANCA, numero='17', referencia='Nave de tubérculos',
         lat='-16.378432', lng='-71.574837', foto='papa_huancayo_3.jpg', tarjeta=False,
         productos=[
             prod('Papa amarilla', TUBERCULOS, '4.50', '3.60', 'KG', 30, IMG + 'mercado/papa_huancayo_3.jpg',
                  'Papa amarilla para causa y frituras.', 5),
             prod('Tomate redondo', HORTALIZAS, '3.00', '2.50', 'KG', 12, IMG + 'mercado/tomate_punata.jpg',
                  'Tomate redondo de buen color.'),
             prod('Maíz andino surtido', GRANOS, '6.00', '5.00', 'KG', 100, IMG + 'mercado/choclo_peru.jpg',
                  'Maíz morado, blanco y amarillo de la sierra, por kilo.', 1),
         ]),
    dict(usuario='demo_elena', nombre='Elena', apellido='Huamaní', negocio='Frutería Elena',
         mercado=HUANCA, numero='201', referencia='Nave de frutas',
         lat='-16.378812', lng='-71.574867', foto='uva_pucallpa.jpg', tarjeta=True,
         productos=[
             prod('Mandarina sin pepa', FRUTAS, '5.00', '4.00', 'KG', 50, IMG + 'mercado/frutas_tocache.jpg',
                  'Mandarina dulce, fácil de pelar.', 1),
             prod('Uva negra', FRUTAS, '8.00', '6.50', 'KG', 25, IMG + 'mercado/uva_pucallpa.jpg',
                  'Uva de Majes, dulce y jugosa.', 1),
             prod('Manzana roja', FRUTAS, '5.50', '4.80', 'KG', 40, IMG + 'mercado/manzana_mercado.jpg',
                  'Manzana crocante.', 4),
         ]),
    dict(usuario='demo_teofilo', nombre='Teófilo', apellido='Mamani', negocio='Papas Don Teófilo',
         mercado=HUANCA, numero='9', referencia='Nave de tubérculos',
         lat='-16.378552', lng='-71.574467', foto='papa_huancayo_6.jpg', tarjeta=False,
         productos=[
             prod('Papa blanca por saco', TUBERCULOS, '2.20', '1.80', 'KG', 120, IMG + 'mercado/papa_huancayo_6.jpg',
                  'Papa blanca para el día a día. Por saco o por kilo.', 5),
             prod('Yuca blanca', TUBERCULOS, '2.80', '2.30', 'KG', 45, IMG + 'mercado/camote_mercado.jpg',
                  'Yuca fresca para sancochar o freír.', 4),
             prod('Habas secas', 'Legumbres y Menestras', '6.00', '5.20', 'KG', 25, IMG + 'mercado/habas_juliaca.jpg',
                  'Habas secas para tostar o para el shámbar.', 1),
         ]),
    dict(usuario='demo_carmen', nombre='Carmen', apellido='Ccama', negocio='Verduras Doña Carmen',
         mercado=HUANCA, numero='56', referencia='Nave de verduras',
         lat='-16.378712', lng='-71.574967', foto='brocoli_mercado.jpg', tarjeta=False,
         productos=[
             prod('Brócoli', HORTALIZAS, '3.50', '2.80', 'KG', 20, IMG + 'mercado/brocoli_mercado.jpg',
                  'Brócoli verde y compacto.', 1),
             prod('Repollo', HORTALIZAS, '1.50', '1.20', 'UNIDAD', 35, IMG + 'mercado/lechuga_mercado.jpg',
                  'Repollo blanco grande, firme y fresco.'),
             prod('Zanahoria por saco', HORTALIZAS, '1.50', '1.20', 'KG', 150, IMG + 'mercado/zanahoria_mercado.jpg',
                  'Zanahoria mediana, precio especial por cantidad.', 2),
         ]),
    dict(usuario='demo_justina', nombre='Justina', apellido='Huanca', negocio='Ajíes y Hierbas Justina',
         mercado=HUANCA, numero='87', referencia='Pasillo de condimentos',
         lat='-16.378382', lng='-71.574497', foto='aji_lamas.jpg', tarjeta=False,
         productos=[
             prod('Rocoto arequipeño', AJIES, '6.00', '5.00', 'KG', 20, foto('rocoto'),
                  'Rocoto carnoso para el rocoto relleno.', 1),
             prod('Ají amarillo', AJIES, '7.00', '6.00', 'KG', 15, IMG + 'mercado/aji_lamas.jpg',
                  'Ají amarillo fresco para la ocopa.', 2),
             prod('Huacatay', 'Hierbas Aromáticas y Medicinales', '1.00', '0.80', 'ATADO', 40, foto('huacatay'),
                  'Atado de huacatay fresco.'),
         ]),
    dict(usuario='demo_saturnino', nombre='Saturnino', apellido='Ccori', negocio='Granja Don Satu',
         mercado=HUANCA, numero='44', referencia='Zona de lácteos y huevos',
         lat='-16.378882', lng='-71.574517', foto='huevos_juliaca.jpg', tarjeta=False,
         productos=[
             prod('Queso fresco', 'Lácteos y Quesos', '18.00', '15.00', 'KG', 10, foto('queso'),
                  'Queso fresco del día, para el desayuno.'),
             prod('Huevos de granja', 'Huevos y Animales Menores', '0.60', '0.50', 'UNIDAD', 180, IMG + 'mercado/huevos_juliaca.jpg',
                  'Huevos de gallina de chacra. También por bandeja.'),
             prod('Limón sutil', FRUTAS, '4.00', '3.40', 'KG', 50, IMG + 'mercado/limon_lamas.jpg',
                  'Limón con bastante jugo.', 1),
         ]),
    dict(usuario='demo_rocio', nombre='Rocío', apellido='Turpo', negocio='Puesto Rocío',
         mercado=HUANCA, numero='73', referencia='Nave de frutas secas',
         lat='-16.378582', lng='-71.575017', foto='palta_pucallpa.jpg', tarjeta=True,
         productos=[
             prod('Palta criolla', FRUTAS, '6.00', '4.50', 'KG', 15, IMG + 'mercado/palta_caqueta.jpg',
                  'Palta criolla madura.', 3),
             prod('Pasas negras', SECOS, '14.00', '12.00', 'KG', 12, foto('pasas'),
                  'Pasas para el panetón y la mazamorra.', 20),
             prod('Higos secos', SECOS, '20.00', '17.00', 'KG', 8, IMG + 'mercado/higos_tejar.jpg',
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
            horario='Lunes a domingo, 5 a. m. a 6 p. m.',
            direccion='Vía de Evitamiento, Cerro Colorado 04014, Arequipa',
            latitud=Decimal(datos['lat']), longitud=Decimal(datos['lng']),
            efectivo=True, tarjeta=datos['tarjeta'], yape_plin=True,
        ))
        nombre_foto = f"demo_{usuario.username}_mercado.jpg"
        if not puesto.foto or not puesto.foto.name.endswith(nombre_foto):
            origen = settings.BASE_DIR / 'static' / 'imagenes' / 'mercado' / datos['foto']
            with open(origen, 'rb') as archivo:
                puesto.foto.save(nombre_foto, File(archivo), save=True)
        return puesto
