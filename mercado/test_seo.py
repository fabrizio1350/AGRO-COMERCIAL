from django.test import TestCase, override_settings


@override_settings(SITIO_URL='https://mercofertas.proyects.site', ADMIN_URL='gestion-secreta/')
class SeoTests(TestCase):
    def test_robots(self):
        r = self.client.get('/robots.txt')
        self.assertEqual(r.status_code, 200)
        texto = r.content.decode()
        self.assertIn('Allow: /', texto)
        self.assertIn('Disallow: /carrito/', texto)
        self.assertIn('Disallow: /panel-productor/', texto)
        self.assertIn('Sitemap: https://mercofertas.proyects.site/sitemap.xml', texto)
        self.assertNotIn('gestion-secreta', texto)

    def test_sitemap(self):
        r = self.client.get('/sitemap.xml')
        self.assertEqual(r.status_code, 200)
        self.assertIn('application/xml', r['Content-Type'])
        texto = r.content.decode()
        self.assertIn('<loc>https://mercofertas.proyects.site/</loc>', texto)
        self.assertIn('<loc>https://mercofertas.proyects.site/catalogo/</loc>', texto)
        self.assertIn('<loc>https://mercofertas.proyects.site/ofertas/</loc>', texto)
        self.assertNotIn('/carrito/', texto)


class PruebasFavicon(TestCase):
    def test_favicon_ico(self):
        respuesta = self.client.get('/favicon.ico')
        self.assertEqual(respuesta.status_code, 200)
        self.assertEqual(respuesta['Content-Type'], 'image/x-icon')

    def test_base_enlaza_favicon_con_url_real(self):
        respuesta = self.client.get('/')
        self.assertContains(respuesta, 'href="/favicon.ico"')
        self.assertContains(respuesta, 'favicon-192.png')

    def test_portada_tiene_datos_de_la_marca(self):
        import json, re
        html = self.client.get('/').content.decode()
        bloque = re.search(r'<script type="application/ld\+json">(.*?)</script>', html, re.S).group(1)
        datos = json.loads(bloque)
        self.assertEqual(datos['@graph'][0]['name'], 'MercOfertas')
