from django.contrib.auth.models import User
from django.test import TestCase
from django.urls import reverse

from .models import Mercado, PerfilUsuario, Puesto


class PruebasElegirMercado(TestCase):
    def setUp(self):
        self.vendedor = User.objects.create_user('vende_camilo', password='clave12345', first_name='Rosa')
        PerfilUsuario.objects.create(usuario=self.vendedor, rol='PRODUCTOR')
        self.client.force_login(self.vendedor)
        self.datos = {'latitud': '-16.403200', 'longitud': '-71.534300', 'efectivo': 'on'}

    def test_la_lista_trae_los_mercados_de_arequipa(self):
        self.assertTrue(Mercado.objects.filter(nombre='Mercado San Camilo', distrito='Arequipa').exists())
        self.assertTrue(Mercado.objects.filter(nombre='Mercado Mayorista Señor de Huanca').exists())
        pagina = self.client.get(reverse('configurar_puesto'))
        self.assertContains(pagina, 'Mercado San Camilo')
        self.assertContains(pagina, '<optgroup label="Cerro Colorado">')

    def test_senor_de_huanca_lleva_su_punto_en_el_mapa(self):
        huanca = Mercado.objects.get(nombre='Mercado Mayorista Señor de Huanca')
        self.assertEqual(huanca.direccion, 'Vía de Evitamiento 04014')
        pagina = self.client.get(reverse('configurar_puesto'))
        self.assertContains(pagina, 'id="puntosMercados"')
        self.assertContains(pagina, '"lat": -16.378632')
        self.assertContains(pagina, 'V\\u00eda de Evitamiento 04014, Cerro Colorado, Arequipa')

    def test_elegir_mercado_pone_su_nombre(self):
        camilo = Mercado.objects.get(nombre='Mercado San Camilo')
        self.client.post(reverse('configurar_puesto'), {**self.datos, 'mercado_elegido': str(camilo.pk), 'nombre': 'otro texto'})
        puesto = Puesto.objects.get(vendedor=self.vendedor)
        self.assertEqual(puesto.mercado, camilo)
        self.assertEqual(puesto.nombre, 'Mercado San Camilo')

    def test_otro_mercado_escribe_el_nombre(self):
        self.client.post(reverse('configurar_puesto'), {**self.datos, 'mercado_elegido': 'otro', 'nombre': 'Feria de mi barrio'})
        puesto = Puesto.objects.get(vendedor=self.vendedor)
        self.assertIsNone(puesto.mercado)
        self.assertEqual(puesto.nombre, 'Feria de mi barrio')

    def test_hay_que_elegir_algo(self):
        respuesta = self.client.post(reverse('configurar_puesto'), self.datos)
        self.assertContains(respuesta, 'Elige tu mercado de la lista')
        self.assertFalse(Puesto.objects.filter(vendedor=self.vendedor).exists())

    def test_mercado_inactivo_no_se_puede_elegir(self):
        camilo = Mercado.objects.get(nombre='Mercado San Camilo')
        camilo.activo = False
        camilo.save()
        self.client.post(reverse('configurar_puesto'), {**self.datos, 'mercado_elegido': str(camilo.pk)})
        self.assertFalse(Puesto.objects.filter(vendedor=self.vendedor).exists())
