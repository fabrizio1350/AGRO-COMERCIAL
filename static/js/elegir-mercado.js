// Al elegir el mercado de la lista: oculta el nombre libre y lleva el mapa al mercado
(function () {
    var lista = document.getElementById('id_mercado_elegido');
    if (!lista) return;
    var campoNombre = document.getElementById('campoNombrePuesto');
    var buscador = document.getElementById('textoLugar');
    var zonaMapa = document.getElementById('zonaMapa');
    var puntos = {};
    try { puntos = JSON.parse(document.getElementById('puntosMercados').textContent) || {}; } catch (e) { puntos = {}; }

    function actualizar(buscarEnMapa) {
        var opcion = lista.options[lista.selectedIndex];
        var esOtro = lista.value === 'otro';
        if (campoNombre) campoNombre.classList.toggle('d-none', !esOtro);
        if (!buscarEnMapa || !lista.value || esOtro || !buscador) return;
        if (zonaMapa && zonaMapa.classList.contains('d-none')) return;  // el puesto ya esta marcado
        var punto = puntos[lista.value];
        if (punto) {
            // Mercado con su ubicacion conocida: el marcador va directo, sin buscar por nombre
            buscador.value = opcion.text;
            document.dispatchEvent(new CustomEvent('mapa-puesto:ir', { detail: punto }));
            return;
        }
        var distrito = opcion.parentNode && opcion.parentNode.label ? ', ' + opcion.parentNode.label : '';
        buscador.value = opcion.text + distrito;
        buscador.dispatchEvent(new Event('input', { bubbles: true }));
        buscador.focus();
    }

    lista.addEventListener('change', function () { actualizar(true); });
    actualizar(false);
})();
