import os
import json
import urllib.request
import urllib.parse
import urllib.error
import uuid
from datetime import timedelta
from decimal import Decimal
from django.conf import settings
from django.utils import timezone
from django.core import signing
from django.db import transaction
from django.http import JsonResponse, HttpResponseForbidden, FileResponse, Http404
from django.shortcuts import render, redirect, get_object_or_404
from django.urls import reverse
from django.contrib.auth import authenticate, login, logout
from django.contrib.auth.decorators import login_required
from django.contrib.auth.models import User
from django.contrib import messages
from django.utils.http import url_has_allowed_host_and_scheme
from django.db.models import Q, F, Case, When, Count, Avg, DecimalField, ExpressionWrapper
from .models import (
    PerfilUsuario,
    Producto,
    OfertaNegociacion,
    ItemCarrito,
    Pedido,
    VentaPuesto,
    Puesto,
    ResenaProducto,
    Favorito,
    Conversacion,
    Mensaje,
    Notificacion,
    VerificacionVendedor,
    LUGAR_POR_DEFECTO,
)
from .forms import (
    RegistroUsuarioForm,
    OfertaNegociacionForm,
    PerfilForm,
    VerificacionVendedorForm,
)
from .seguridad import limitar, login_bloqueado




def ofertas_destacadas(limite=10):
    """Ofertas premium vigentes para el carrusel: primero las de mayor descuento."""
    return (
        Producto.objects.ofertas_premium()
        .select_related('categoria', 'productor', 'productor__puesto', 'ubicacion')
        .annotate(descuento_calc=ExpressionWrapper(
            (F('precio') - F('precio_oferta')) * 100 / F('precio'),
            output_field=DecimalField(max_digits=8, decimal_places=2),
        ))
        .order_by('-descuento_calc', 'oferta_fin')[:limite]
    )


def con_precio_vigente(productos):
    """Agrega 'precio_vigente' (oferta si esta activa, si no el normal) para filtrar y ordenar en la base."""
    ids_oferta = Producto.objects.ofertas_activas().values('id')
    return productos.annotate(precio_vigente=Case(
        When(id__in=ids_oferta, then=F('precio_oferta')),
        default=F('precio'),
        output_field=DecimalField(max_digits=8, decimal_places=2),
    ))




def obtener_o_crear_perfil(usuario):
    perfil, _ = PerfilUsuario.objects.get_or_create(usuario=usuario)
    return asegurar_rol_vendedor(perfil)


def asegurar_rol_vendedor(perfil):
    """Quien ya marco su puesto es vendedor: si su perfil quedo como comprador se corrige solo,
    asi nunca se le vuelve a pedir que active su puesto."""
    if perfil.rol != 'PRODUCTOR' and Puesto.objects.filter(vendedor_id=perfil.usuario_id).exists():
        perfil.rol = 'PRODUCTOR'
        perfil.save(update_fields=['rol'])
    return perfil










def informacion(request):
    """Preguntas frecuentes, terminos, privacidad, contacto y creditos de las fotos."""
    from .fotos_demo import creditos
    return render(request, 'informacion.html', {
        'creditos_fotos': creditos(),
        'tarifa_normal': f'{settings.TARIFA_OFERTA_NORMAL:.2f}',
        'tarifa_premium': f'{settings.TARIFA_OFERTA_PREMIUM:.2f}',
    })








@login_required
def responder_oferta(request, oferta_id):
    """Permite al vendedor aceptar o rechazar una oferta de compra, o al comprador llevarla al carrito."""
    oferta = get_object_or_404(OfertaNegociacion, id=oferta_id)
    if request.method == 'POST':
        decision = request.POST.get('decision')
        respuesta = request.POST.get('respuesta_vendedor', '').strip()

        # Accion del vendedor dueno del producto
        if oferta.producto.productor == request.user:
            if decision == 'ACEPTAR':
                oferta.estado = 'ACEPTADA'
                oferta.respuesta_vendedor = respuesta or "Oferta aceptada. Puedes proceder al pago."
                oferta.save()
                Notificacion.avisar(oferta.comprador, f"Tu solicitud por {oferta.producto.nombre} fue aceptada. Ya puedes pagarla.",
                                    reverse('ventas_por_oferta'), 'bi-check-circle')
                messages.success(request, f"Aceptaste la oferta #{oferta.id} de {oferta.comprador.username}.")
            elif decision == 'RECHAZAR':
                oferta.estado = 'RECHAZADA'
                oferta.respuesta_vendedor = respuesta or "No es posible aceptar ese precio por el momento."
                oferta.save()
                Notificacion.avisar(oferta.comprador, f"Tu solicitud por {oferta.producto.nombre} fue rechazada.",
                                    reverse('ventas_por_oferta'), 'bi-x-circle')
                messages.info(request, f"Rechazaste la oferta #{oferta.id}.")
            return redirect('ventas_por_oferta')

        # El comprador puede cancelar su solicitud mientras siga pendiente
        if oferta.comprador == request.user and oferta.estado == 'PENDIENTE' and decision == 'CANCELAR':
            oferta.estado = 'CANCELADA'
            oferta.save()
            Notificacion.avisar(oferta.producto.productor, f"{request.user.username} canceló su solicitud por {oferta.producto.nombre}.",
                                reverse('ventas_por_oferta'), 'bi-slash-circle')
            messages.info(request, "Cancelaste tu solicitud de compra.")
            return redirect('ventas_por_oferta')

        # Accion del comprador para pagar una oferta ya aceptada
        if oferta.comprador == request.user and oferta.estado == 'ACEPTADA' and decision == 'PAGAR_OFERTA':
            ItemCarrito.objects.create(
                comprador=request.user,
                producto=oferta.producto,
                cantidad=oferta.cantidad,
                precio_unitario_acordado=oferta.precio_unitario_ofrecido
            )
            oferta.estado = 'PAGADA'
            oferta.save()
            messages.success(request, "Tu oferta aceptada fue cargada con el precio especial. Completa el pago en la pasarela.")
            return redirect('pasarela_pago')

    return redirect('ventas_por_oferta')












@login_required
def comprobante_pago(request, codigo):
    """Muestra la boleta / comprobante electronico formal generado tras pasar por la pasarela de pago."""
    pedidos_tx = Pedido.objects.filter(comprador=request.user, codigo_transaccion=codigo).select_related('producto', 'producto__productor')
    if not pedidos_tx.exists():
        return redirect('mis_pedidos')

    primer_pedido = pedidos_tx.first()
    serie_boleta = f"P-{primer_pedido.id:06d}" if primer_pedido else "P-000001"
    subtotal_tx = sum(p.total for p in pedidos_tx)
    costo_logistica = Decimal("15.00")
    total_tx = subtotal_tx + costo_logistica

    contexto = {
        'codigo': codigo,
        'serie_boleta': serie_boleta,
        'pedidos_tx': pedidos_tx,
        'primer_pedido': primer_pedido,
        'subtotal_tx': subtotal_tx,
        'costo_logistica': costo_logistica,
        'total_tx': total_tx,
    }
    return render(request, 'comprobante_pago.html', contexto)




def perfil_productor(request, usuario_id):
    """Pagina publica del vendedor: su puesto, productos publicados y calificaciones."""
    # Se busca por productos publicados ademas del rol, porque el usuario puede cambiar de modo
    perfil = get_object_or_404(
        PerfilUsuario.objects.select_related('usuario').filter(Q(rol='PRODUCTOR') | Q(usuario__productos__isnull=False)).distinct(),
        usuario_id=usuario_id,
    )
    if not perfil.puede_vender_publicamente() and request.user != perfil.usuario:
        raise Http404("Este vendedor todavía no está verificado.")
    productos = Producto.objects.publicados().filter(productor=perfil.usuario).select_related('categoria')
    resenas = ResenaProducto.objects.filter(producto__productor=perfil.usuario).select_related('autor', 'producto')
    return render(request, 'perfil_productor.html', {
        'perfil': perfil,
        'productor': perfil.usuario,
        'productos': productos,
        'resenas': resenas[:6],
        'total_resenas': resenas.count(),
        'promedio': resenas.aggregate(p=Avg('calificacion'))['p'],
        'total_vendidos': VentaPuesto.objects.filter(vendedor=perfil.usuario).count(),
    })


@limitar('registro', 5, 60 * 60)
def registro_vista(request):
    if request.user.is_authenticated:
        return redirect('inicio')

    rol_inicial = request.GET.get('rol', 'COMPRADOR')
    if rol_inicial not in ['COMPRADOR', 'PRODUCTOR']:
        rol_inicial = 'COMPRADOR'

    if request.method == 'POST':
        form = RegistroUsuarioForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            PerfilUsuario.objects.create(
                usuario=usuario,
                rol=form.cleaned_data['rol'],
                ruc_dni=form.cleaned_data.get('ruc_dni', ''),
                telefono=form.cleaned_data.get('telefono', ''),
                ubicacion=form.cleaned_data.get('ubicacion', ''),
                nombre_finca=form.cleaned_data.get('nombre_finca', ''),
            )
            login(request, usuario)
            messages.success(request, f"¡Bienvenido(a), {usuario.first_name}! Cuenta creada con contraseña encriptada.")
            if form.cleaned_data['rol'] == 'PRODUCTOR':
                # El vendedor nuevo completa su verificacion antes de que sus productos se muestren
                return redirect('configurar_puesto')
            # Lo primero que ve el comprador nuevo son las ofertas vigentes
            return redirect('ventas_por_oferta')
    else:
        form = RegistroUsuarioForm(initial={'rol': rol_inicial})

    return render(request, 'registro.html', {'form': form, 'rol_inicial': rol_inicial})


@limitar('login', 20, 15 * 60)
def login_vista(request):
    """Apartado de Login que permite ingresar con usuario o con correo Gmail y contrasena encriptada."""
    if request.user.is_authenticated:
        return redirect('inicio')

    modo_acceso = request.GET.get('modo', 'comprador')

    if request.method == 'POST':
        identificador = request.POST.get('username', '').strip()
        password = request.POST.get('password', '')
        modo_elegido = request.POST.get('modo_rol', '')

        # Permitir iniciar sesion escribiendo directamente el correo Gmail o el nombre de usuario
        username_real = identificador
        if '@' in identificador:
            usr_por_correo = User.objects.filter(email__iexact=identificador).first()
            if usr_por_correo:
                username_real = usr_por_correo.username

        usuario = authenticate(request, username=username_real, password=password)
        if usuario is not None:
            perfil = obtener_o_crear_perfil(usuario)
            if perfil.es_demo and not settings.DATOS_DEMO_AUTOMATICOS:
                messages.error(request, "Las cuentas de demostración solo están disponibles en el entorno de prueba.")
                return redirect('login')
            login(request, usuario)
            messages.success(request, f"Sesión iniciada con {usuario.email or usuario.username} ({perfil.get_rol_display()}).")
            # Entro por "Tengo un puesto" con una cuenta de comprador: le ofrecemos pasarla a vendedor
            if modo_elegido == 'PRODUCTOR' and perfil.rol == 'COMPRADOR':
                return redirect('quiero_vender')
            siguiente = request.POST.get('next') or request.GET.get('next', '')
            if siguiente and url_has_allowed_host_and_scheme(
                siguiente, allowed_hosts={request.get_host()}, require_https=request.is_secure(),
            ):
                return redirect(siguiente)
            if perfil.rol == 'PRODUCTOR' and modo_elegido != 'COMPRADOR':
                return redirect('panel_productor')
            return redirect('ventas_por_oferta')
        elif login_bloqueado(username_real):
            messages.error(request, "Hubo demasiados intentos con esa cuenta. Espera 15 minutos e intenta de nuevo.")
        else:
            messages.error(request, "Correo/usuario o contraseña incorrectos. Verifica tus datos.")

    return render(request, 'login.html', {
        'modo_acceso': modo_acceso,
        'google_client_id': getattr(settings, 'GOOGLE_CLIENT_ID', ''),
    })


def login_google(request):
    """
    Redirige directamente a la ventana oficial de Google OAuth 2.0
    (https://accounts.google.com/o/oauth2/v2/auth) con prompt=select_account
    para que el usuario seleccione su correo Gmail autentico.
    """
    import os

    rol_elegido = request.GET.get('rol') or request.POST.get('modo_rol', 'COMPRADOR')
    if rol_elegido not in ['COMPRADOR', 'PRODUCTOR']:
        rol_elegido = 'COMPRADOR'
    request.session['rol_google_pendiente'] = rol_elegido
    # Codigo aleatorio para comprobar que la respuesta de Google viene de este mismo inicio de sesion
    estado_oauth = uuid.uuid4().hex
    request.session['estado_google'] = estado_oauth

    # Las credenciales de Google solo se configuran en el .env del servidor, nunca desde la web
    client_id = (os.environ.get('GOOGLE_CLIENT_ID') or getattr(settings, 'GOOGLE_CLIENT_ID', '')).strip()
    redirect_uri = request.build_absolute_uri('/login/google/callback/')

    if not client_id:
        messages.warning(
            request,
            "El ingreso con Google aún no está configurado en este servidor. Ingresa con tu usuario y contraseña."
        )
        return render(request, 'login.html', {
            'modo_acceso': 'vendedor' if rol_elegido == 'PRODUCTOR' else 'comprador',
            'mostrar_config_google': True,
            'redirect_uri_google': redirect_uri,
        })

    parametros = urllib.parse.urlencode({
        'client_id': client_id,
        'redirect_uri': redirect_uri,
        'response_type': 'code',
        'scope': 'openid email profile',
        'access_type': 'online',
        'prompt': 'select_account',
        'state': estado_oauth,
    })
    return redirect(f"https://accounts.google.com/o/oauth2/v2/auth?{parametros}")


def login_google_callback(request):
    """
    Recibe la respuesta oficial de Google OAuth 2.0 tras seleccionar el Gmail autentico,
    obtiene los datos reales del usuario desde googleapis.com y lo autentica en Django.
    """
    import os

    error_google = request.GET.get('error')
    if error_google:
        messages.error(request, f"Inicio con Google cancelado: {error_google}")
        return redirect('login')

    code = request.GET.get('code', '').strip()
    estado_esperado = request.session.pop('estado_google', None)
    if not estado_esperado or request.GET.get('state') != estado_esperado:
        messages.error(request, "No pudimos validar el inicio con Google. Intenta de nuevo.")
        return redirect('login')
    rol_elegido = request.session.get('rol_google_pendiente', 'COMPRADOR')
    if rol_elegido not in ['COMPRADOR', 'PRODUCTOR']:
        rol_elegido = 'COMPRADOR'

    if not code:
        return redirect('login')

    client_id = (os.environ.get('GOOGLE_CLIENT_ID') or getattr(settings, 'GOOGLE_CLIENT_ID', '')).strip()
    client_secret = (os.environ.get('GOOGLE_CLIENT_SECRET') or getattr(settings, 'GOOGLE_CLIENT_SECRET', '')).strip()
    redirect_uri = request.build_absolute_uri('/login/google/callback/')

    try:
        datos_post = urllib.parse.urlencode({
            'code': code,
            'client_id': client_id,
            'client_secret': client_secret,
            'redirect_uri': redirect_uri,
            'grant_type': 'authorization_code',
        }).encode('utf-8')

        req_token = urllib.request.Request(
            'https://oauth2.googleapis.com/token',
            data=datos_post,
            headers={'Content-Type': 'application/x-www-form-urlencoded'},
            method='POST'
        )
        with urllib.request.urlopen(req_token, timeout=10) as resp_token:
            token_json = json.loads(resp_token.read().decode('utf-8'))

        access_token = token_json.get('access_token')
        req_userinfo = urllib.request.Request(
            'https://www.googleapis.com/oauth2/v3/userinfo',
            headers={'Authorization': f'Bearer {access_token}'},
            method='GET'
        )
        with urllib.request.urlopen(req_userinfo, timeout=10) as resp_user:
            info_google = json.loads(resp_user.read().decode('utf-8'))

        email_google = info_google.get('email', '').strip().lower()
        google_sub = info_google.get('sub')
        email_verificado = info_google.get('email_verified') is True
        nombre_google = info_google.get('given_name', '')
        apellido_google = info_google.get('family_name', '')
    except (OSError, ValueError, AttributeError):
        messages.error(request, "No se pudo validar tu cuenta con Google.")
        return redirect('login')

    if not email_google or not email_verificado or not isinstance(google_sub, str) or not 0 < len(google_sub) <= 255:
        messages.error(request, "Google no confirmó una identidad con correo verificado.")
        return redirect('login')

    vinculo = request.session.pop('vincular_google', None)
    if vinculo:
        return completar_vinculo_google(request, vinculo, google_sub, email_google)

    with transaction.atomic():
        perfil = PerfilUsuario.objects.select_related('usuario').filter(google_sub=google_sub).first()
        if perfil is None:
            if User.objects.filter(email__iexact=email_google).exists():
                messages.error(
                    request,
                    "Ya tienes una cuenta con ese correo, pero aún no está vinculada con Google. "
                    "Ingresa con tu contraseña y vincúlala desde Mi perfil. Si tu cuenta no tiene contraseña, "
                    "pide al administrador un enlace para vincularla."
                )
                return redirect('login')
            base_username = email_google.split('@')[0][:20]
            username_final = base_username
            contador = 1
            while User.objects.filter(username=username_final).exists():
                username_final = f"{base_username}{contador}"
                contador += 1
            usuario = User.objects.create_user(
                username=username_final, email=email_google,
                first_name=nombre_google or base_username.capitalize(), last_name=apellido_google,
            )
            perfil = PerfilUsuario.objects.create(
                usuario=usuario, google_sub=google_sub, rol=rol_elegido, ubicacion=LUGAR_POR_DEFECTO,
            )

    usuario = perfil.usuario
    if not usuario.is_active:
        messages.error(request, "La cuenta no está activa.")
        return redirect('login')
    login(request, usuario)
    messages.success(request, f"¡Bienvenido(a), {usuario.first_name}! Ingresaste con tu cuenta oficial de Google ({usuario.email}).")
    perfil = obtener_o_crear_perfil(usuario)
    # Entro por "Tengo un puesto" con una cuenta de comprador: le ofrecemos pasarla a vendedor
    if rol_elegido == 'PRODUCTOR' and perfil.rol == 'COMPRADOR':
        return redirect('quiero_vender')
    # Una cuenta que vende tambien compra: si entro por "Comprar", va a las ofertas
    if perfil.rol == 'PRODUCTOR' and rol_elegido == 'PRODUCTOR':
        return redirect('panel_productor' if hasattr(usuario, 'puesto') else 'configurar_puesto')
    return redirect('ventas_por_oferta')


SAL_ENLACE_GOOGLE = 'vincular-google'
HORAS_ENLACE_GOOGLE = 1


def crear_enlace_google(usuario):
    """Codigo firmado que el administrador entrega a una persona para vincular su Google (dura 1 hora)."""
    return signing.dumps({'usuario': usuario.pk}, salt=SAL_ENLACE_GOOGLE)


@login_required
def vincular_google(request):
    """Desde Mi perfil: la persona ya entro con su contraseña y quiere poder entrar tambien con Google."""
    if request.method != 'POST':
        return redirect('perfil')
    perfil = obtener_o_crear_perfil(request.user)
    if perfil.google_sub:
        messages.info(request, "Tu cuenta ya está vinculada con Google.")
        return redirect('perfil')
    request.session['vincular_google'] = {'usuario': request.user.pk, 'correo': ''}
    return redirect(f"{reverse('login_google')}?rol={perfil.rol}")


def enlace_google(request, codigo):
    """Enlace que genera el administrador con `manage.py enlace_google` para cuentas sin contraseña."""
    try:
        datos = signing.loads(codigo, salt=SAL_ENLACE_GOOGLE, max_age=HORAS_ENLACE_GOOGLE * 3600)
    except signing.BadSignature:
        messages.error(request, "El enlace para vincular Google no es válido o ya venció. Pide uno nuevo.")
        return redirect('login')
    usuario = User.objects.filter(pk=datos.get('usuario'), is_active=True).first()
    if usuario is None or not usuario.email:
        messages.error(request, "El enlace para vincular Google no es válido.")
        return redirect('login')
    perfil = obtener_o_crear_perfil(usuario)
    request.session['vincular_google'] = {'usuario': usuario.pk, 'correo': usuario.email}
    return redirect(f"{reverse('login_google')}?rol={perfil.rol}")


def completar_vinculo_google(request, vinculo, google_sub, email_google):
    """Guarda el identificador de Google en la cuenta que pidio vincularse y entra con ella."""
    usuario = User.objects.filter(pk=vinculo.get('usuario'), is_active=True).first()
    correo_esperado = (vinculo.get('correo') or '').strip().lower()
    if usuario is None:
        messages.error(request, "No encontramos la cuenta que querías vincular.")
        return redirect('login')
    if correo_esperado:
        # Enlace del administrador: la cuenta de Google debe tener el mismo correo de la cuenta
        if correo_esperado != email_google:
            messages.error(request, f"Ese enlace es para {usuario.email}. Elige esa cuenta en la ventana de Google.")
            return redirect('login')
    elif request.user.pk != usuario.pk:
        # Desde Mi perfil: solo la misma persona que inicio la vinculacion
        messages.error(request, "Inicia sesión otra vez para vincular tu cuenta de Google.")
        return redirect('login')

    with transaction.atomic():
        perfil = PerfilUsuario.objects.select_for_update().get(pk=obtener_o_crear_perfil(usuario).pk)
        if perfil.es_demo and not settings.DATOS_DEMO_AUTOMATICOS:
            messages.error(request, "Las cuentas de demostración no se pueden vincular con Google.")
            return redirect('login')
        if PerfilUsuario.objects.filter(google_sub=google_sub).exclude(pk=perfil.pk).exists():
            messages.error(request, "Esa cuenta de Google ya está vinculada a otra cuenta de MercOfertas.")
            return redirect('perfil' if request.user.is_authenticated else 'login')
        if perfil.google_sub and perfil.google_sub != google_sub:
            messages.error(request, "Tu cuenta ya está vinculada con otra cuenta de Google.")
            return redirect('perfil' if request.user.is_authenticated else 'login')
        perfil.google_sub = google_sub
        perfil.save(update_fields=['google_sub'])

    if request.user.pk != usuario.pk:
        login(request, usuario)
    messages.success(request, f"Listo, tu cuenta quedó vinculada con Google ({email_google}). Desde ahora puedes entrar con ese botón.")
    if perfil.rol == 'PRODUCTOR':
        return redirect('panel_productor' if hasattr(usuario, 'puesto') else 'configurar_puesto')
    return redirect('ventas_por_oferta')


def logout_vista(request):
    if request.method == 'POST':
        logout(request)
        messages.info(request, "Has cerrado sesión correctamente.")
    return redirect('inicio')










@login_required
def eliminar_producto(request, producto_id):
    perfil = obtener_o_crear_perfil(request.user)
    if perfil.rol != 'PRODUCTOR':
        messages.error(request, "Acción no permitida para Compradores.")
        return redirect('panel_comprador')

    producto = get_object_or_404(Producto, id=producto_id, productor=request.user)
    if request.method == 'POST':
        nombre = producto.nombre
        producto.delete()
        messages.info(request, f"El producto '{nombre}' fue eliminado.")
    return redirect('panel_productor')


@login_required
def renovar_producto(request, producto_id):
    """Vuelve a publicar un producto por PUBLICACION_DIAS_VIGENCIA dias desde hoy."""
    producto = get_object_or_404(Producto, id=producto_id, productor=request.user)
    if request.method == 'POST':
        dias = settings.PUBLICACION_DIAS_VIGENCIA
        producto.fecha_vencimiento = timezone.now() + timedelta(days=dias)
        producto.save(update_fields=['fecha_vencimiento'])
        messages.success(request, f"'{producto.nombre}' quedó publicado {dias} días más.")
    return redirect('panel_productor')


@login_required
def pausar_producto(request, producto_id):
    """Pausa o vuelve a activar una publicacion sin borrarla."""
    producto = get_object_or_404(Producto, id=producto_id, productor=request.user)
    if request.method == 'POST':
        if producto.oferta_pendiente_pago:
            messages.warning(request, "Primero paga la comisión de la oferta para poder activarla.")
            return redirect('pagar_comision_oferta', producto_id=producto.id)
        producto.disponible = not producto.disponible
        producto.save(update_fields=['disponible'])
        estado = "activada" if producto.disponible else "pausada"
        messages.info(request, f"La publicación '{producto.nombre}' fue {estado}.")
    return redirect('panel_productor')


@login_required
@transaction.atomic
def cambiar_estado_pedido(request, pedido_id):
    pedido = get_object_or_404(Pedido, id=pedido_id)
    if request.method == 'POST':
        nuevo_estado = request.POST.get('estado')
        estados_validos = dict(Pedido.ESTADOS).keys()

        # Una misma cuenta puede vender en un pedido y comprar en otro
        es_vendedor = pedido.producto.productor == request.user
        es_comprador = pedido.comprador == request.user
        if (es_vendedor or es_comprador) and pedido.estado in ('PENDIENTE', 'CONFIRMADO') and nuevo_estado == 'CANCELADO':
            pedido.estado = 'CANCELADO'
            pedido.save(update_fields=['estado'])
            Producto.objects.filter(pk=pedido.producto_id).update(
                disponible=Case(When(stock=0, then=True), default=F('disponible')),
                stock=F('stock') + pedido.cantidad,
            )
            destinatario = pedido.comprador if es_vendedor else pedido.producto.productor
            enlace = reverse('mis_pedidos' if es_vendedor else 'panel_productor')
            Notificacion.avisar(destinatario, f"Se canceló el pedido #{pedido.id}.", enlace, 'bi-x-octagon')
            messages.info(request, f"El pedido #{pedido.id} fue cancelado y el stock fue repuesto.")
            return redirect('panel_productor' if es_vendedor else 'mis_pedidos')

        if es_vendedor and pedido.estado not in ('CANCELADO', 'ENTREGADO') and nuevo_estado in estados_validos and nuevo_estado != 'CANCELADO':
            pedido.estado = nuevo_estado
            pedido.save()
            Notificacion.avisar(pedido.comprador, f"Tu pedido #{pedido.id} de {pedido.producto.nombre} ahora está: {pedido.get_estado_display()}.",
                                reverse('mis_pedidos'), 'bi-truck')
            messages.success(request, f"Estado del pedido #{pedido.id} actualizado a '{pedido.get_estado_display()}'.")
            return redirect('panel_productor')

    return redirect('inicio')


@login_required
def mis_pedidos(request):
    compras = Pedido.objects.filter(comprador=request.user).select_related('producto', 'producto__productor')
    total_gastado = sum(c.total for c in compras if c.estado != 'CANCELADO')
    return render(request, 'mis_pedidos.html', {
        'compras': compras,
        'total_gastado': total_gastado,
    })


@login_required
def perfil_vista(request):
    perfil = obtener_o_crear_perfil(request.user)
    if request.method == 'POST':
        form = PerfilForm(request.POST, instance=perfil)
        if form.is_valid():
            request.user.first_name = form.cleaned_data['first_name']
            request.user.last_name = form.cleaned_data['last_name']
            request.user.email = form.cleaned_data['email']
            request.user.save()
            form.save()
            messages.success(request, "Tus datos de perfil fueron actualizados correctamente.")
            return redirect('perfil')
    else:
        form = PerfilForm(instance=perfil, initial={
            'first_name': request.user.first_name,
            'last_name': request.user.last_name,
            'email': request.user.email,
        })

    return render(request, 'perfil.html', {
        'form': form, 'perfil': perfil,
        'google_configurado': bool((os.environ.get('GOOGLE_CLIENT_ID') or settings.GOOGLE_CLIENT_ID).strip()),
    })


@login_required
@limitar('eliminar_cuenta', 5, 3600, por='usuario')
def eliminar_cuenta(request):
    """Derecho de cancelacion (Ley 29733): la persona borra su cuenta y todos sus datos.
    Se pide la contraseña (o escribir ELIMINAR si entra con Google) para que nadie lo haga por error."""
    usuario = request.user
    if usuario.is_staff or usuario.is_superuser:
        messages.error(request, "Las cuentas del equipo no se pueden borrar desde aquí.")
        return redirect('perfil')
    con_clave = usuario.has_usable_password()
    error = ''
    if request.method == 'POST':
        if con_clave:
            confirmado = usuario.check_password(request.POST.get('password', ''))
            error = "La contraseña no es correcta."
        else:
            confirmado = request.POST.get('confirmacion', '').strip().upper() == 'ELIMINAR'
            error = "Escribe ELIMINAR para confirmar."
        if confirmado:
            with transaction.atomic():
                logout(request)
                usuario.delete()
            messages.success(request, "Tu cuenta y tus datos fueron eliminados. Gracias por usar MercOfertas.")
            return redirect('inicio')
    return render(request, 'eliminar_cuenta.html', {'con_clave': con_clave, 'error': error if request.method == 'POST' else ''})


# ---------------------------------------------------------------------------
# Fotos extra, favoritos, notificaciones y chat comprador - vendedor
# ---------------------------------------------------------------------------

MAXIMO_FOTOS_EXTRA = 4
TAMANO_MAXIMO_FOTO = 5 * 1024 * 1024


def soles(monto):
    return f"{monto:.2f}".replace('.', ',')




@login_required
def alternar_favorito(request, producto_id):
    if request.method != 'POST':
        return redirect('detalle_producto', producto_id=producto_id)
    producto = get_object_or_404(Producto, id=producto_id)
    if producto.productor_id == request.user.id:
        return redirect('detalle_producto', producto_id=producto.id)
    favorito, creado = Favorito.objects.get_or_create(usuario=request.user, producto=producto)
    if not creado:
        favorito.delete()
    mensaje = "Guardado en tus favoritos" if creado else "Quitado de tus favoritos"
    if request.headers.get('X-Rapido') == '1':
        return JsonResponse({'ok': True, 'favorito': creado, 'mensaje': mensaje})
    messages.success(request, mensaje)
    siguiente = request.POST.get('next', '')
    if url_has_allowed_host_and_scheme(siguiente, allowed_hosts={request.get_host()}):
        return redirect(siguiente)
    return redirect('detalle_producto', producto_id=producto.id)


@login_required
def mis_favoritos(request):
    favoritos = Favorito.objects.filter(usuario=request.user).select_related('producto', 'producto__categoria', 'producto__productor')
    return render(request, 'favoritos.html', {'favoritos': favoritos})


@login_required
def notificaciones(request):
    lista = list(Notificacion.objects.filter(usuario=request.user)[:50])
    Notificacion.objects.filter(usuario=request.user, leida=False).update(leida=True)
    return render(request, 'notificaciones.html', {'notificaciones': lista})


@login_required
def abrir_notificacion(request, notificacion_id):
    aviso = get_object_or_404(Notificacion, id=notificacion_id, usuario=request.user)
    aviso.leida = True
    aviso.save(update_fields=['leida'])
    if aviso.enlace and url_has_allowed_host_and_scheme(aviso.enlace, allowed_hosts={request.get_host()}):
        return redirect(aviso.enlace)
    return redirect('notificaciones')


def conversaciones_de(usuario):
    return Conversacion.objects.filter(Q(comprador=usuario) | Q(vendedor=usuario)).select_related(
        'producto', 'comprador', 'vendedor'
    ).annotate(
        sin_leer=Count('mensajes', filter=Q(mensajes__leido=False) & ~Q(mensajes__autor=usuario))
    )


@login_required
@limitar('chat', 20, 60 * 60, por='usuario')
def iniciar_chat(request, producto_id):
    """El comprador abre (o retoma) la conversacion con el vendedor de un producto."""
    producto = get_object_or_404(Producto, id=producto_id)
    if producto.productor == request.user:
        messages.info(request, "Este producto es tuyo: los compradores te escribirán desde aquí.")
        return redirect('mensajes')
    conversacion, _ = Conversacion.objects.get_or_create(
        producto=producto, comprador=request.user, defaults={'vendedor': producto.productor}
    )
    texto = request.POST.get('texto', '').strip() if request.method == 'POST' else ''
    if texto:
        registrar_mensaje(request, conversacion, texto)
    return redirect('conversacion', conversacion_id=conversacion.id)


def registrar_mensaje(request, conversacion, texto):
    mensaje = Mensaje.objects.create(conversacion=conversacion, autor=request.user, texto=texto[:1000])
    conversacion.actualizada = mensaje.fecha
    conversacion.save(update_fields=['actualizada'])
    destinatario = conversacion.otro(request.user)
    enlace = reverse('conversacion', args=[conversacion.id])
    # Un solo aviso por chat mientras no lo lea, para no llenar la campana
    if not Notificacion.objects.filter(usuario=destinatario, enlace=enlace, leida=False).exists():
        Notificacion.avisar(
            destinatario,
            f"Nuevo mensaje de {request.user.get_full_name() or request.user.username} sobre {conversacion.producto.nombre}",
            enlace, 'bi-chat-dots',
        )
    return mensaje


@login_required
def mensajes(request, conversacion_id=None):
    """Bandeja de chats: lista a la izquierda y la conversacion abierta a la derecha."""
    lista = list(conversaciones_de(request.user))
    for c in lista:
        c.otro_usuario = c.otro(request.user)
    actual = None
    mensajes_chat = []
    if conversacion_id is not None:
        actual = get_object_or_404(Conversacion.objects.select_related('producto', 'comprador', 'vendedor'), id=conversacion_id)
        if not actual.participa(request.user):
            return HttpResponseForbidden("No participas en esta conversación.")
        actual.mensajes.filter(leido=False).exclude(autor=request.user).update(leido=True)
        Notificacion.objects.filter(usuario=request.user, enlace=reverse('conversacion', args=[actual.id])).update(leida=True)
        mensajes_chat = actual.mensajes.select_related('autor')
    return render(request, 'mensajes.html', {
        'conversaciones': lista,
        'actual': actual,
        'mensajes_chat': mensajes_chat,
        'otro': actual.otro(request.user) if actual else None,
        'es_comprador_chat': actual is not None and actual.comprador_id == request.user.id,
        'solicitudes_chat': OfertaNegociacion.objects.filter(producto=actual.producto, comprador=actual.comprador)[:3] if actual else [],
    })


@login_required
@limitar('mensaje', 40, 10 * 60, por='usuario')
def enviar_mensaje(request, conversacion_id):
    conversacion = get_object_or_404(Conversacion, id=conversacion_id)
    if not conversacion.participa(request.user):
        return HttpResponseForbidden("No participas en esta conversación.")
    texto = request.POST.get('texto', '').strip() if request.method == 'POST' else ''
    if texto:
        registrar_mensaje(request, conversacion, texto)
    if request.headers.get('HX-Request'):
        return mensajes_nuevos(request, conversacion_id)
    return redirect('conversacion', conversacion_id=conversacion.id)


@login_required
def mensajes_nuevos(request, conversacion_id):
    """Devuelve solo los mensajes posteriores al ultimo que ya se ve (lo pide HTMX cada 3 segundos)."""
    conversacion = get_object_or_404(Conversacion, id=conversacion_id)
    if not conversacion.participa(request.user):
        return HttpResponseForbidden("No participas en esta conversación.")
    try:
        despues = int(request.GET.get('despues') or request.POST.get('despues') or 0)
    except ValueError:
        despues = 0
    nuevos = list(conversacion.mensajes.filter(id__gt=despues).select_related('autor'))
    # Quien tiene el chat abierto ya ve todo lo que le escribieron
    conversacion.mensajes.filter(leido=False).exclude(autor=request.user).update(leido=True)
    return render(request, 'includes/mensajes_chat.html', {'mensajes_chat': nuevos, 'actual': conversacion})


@login_required
def solicitud_desde_chat(request, conversacion_id):
    """Convierte lo conversado en una solicitud de compra formal (cantidad y precio)."""
    conversacion = get_object_or_404(Conversacion.objects.select_related('producto'), id=conversacion_id)
    if request.method != 'POST' or conversacion.comprador != request.user:
        return redirect('conversacion', conversacion_id=conversacion.id)
    producto = conversacion.producto
    if not producto.esta_publicado():
        messages.error(request, "Esta publicación ya no está disponible.")
        return redirect('conversacion', conversacion_id=conversacion.id)
    form = OfertaNegociacionForm(request.POST)
    if not form.is_valid():
        messages.error(request, "Revisa la cantidad y el precio de la solicitud.")
        return redirect('conversacion', conversacion_id=conversacion.id)
    solicitud = form.save(commit=False)
    solicitud.producto = producto
    solicitud.comprador = request.user
    solicitud.save()
    registrar_mensaje(
        request, conversacion,
        f"📋 Envié una solicitud de compra: {solicitud.cantidad} {producto.nombre_unidad_stock()} a S/ {soles(solicitud.precio_unitario_ofrecido)} c/u "
        f"(total S/ {soles(solicitud.total_ofrecido())}).",
    )
    Notificacion.avisar(producto.productor, f"{request.user.username} te envió una solicitud de compra por {producto.nombre}.",
                        reverse('ventas_por_oferta'), 'bi-cash-coin')
    messages.success(request, "Solicitud enviada. El vendedor la verá en su sección de Ofertas.")
    return redirect('conversacion', conversacion_id=conversacion.id)


# ---------------- Verificacion de vendedores ----------------

@login_required
def verificacion_vendedor(request):
    """Formulario corto para comprobar que el vendedor de verdad atiende el puesto que marco en el mapa."""
    perfil = obtener_o_crear_perfil(request.user)
    if perfil.rol != 'PRODUCTOR':
        messages.warning(request, "La verificación es solo para cuentas de vendedor.")
        return redirect('inicio')
    puesto = Puesto.objects.filter(vendedor=request.user).first()
    if not puesto:
        messages.info(request, "Primero marca en el mapa dónde está tu puesto. Después lo verificamos.")
        return redirect('configurar_puesto')
    verificacion = VerificacionVendedor.objects.filter(usuario=request.user).first()
    editar = request.GET.get('editar') == '1' or perfil.estado_verificacion in ('SIN_ENVIAR', 'RECHAZADO')
    if perfil.estado_verificacion == 'VERIFICADO':
        editar = False

    if request.method == 'POST' and editar:
        form = VerificacionVendedorForm(request.POST, request.FILES, instance=verificacion, puesto=puesto)
        if form.is_valid():
            verificacion = form.save(commit=False)
            verificacion.usuario = request.user
            verificacion.tipo = 'ORGANIZACION' if verificacion.ruc.startswith('20') else 'PERSONA'
            verificacion.distrito = f"{puesto.nombre} · {puesto.titulo_puesto()}"[:120]
            # Cada nuevo envio se revisa desde cero
            for campo in ('revisado_identidad', 'revisado_constancia', 'revisado_organizacion', 'revisado_puesto', 'revisado_organico'):
                setattr(verificacion, campo, False)
            verificacion.motivo_rechazo = ''
            verificacion.save()
            perfil.estado_verificacion = 'PENDIENTE'
            if not perfil.ruc_dni:
                perfil.ruc_dni = verificacion.ruc or verificacion.dni
            if not perfil.telefono:
                perfil.telefono = verificacion.celular
            perfil.save()
            enlace = reverse('admin:mercado_verificacionvendedor_change', args=[verificacion.id])
            for admin_usuario in User.objects.filter(is_staff=True, is_active=True):
                Notificacion.avisar(admin_usuario, f"Nuevo puesto por verificar: {puesto.nombre} ({request.user.get_full_name() or request.user.username})", enlace, 'bi-patch-check')
            messages.success(request, "¡Listo! Recibimos tus datos. Te avisaremos cuando tu puesto esté verificado (normalmente en 1 o 2 días hábiles).")
            return redirect('verificacion_vendedor')
    else:
        form = VerificacionVendedorForm(instance=verificacion, puesto=puesto, initial=None if verificacion else {
            'celular': perfil.telefono[-9:] if perfil.telefono else '',
            'dni': perfil.ruc_dni if len(perfil.ruc_dni or '') == 8 else '',
            'ruc': perfil.ruc_dni if len(perfil.ruc_dni or '') == 11 else '',
        })

    return render(request, 'verificacion_vendedor.html', {
        'perfil': perfil,
        'puesto': puesto,
        'verificacion': verificacion,
        'form': form,
        'editar': editar,
        'verificacion_obligatoria': settings.VERIFICACION_OBLIGATORIA,
    })


CAMPOS_ARCHIVO_VERIFICACION = ('foto_documento', 'foto_en_puesto', 'constancia_puesto', 'documento_organizacion', 'certificado_organico')


@login_required
def archivo_verificacion(request, verificacion_id, campo):
    """Entrega un documento privado solo al personal administrador (nunca es publico)."""
    if (not request.user.is_staff
            or not request.user.has_perm('mercado.view_verificacionvendedor')
            or campo not in CAMPOS_ARCHIVO_VERIFICACION):
        raise Http404()
    verificacion = get_object_or_404(VerificacionVendedor, id=verificacion_id)
    archivo = getattr(verificacion, campo)
    if not archivo:
        raise Http404()
    try:
        respuesta = FileResponse(archivo.open('rb'), as_attachment=True)
    except FileNotFoundError as exc:
        raise Http404() from exc
    respuesta['X-Content-Type-Options'] = 'nosniff'
    respuesta['Cache-Control'] = 'private, no-store'
    return respuesta
