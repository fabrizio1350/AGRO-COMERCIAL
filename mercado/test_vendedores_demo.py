from django.core.management import call_command
from django.test import TestCase, override_settings
from django.contrib.auth.models import User

from mercado.models import Producto


@override_settings(VERIFICACION_OBLIGATORIA=True)
class VendedoresDemoTests(TestCase):
    def setUp(self):
        call_command('crear_vendedores_demo', stdout=open('/dev/null', 'w'))

    def test_crea_10_vendedores_con_3_ofertas(self):
        self.assertEqual(User.objects.filter(username__startswith='demo_', perfil__es_demo=True).count(), 10)
        self.assertGreaterEqual(Producto.objects.publicados().count(), 15)
        self.assertEqual(Producto.objects.ofertas_premium().count(), 10)
        # Solo fotos de mercado guardadas en el proyecto
        self.assertFalse(Producto.objects.exclude(imagen_url__contains='/imagenes/mercado/').exists())

    def test_se_ven_sin_insignia_ni_sitemap(self):
        respuesta = self.client.get('/catalogo/')
        self.assertEqual(respuesta.context['total_resultados'], Producto.objects.count())
        self.assertNotContains(respuesta, 'Puesto verificado')
        self.assertEqual(self.client.get('/ofertas/').context['total_resultados'], 10)
        producto = Producto.objects.filter(nombre='Tomate').first()
        ficha = self.client.get(f'/producto/{producto.id}/')
        self.assertContains(ficha, 'Tomate')
        self.assertNotContains(ficha, 'Puesto verificado')
        self.assertEqual(self.client.get('/').status_code, 200)
        self.assertNotContains(self.client.get('/sitemap.xml'), '/producto/')

    def test_no_pueden_iniciar_sesion(self):
        self.assertFalse(User.objects.get(username='demo_rosa').has_usable_password())

    def test_repetir_no_duplica_y_borrar_limpia(self):
        total = Producto.objects.count()
        call_command('crear_vendedores_demo', stdout=open('/dev/null', 'w'))
        self.assertEqual(Producto.objects.count(), total)
        call_command('crear_vendedores_demo', '--borrar', stdout=open('/dev/null', 'w'))
        self.assertEqual(Producto.objects.count(), 0)
        self.assertFalse(User.objects.filter(username__startswith='demo_').exists())

    def test_todos_en_el_senor_de_huanca(self):
        from mercado.models import Puesto
        puestos = Puesto.objects.filter(vendedor__username__startswith='demo_')
        self.assertEqual(puestos.count(), 10)
        self.assertEqual(set(puestos.values_list('mercado__nombre', flat=True)), {'Mercado Mayorista Señor de Huanca'})

    def test_publicados_durante_la_ultima_semana(self):
        from datetime import timedelta
        from django.utils import timezone
        ahora = timezone.now()
        fechas = list(Producto.objects.values_list('fecha_publicacion', flat=True))
        self.assertTrue(all(ahora - timedelta(days=7) <= f <= ahora for f in fechas))
        self.assertGreater(len({f.date() for f in fechas}), 4)
        for p in Producto.objects.all():
            self.assertEqual(p.fecha_vencimiento - p.fecha_publicacion, timedelta(days=30))
