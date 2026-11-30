// Al elegir el mercado de la lista: oculta el nombre libre y busca el mercado en el mapa
(function () {
    var lista = document.getElementById('id_mercado_elegido');
    if (!lista) return;
    var campoNombre = document.getElementById('campoNombrePuesto');
    var buscador = document.getElementById('textoLugar');
    var zonaMapa = document.getElementById('zonaMapa');

    function actualizar(buscarEnMapa) {
        var opcion = lista.options[lista.selectedIndex];
        var esOtro = lista.value === 'otro';
        if (campoNombre) campoNombre.classList.toggle('d-none', !esOtro);
        if (!buscarEnMapa || !lista.value || esOtro || !buscador) return;
        if (zonaMapa && zonaMapa.classList.contains('d-none')) return;  // el puesto ya esta marcado
        var distrito = opcion.parentNode && opcion.parentNode.label ? ', ' + opcion.parentNode.label : '';
        buscador.value = opcion.text + distrito;
        buscador.dispatchEvent(new Event('input', { bubbles: true }));
        buscador.focus();
    }

    lista.addEventListener('change', function () { actualizar(true); });
    actualizar(false);
})();
