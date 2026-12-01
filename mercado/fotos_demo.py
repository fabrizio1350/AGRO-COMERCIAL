"""
Fotos de ejemplo para los productos Demo. Son de Wikimedia Commons, con licencia libre (se cita a cada autor
en /informacion/#creditos-fotos). Se usan miniaturas de 500 px, que Wikimedia sirve siempre.
"""

_BASE = 'https://upload.wikimedia.org/wikipedia/commons/thumb/'

# clave: (ruta en Commons, titulo, licencia, autor)
_FOTOS = {
    'rocoto': ('c/cd/Capsicum_pubescens_%28Rocoto%29.JPG', 'Capsicum pubescens (Rocoto)', 'CC BY-SA 4.0', 'Falcodigiada'),
    'aji': ('2/24/Aji_amarillo_fruits_2.jpg', 'Aji amarillo fruits 2', 'CC BY-SA 4.0', 'Frozenmadness'),
    'huacatay': ('e/ef/Tagetes_minuta_head1_%2815756556993%29.jpg', 'Tagetes minuta head1', 'CC BY 2.0', 'Harry Rose'),
    'muna': ('d/df/Minthostachys_mollis_var._mollis_%28Mu%C3%B1a%29.jpg', 'Minthostachys mollis (Muña)', 'CC BY-SA 4.0', 'Chachacomo'),
    'queso': ('4/44/Queso_fresco.JPG', 'Queso fresco', 'CC BY-SA 3.0', 'Geoff'),
    'huevos': ('d/dd/Eggs_in_basket_2020_G1.jpg', 'Eggs in basket 2020', 'CC BY-SA 4.0', 'George Chernilevsky'),
    'pasas': ('7/7d/Raisins_01.jpg', 'Raisins 01', 'CC BY-SA 3.0', 'Paweł Kuźniar'),
    'higos': ('9/91/Dried_figs_%281%29.jpg', 'Dried figs', 'CC BY 2.0', 'François Nguyen'),
    'rosas': ('0/00/Bouquet_de_roses_roses.jpg', 'Bouquet de roses roses', 'CC BY-SA 3.0', 'Jebulon'),
    'alfalfa': ('b/be/Alfalfa_hay_collection.jpg', 'Alfalfa hay collection', 'Dominio público', 'Vabampidis'),
    'plantones': ('6/66/Plantones_de_Quenual.jpg', 'Plantones de Queñual', 'CC BY-SA 3.0', 'Ondando'),
    'cebolla': ('6/61/Market_at_Hildegardplatz_in_Kempten_03.jpg', 'Market at Hildegardplatz in Kempten', 'CC BY-SA 4.0', 'Kritzolina'),
    'platano': ('3/31/Cavendish_banana_from_Maracaibo.jpg', 'Cavendish banana from Maracaibo', 'CC BY-SA 3.0', 'Wilfredor'),
    'manzana': ('1/15/Red_Apple.jpg', 'Red Apple', 'CC BY 2.0', 'Abhijit Tembhekar'),
    'uva': ('5/5e/Wine_grapes03.jpg', 'Wine grapes', 'GFDL 1.2', 'Fir0002'),
    'maiz_morado': ('e/eb/Zea_mays_%27morado%27_MHNT.BOT.2015.34.11.jpg', "Zea mays 'morado'", 'CC BY-SA 3.0', 'Roger Culos'),
    'choclo': ('8/8c/Choclos_peruanos_2018.jpg', 'Choclos peruanos 2018', 'CC BY-SA 4.0', 'MiguelAlanCS'),
    'camote': ('7/74/Sweet_potatoes_2.jpg', 'Sweet potatoes 2', 'CC BY-SA 4.0', 'Melsj'),
    'limon': ('6/68/Lime-Whole-Split.jpg', 'Lime Whole Split', 'CC0', 'Evan-Amos'),
    'lechuga': ('7/7b/Lactuca_sativa_%27Ashbrook%27.jpg', "Lactuca sativa 'Ashbrook'", 'CC BY-SA 4.0', 'DeFacto'),
    'brocoli': ('0/03/Broccoli_and_cross_section_edit.jpg', 'Broccoli and cross section', 'GFDL 1.2', 'Fir0002'),
    'menestras': ('3/3f/Liat_Portal_for_Foodie_Disorder_-_Assorted_Legumes.jpg', 'Assorted Legumes', 'CC BY-SA 4.0', 'HaJunkiyada'),
    'habas': ('a/a1/Liat_Portal_for_Foodie_Disorder_-_Fresh_Fava_Beans.jpg', 'Fresh Fava Beans', 'CC BY-SA 4.0', 'HaJunkiyada'),
    # Fotos tomadas en mercados (Perú y la región), recortadas para los productos de ejemplo
    # (copias en static/imagenes/mercado/). La licencia CC BY-SA pide citar al autor: ver creditos().
    'tomate_mercado': ('f/f0/Tomates_en_canasta.jpg', 'Tomates en canasta', 'CC BY-SA 4.0', 'Alderman roku'),
    'zanahoria_mercado': ('7/71/Exhibicion_en_piso_de_zanahorias.jpg', 'Exhibicion en piso de zanahorias', 'CC BY-SA 4.0', 'Alderman roku'),
    'cebolla_mercado': ('8/8b/Cebollas_y_tub%C3%A9rculos_en_el_Mercado_de_abastos_y_productores_%22Amazonas%22_de_Tocache%2C_Per%C3%BA_%282025%29.jpg', 'Cebollas y tubérculos en el Mercado Amazonas de Tocache, Perú', 'CC BY-SA 4.0', 'Anthu0811'),
    'quinua_mercado': ('b/b2/Quinua_en_bolsa_de_pl%C3%A1stico.jpg', 'Quinua en bolsa de plástico', 'CC BY-SA 4.0', 'Rdrg109'),
    'papa_huancayo_5': ('f/fb/Mercado_Modelo_de_Huancayo_Peru-_Solanum_tuberosum_varieties_V.jpg', 'Mercado Modelo de Huancayo: variedades de papa V', 'CC BY 4.0', 'Thayne Tuason'),
    'maiz_morado_mercado': ('8/89/Peruvian_Maiz_Morado_%28Purple_Corn%29.jpg', 'Peruvian Maiz Morado (Purple Corn)', 'CC BY-SA 4.0', 'Richard H. Moore'),
    'palta_pucallpa': ('b/bc/Mercado_Minorista_de_Pucallpa_verduras.jpg', 'Mercado Minorista de Pucallpa verduras', 'CC BY-SA 4.0', 'Aulaverde'),
    'mandarinas_caqueta': ('2/24/12_mandarinas.jpg', '12 mandarinas', 'CC BY-SA 4.0', 'Rdrg109'),
    'platano_tarapoto': ('9/9e/Parada_de_Pl%C3%A0tans_al_Mercado_N%C3%BAmero_3_de_Tarapoto.jpg', 'Parada de plátanos en el Mercado N.º 3 de Tarapoto', 'CC BY-SA 4.0', 'Pitxiquin'),
    'papa_huancayo_3': ('9/9b/Mercado_Modelo_de_Huancayo_Peru-_Solanum_tuberosum_varieties_III.jpg', 'Mercado Modelo de Huancayo: variedades de papa III', 'CC BY 4.0', 'Thayne Tuason'),
    'tomate_punata': ('e/e7/Tomates%2C_mercado_de_Punata.jpg', 'Tomates, mercado de Punata', 'CC BY-SA 4.0', 'Sofimorenov'),
    'choclo_peru': ('e/e7/Peruvian_corn.jpg', 'Peruvian corn', 'CC BY 2.0', 'Jenny Mealing'),
    'frutas_tocache': ('a/a5/Variedad_de_venta_de_frutas_en_el_Mercado_N%C2%B01_de_Tocache%2C_Per%C3%BA_%282025%29.jpg', 'Venta de frutas en el Mercado N.º 1 de Tocache, Perú', 'CC BY-SA 4.0', 'Anthu0811'),
    'uva_pucallpa': ('7/7c/Mercado_Minorista_de_Pucallpa_verduras_frescas_11.jpg', 'Mercado Minorista de Pucallpa verduras frescas 11', 'CC BY-SA 4.0', 'Aulaverde'),
    'manzana_mercado': ('6/60/Manzanas_en_el_Mercado_Roma.jpg', 'Manzanas en el Mercado Roma', 'CC BY-SA 4.0', 'Lizmich91'),
    'papa_huancayo_6': ('6/61/Mercado_Modelo_de_Huancayo_Peru-_Solanum_tuberosum_varieties_VI.jpg', 'Mercado Modelo de Huancayo: variedades de papa VI', 'CC BY 4.0', 'Thayne Tuason'),
    'camote_mercado': ('3/32/Trozos_de_camote_apilados_a_manera_de_pir%C3%A1mide_en_el_Mercado_de_Medell%C3%ADn.jpg', 'Camote apilado en el Mercado de Medellín', 'CC BY-SA 4.0', 'Katia Flores Torres'),
    'habas_juliaca': ('2/24/Fava_beans_at_Feria_Dominical_in_Juliaca%2C_Puno%2C_Per%C3%BA.jpg', 'Habas en la Feria Dominical de Juliaca, Puno', 'CC BY-SA 4.0', 'H.dav.are'),
    'brocoli_mercado': ('9/97/Br%C3%B3colis_y_coliflores.jpg', 'Brócolis y coliflores', 'CC BY-SA 4.0', 'Guillotinado'),
    'lechuga_mercado': ('0/06/Col%2C_r%C3%A1bano_y_lechuga_fresca_de_temporada_en_Mercado_Michoac%C3%A1n%2C_La_Condesa.jpg', 'Col, rábano y lechuga en el Mercado Michoacán', 'CC BY-SA 4.0', 'Xanyssel'),
    'aji_lamas': ('4/47/Aj%C3%AD_escabeche_en_el_mercado_de_Lamas.jpg', 'Ají escabeche en el mercado de Lamas', 'CC BY-SA 4.0', 'Kristi Denby/Archivo Centro Takiwasi'),
    'huevos_juliaca': ('7/71/Maples_con_huevos_frescos_para_venta.jpg', 'Maples con huevos frescos para venta', 'CC BY-SA 4.0', 'Alderman roku'),
    'limon_lamas': ('8/8f/Limones_en_el_mercado_de_Lamas.jpg', 'Limones en el mercado de Lamas', 'CC BY-SA 4.0', 'Kristi Denby/Archivo Centro Takiwasi'),
    'palta_caqueta': ('e/ef/3_paltas.jpg', '3 paltas', 'CC BY-SA 4.0', 'Rdrg109'),
    'higos_tejar': ('6/67/Higos_a_la_venta_en_El_Tejar%2C_La_Paz.jpg', 'Higos a la venta en El Tejar, La Paz', 'CC BY-SA 4.0', 'Carli WMBO'),
}


# Fotos que se guardaron recortadas en static/imagenes/mercado/
RECORTADAS = {clave for clave in _FOTOS if clave.endswith(('_mercado', '_pucallpa', '_caqueta', '_tarapoto', '_punata', '_peru', '_tocache', '_juliaca', '_lamas', '_tejar')) or clave.startswith('papa_huancayo')}


def foto(clave):
    ruta = _FOTOS[clave][0]
    return f"{_BASE}{ruta}/500px-{ruta.rsplit('/', 1)[1]}"


def creditos():
    """Lista para la pagina de informacion: titulo, autor, licencia y enlace a la ficha en Commons."""
    return [
        {'titulo': titulo + (' (recortada)' if clave in RECORTADAS else ''), 'autor': autor, 'licencia': licencia,
         'enlace': f"https://commons.wikimedia.org/wiki/File:{ruta.rsplit('/', 1)[1]}"}
        for clave, (ruta, titulo, licencia, autor) in _FOTOS.items()
    ]
