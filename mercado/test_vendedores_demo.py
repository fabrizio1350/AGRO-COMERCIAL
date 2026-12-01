from io import StringIO

from django.core.management import call_command
from django.test import TestCase, override_settings
from django.contrib.auth.models import User
from django.urls import reverse

from mercado.models import Producto


@override_settings(VERIFICACION_OBLIGATORIA=True)
class VendedoresDemoTests(TestCase):
    def setUp(self):
        call_command('crear_vendedores_demo', stdout=open('/dev/null', 'w'))

    def test_crea_10_vendedores_con_3_ofertas(self):
        self.assertEqual(User.objects.filter(username__startswith='demo_', perfil__rol='PRODUCTOR', perfil__es_demo=True).count(), 10)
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


@override_settings(VERIFICACION_OBLIGATORIA=True)
class PanelesAdminTests(TestCase):
    def setUp(self):
        call_command('crear_vendedores_demo', stdout=open('/dev/null', 'w'))
        self.admin = User.objects.create_superuser('jefe', 'jefe@example.com', 'clave-larga-123')

    def test_crea_12_compradores_con_actividad(self):
        from mercado.models import Conversacion, Favorito, Mensaje, VentaPuesto
        compradores = User.objects.filter(username__startswith='demo_comp_', perfil__es_demo=True)
        self.assertEqual(compradores.count(), 12)
        self.assertFalse(any(u.has_usable_password() for u in compradores))
        self.assertGreater(Conversacion.objects.count(), 20)
        self.assertGreater(Favorito.objects.count(), 40)
        self.assertTrue(VentaPuesto.objects.exists())
        # Nada en el futuro
        from django.utils import timezone
        self.assertFalse(Mensaje.objects.filter(fecha__gt=timezone.now()).exists())

    def test_repetir_no_duplica_interacciones(self):
        from mercado.models import Conversacion, Favorito
        antes = (Conversacion.objects.count(), Favorito.objects.count())
        call_command('crear_vendedores_demo', stdout=open('/dev/null', 'w'))
        self.assertEqual((Conversacion.objects.count(), Favorito.objects.count()), antes)

    def test_paneles_para_el_admin(self):
        from django.conf import settings
        self.client.force_login(self.admin)
        base = '/' + settings.ADMIN_URL
        general = self.client.get(base + 'panel/')
        self.assertContains(general, 'Actividad de la página por día')
        self.assertContains(general, 'Interacciones de los vendedores')
        self.assertContains(general, 'Rosa Quispe')
        compradores = self.client.get(base + 'panel/compradores/')
        self.assertContains(compradores, '¿Quién usa más la página?')
        self.assertContains(compradores, 'Andrea Paredes')
        self.assertContains(compradores, 'preguntó por')
        self.assertContains(self.client.get(base), 'Interacciones de los compradores')

    def test_paneles_cerrados_para_otros(self):
        from django.conf import settings
        base = '/' + settings.ADMIN_URL
        self.assertNotEqual(self.client.get(base + 'panel/').status_code, 200)
        comprador = User.objects.create_user('curioso', password='clave-larga-123')
        self.client.force_login(comprador)
        self.assertEqual(self.client.get(base + 'panel/compradores/').status_code, 404)

    def test_borrar_quita_tambien_compradores(self):
        call_command('crear_vendedores_demo', '--borrar', stdout=open('/dev/null', 'w'))
        self.assertFalse(User.objects.filter(username__startswith='demo_').exists())


class FichaCompradorTests(TestCase):
    """Ficha del comprador en el admin, su recorrido por la web y compras que bajan el stock."""

    @classmethod
    def setUpTestData(cls):
        call_command('crear_vendedores_demo', stdout=StringIO())
        cls.admin = User.objects.create_superuser('jefe', 'jefe@example.com', 'clave-segura-123')

    def test_ficha_muestra_recorrido_consultas_y_compras(self):
        from mercado.models import VisitaPagina
        andrea = User.objects.get(username='demo_comp_andrea')
        self.assertTrue(VisitaPagina.objects.filter(usuario=andrea).exists())
        self.client.force_login(self.admin)
        base = reverse('admin:panel_compradores')
        self.assertContains(self.client.get(base), reverse('admin:panel_comprador_detalle', args=[andrea.pk]))
        r = self.client.get(reverse('admin:panel_comprador_detalle', args=[andrea.pk]))
        for texto in ('Cómo navegó por la página', 'Entró a la página de inicio', 'Sus consultas a los vendedores',
                      'Lo que tiene ahora en su lista', 'Sus compras', 'Bajó'):
            self.assertContains(r, texto)

    def test_compras_de_ejemplo_quedan_como_ventas_y_bajan_stock(self):
        from mercado.models import CompraTerminada, VentaPuesto
        self.assertTrue(CompraTerminada.objects.exists())
        for compra in CompraTerminada.objects.all():
            ventas = compra.ventas.all()
            self.assertTrue(ventas.exists())
            for v in ventas:
                self.assertEqual(v.vendedor_id, v.producto.productor_id)
                self.assertEqual(v.fecha, compra.fecha)
        self.assertTrue(VentaPuesto.objects.filter(compra__isnull=False).exists())
        self.assertFalse(Producto.objects.filter(productor__username__startswith='demo_', stock__lt=0).exists())

    def test_ficha_solo_para_el_personal(self):
        andrea = User.objects.get(username='demo_comp_andrea')
        url = reverse('admin:panel_comprador_detalle', args=[andrea.pk])
        comun = User.objects.create_user('comun', password='clave-segura-123')
        self.client.force_login(comun)
        self.assertEqual(self.client.get(url).status_code, 404)
        self.client.force_login(self.admin)
        self.assertEqual(self.client.get(reverse('admin:panel_comprador_detalle', args=[self.admin.pk])).status_code, 404)


class RecorridoTests(TestCase):
    """El middleware anota las paginas que abre un usuario con sesion (no el personal ni los anonimos)."""

    def setUp(self):
        self.usuario = User.objects.create_user('compradora', password='clave-segura-123')

    def test_anota_paginas_y_busquedas_sin_repetir(self):
        from mercado.models import VisitaPagina
        self.client.get(reverse('inicio'))
        self.assertFalse(VisitaPagina.objects.exists())  # sin sesion no se anota nada
        self.client.force_login(self.usuario)
        self.client.get(reverse('inicio'))
        self.client.get(reverse('inicio'))  # recargar no repite
        self.client.get(reverse('catalogo') + '?q=papa')
        titulos = list(VisitaPagina.objects.filter(usuario=self.usuario).order_by('fecha').values_list('titulo', flat=True))
        self.assertEqual(titulos, ['Entró a la página de inicio', 'Buscó «papa»'])
        self.assertEqual(VisitaPagina.objects.get(busqueda='papa').ruta, '/catalogo/?q=papa')

    def test_no_anota_al_personal(self):
        from mercado.models import VisitaPagina
        jefe = User.objects.create_superuser('jefe2', 'j@example.com', 'clave-segura-123')
        self.client.force_login(jefe)
        self.client.get(reverse('inicio'))
        self.assertFalse(VisitaPagina.objects.exists())
