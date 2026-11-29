import os
import shutil
import tempfile

from django.conf import settings
from django.contrib.auth.models import User
from django.core.cache import cache
from django.test import TestCase, override_settings
from django.urls import reverse

from .models import PerfilUsuario, VerificacionVendedor, almacen_privado
from .tests import PruebasVerificacionVendedor, dar_puesto


class PruebasDatosDeClientes(TestCase):
    setUp = PruebasVerificacionVendedor.setUp
    tearDown = PruebasVerificacionVendedor.tearDown
    _usar_carpeta = PruebasVerificacionVendedor._usar_carpeta
    _datos = PruebasVerificacionVendedor._datos

    def _enviar_verificacion(self):
        dar_puesto(self.vendedor)
        self.client.login(username='nuevo_vendedor', password='clave12345')
        self.client.post(reverse('verificacion_vendedor'), self._datos())
        return VerificacionVendedor.objects.get(usuario=self.vendedor)

    def test_al_aprobar_se_borra_la_foto_del_dni(self):
        verificacion = self._enviar_verificacion()
        ruta_dni = verificacion.foto_documento.path
        ruta_puesto = verificacion.foto_en_puesto.path
        VerificacionVendedor.objects.filter(id=verificacion.id).update(revisado_identidad=True, revisado_puesto=True)
        self.client.login(username='jefe', password='clave12345')
        self.client.post(reverse('admin:mercado_verificacionvendedor_changelist'),
                         {'action': 'aprobar', '_selected_action': [verificacion.id]})
        verificacion.refresh_from_db()
        self.assertFalse(verificacion.foto_documento)
        self.assertFalse(os.path.exists(ruta_dni))
        self.assertTrue(os.path.exists(ruta_puesto))
        self.assertTrue(verificacion.revisado_identidad)

    def test_al_borrar_la_cuenta_no_quedan_documentos(self):
        verificacion = self._enviar_verificacion()
        rutas = [verificacion.foto_documento.path, verificacion.foto_en_puesto.path]
        self.assertTrue(all(os.path.exists(r) for r in rutas))
        self.vendedor.delete()
        self.assertFalse(any(os.path.exists(r) for r in rutas))

    def test_eliminar_mi_cuenta_pide_contrasena(self):
        verificacion = self._enviar_verificacion()
        ruta = verificacion.foto_documento.path
        url = reverse('eliminar_cuenta')
        self.assertContains(self.client.get(url), 'Eliminar mi cuenta')
        self.client.post(url, {'password': 'otra'})
        self.assertTrue(User.objects.filter(username='nuevo_vendedor').exists())
        respuesta = self.client.post(url, {'password': 'clave12345'})
        self.assertRedirects(respuesta, reverse('inicio'))
        self.assertFalse(User.objects.filter(username='nuevo_vendedor').exists())
        self.assertFalse(PerfilUsuario.objects.filter(usuario_id=self.vendedor.id).exists())
        self.assertFalse(os.path.exists(ruta))

    def test_cuenta_de_google_confirma_escribiendo_eliminar(self):
        cliente = User.objects.create_user('google_ana')
        cliente.set_unusable_password()
        cliente.save()
        self.client.force_login(cliente)
        self.client.post(reverse('eliminar_cuenta'), {'confirmacion': 'si'})
        self.assertTrue(User.objects.filter(username='google_ana').exists())
        self.client.post(reverse('eliminar_cuenta'), {'confirmacion': 'eliminar'})
        self.assertFalse(User.objects.filter(username='google_ana').exists())

    def test_el_equipo_no_se_borra_desde_la_web(self):
        self.client.login(username='jefe', password='clave12345')
        self.client.post(reverse('eliminar_cuenta'), {'password': 'clave12345'})
        self.assertTrue(User.objects.filter(username='jefe').exists())


class PruebasPanelAdmin(TestCase):
    def setUp(self):
        cache.clear()
        self.url = '/' + settings.ADMIN_URL

    def test_un_cliente_con_sesion_no_ve_el_panel(self):
        cliente = User.objects.create_user('cliente', password='clave12345')
        self.client.force_login(cliente)
        self.assertEqual(self.client.get(self.url).status_code, 404)
        self.assertEqual(self.client.get(self.url + 'login/').status_code, 404)

    def test_solo_ips_permitidas(self):
        with override_settings(ADMIN_IPS=['190.1.2.3']):
            self.assertEqual(self.client.get(self.url + 'login/', HTTP_X_REAL_IP='200.48.1.1').status_code, 404)
            self.assertEqual(self.client.get(self.url + 'login/', HTTP_X_REAL_IP='190.1.2.3').status_code, 200)

    def test_login_del_panel_se_corta_por_ip(self):
        with override_settings(LIMITES_ACTIVOS=True):
            codigos = [self.client.post(self.url + 'login/', {'username': f'x{i}', 'password': 'y'},
                                        HTTP_X_REAL_IP='200.48.1.1').status_code for i in range(12)]
        self.assertEqual(codigos[:10], [200] * 10)
        self.assertEqual(codigos[10:], [429, 429])
