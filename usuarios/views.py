from datetime import timedelta

from django.contrib import messages
from django.shortcuts import redirect, render, get_object_or_404
from django.contrib.auth import login, logout
from django.contrib.auth.decorators import login_required
from django.core.cache import cache
from django.core.paginator import Paginator
from django.utils import timezone
from django.views.decorators.cache import never_cache
from citas.forms import BloqueoHorarioForm, HORAS_ATENCION, rango_del_dia, MascotaForm, TipoConsultaForm, cancelar_citas_vencidas
from citas.models import BloqueoHorario, FichaMedica, Mascota, SolicitudCita, TipoConsulta
from citas.recordatorios import enviar_recordatorios
from inventario.models import Movimiento
from .forms import ConfiguracionForm, CrearUsuarioForm, EditarUsuarioForm, LoginForm, RegisterForm
from .models import Persona


#ROLES Y PERMISOS-------------------------------------------------------------------------------------
def es_personal_clinica(usuario):
    if usuario.rol == 'veterinaria' or usuario.rol == 'secretaria':
        return True
    return False


def es_veterinaria(usuario):
    return usuario.rol == 'veterinaria'

def es_tecnico(usuario):
    return usuario.rol == 'tecnico'

def es_equipo_clinico(usuario):
    if es_personal_clinica(usuario) or es_tecnico(usuario):
        return True
    return False

MESES_ABREVIADOS = [
    'ene', 'feb', 'mar', 'abr', 'may', 'jun',
    'jul', 'ago', 'sep', 'oct', 'nov', 'dic',
]

# despues de 5 intentos el correo queda bloqueado 15 minutos
MAXIMO_INTENTOS = 5
MINUTOS_BLOQUEO = 15


def redirigir_segun_rol(usuario):
    if es_personal_clinica(usuario):
        return redirect('inicio_doctora')
    
    if es_tecnico(usuario):
        return redirect('agenda_doctora')
    return redirect('dashboard')


#REGISTRO Y LOGIN-------------------------------------------------------------------------------------
@never_cache
def registro_view(request):
    if request.user.is_authenticated:
        return redirigir_segun_rol(request.user)

    if request.method == 'POST':
        form = RegisterForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Cuenta creada correctamente. Ya puedes iniciar sesión.')
            return redirect('login')
    else:
        form = RegisterForm()
    return render(request, 'usuarios/registro_form.html', {'form': form})


@never_cache
def login_view(request):
    if request.user.is_authenticated:
        return redirigir_segun_rol(request.user)
    if request.method == 'POST':
        correo = request.POST.get('username', '').strip().lower()

        clave_intentos = f'intentos_login_{correo}'
        intentos = cache.get(clave_intentos, 0)

        if intentos >= MAXIMO_INTENTOS:
            messages.error(request, f'Demasiados intentos. Espera {MINUTOS_BLOQUEO} minutos.')
            return render(request, 'usuarios/login_form.html', {'form': LoginForm()})

        form = LoginForm(request, data=request.POST)
        if form.is_valid():
            # si entra bien se borra el contador
            cache.delete(clave_intentos)
            usuario = form.get_user()
            login(request, usuario)
            messages.success(request, f'Bienvenido, {usuario.first_name} {usuario.last_name}.')
            return redirigir_segun_rol(usuario)

        cache.set(clave_intentos, intentos + 1, MINUTOS_BLOQUEO * 60)

        clave = request.POST.get('password', '')
        usuario_bloqueado = Persona.objects.filter(email__iexact=correo, is_active=False).first()
        if usuario_bloqueado and usuario_bloqueado.check_password(clave):
            messages.error(request, 'Tu cuenta fue bloqueada. Comunícate con la veterinaria.')
        else:
            messages.error(request, 'Correo electrónico o contraseña incorrectos.')
    else:
        form = LoginForm()
    return render(request, 'usuarios/login_form.html', {'form': form})


def logout_view(request):
    logout(request)
    messages.success(request, 'Sesión cerrada correctamente.')
    return redirect('home')


def sin_acceso_view(request):
    return render(request, 'usuarios/autorizacion/error.html')


#CLIENTE----------------------------------------------------------------------------------------------
@never_cache
@login_required(login_url='sin_acceso')
def dashboard_usuario(request):
    if es_equipo_clinico(request.user):
        return redirigir_segun_rol(request.user)
    ahora = timezone.now()
    mascotas = request.user.mascotas.filter(activa=True)

    mascotas_info = []
    for mascota in mascotas:
        citas_mascota = request.user.citas_solicitadas.filter(mascota=mascota, fecha_hora__gte=ahora)
        citas_mascota = citas_mascota.exclude(estado__iexact='cancelada').order_by('fecha_hora')
        mascotas_info.append({
            'mascota': mascota,
            'proxima': citas_mascota.first(),
        })

    proximas_citas = request.user.citas_solicitadas.filter(fecha_hora__gte=ahora)
    proximas_citas = proximas_citas.exclude(estado__iexact='cancelada')
    proximas_citas = proximas_citas.order_by('fecha_hora')
    proxima_cita = proximas_citas.first()

    citas_del_anio = request.user.citas_solicitadas.filter(fecha_hora__year=ahora.year, fecha_hora__lt=ahora)
    citas_del_anio = citas_del_anio.exclude(estado__iexact='cancelada')
    citas_anio = citas_del_anio.count()

    context = {
        'mascotas': mascotas,
        'mascotas_info': mascotas_info,
        'proxima_cita': proxima_cita,
        'citas_anio': citas_anio,
    }
    return render(request, 'usuarios/cliente/dashboard.html', context)


@never_cache
@login_required(login_url='sin_acceso')
def historial_citas(request):
    if es_equipo_clinico(request.user):
        return redirigir_segun_rol(request.user)
    cancelar_citas_vencidas()
    anio_actual = timezone.now().year
    citas = request.user.citas_solicitadas.select_related('mascota')
    citas = citas.order_by('-fecha_hora')

    periodo = request.GET.get('periodo', 'este_ano')
    mascota_sel = request.GET.get('mascota', '')
    estado_sel = request.GET.get('estado', '')

    if periodo == 'este_ano':
        citas = citas.filter(fecha_hora__year=anio_actual)
    elif periodo == 'ano_pasado':
        citas = citas.filter(fecha_hora__year=anio_actual - 1)

    if mascota_sel.isdigit():
        citas = citas.filter(mascota_id=mascota_sel)
    if estado_sel:
        citas = citas.filter(estado=estado_sel)

    estados = SolicitudCita.ESTADOS

    paginador = Paginator(citas, 5)
    numero_pagina = request.GET.get('page')
    page_obj = paginador.get_page(numero_pagina)

    context = {
        'page_obj': page_obj,
        'mascotas': request.user.mascotas.all(),
        'estados': estados,
        'periodo': periodo,
        'mascota_sel': mascota_sel,
        'estado_sel': estado_sel,
    }
    return render(request, 'usuarios/cliente/historial_citas_list.html', context)


@login_required(login_url='sin_acceso')
def configuracion(request):
    if es_equipo_clinico(request.user):
        return redirigir_segun_rol(request.user)
    if request.method == "POST":
        form = ConfiguracionForm(request.POST, request.FILES, instance=request.user)
        if form.is_valid():
            form.save()
            messages.success(request, "Tus cambios se guardaron correctamente.")
            return redirect("dashboard")
        messages.error(request, "Revisa los campos marcados en rojo.")
    else:
        form = ConfiguracionForm(instance=request.user)

    return render(request, "usuarios/cliente/configuracion.html", {"form": form})

#MASCOTA---------------------------------------------------------------------------------------------
@login_required(login_url='sin_acceso')
def ficha_mascota(request, mascota_id):
    if es_equipo_clinico(request.user):
        return redirigir_segun_rol(request.user)
    mascota = get_object_or_404(Mascota, id=mascota_id, dueno=request.user, activa=True)
    historial = FichaMedica.objects.filter(mascota=mascota)
    historial = historial.order_by('-fecha_atencion')
    context = {
        'mascota': mascota,
        'historial': historial,
    }
    return render(request, 'usuarios/cliente/ficha_mascota.html', context)


@login_required(login_url='sin_acceso')
def editar_mascota(request, mascota_id):
    if es_equipo_clinico(request.user):
        return redirigir_segun_rol(request.user)
    mascota = get_object_or_404(Mascota, id=mascota_id, dueno=request.user, activa=True)
    if request.method == 'POST':
        form = MascotaForm(request.POST, request.FILES, instance=mascota)
        if form.is_valid():
            form.save()
            messages.success(request, f'{mascota.nombre} fue actualizada correctamente.')
            return redirect('dashboard')
    else:
        form = MascotaForm(instance=mascota)
    return render(request, 'citas/agregar_mascota_form.html', {'form': form, 'mascota': mascota})


@login_required(login_url='sin_acceso')
def eliminar_mascota(request, mascota_id):
    if es_equipo_clinico(request.user):
        return redirigir_segun_rol(request.user)
    mascota = get_object_or_404(Mascota, id=mascota_id, dueno=request.user, activa=True)
    if request.method == 'POST':
        pendiente = mascota.citas.filter(estado='Pendiente').exists()
        confirmada = mascota.citas.filter(estado='Confirmada').exists()
        if pendiente or confirmada:
            messages.error(request, f'{mascota.nombre} tiene una cita agendada.')
            return redirect('dashboard')
        mascota.activa = False
        mascota.save()
        messages.success(request, f'{mascota.nombre} fue eliminada correctamente.')
    return redirect('dashboard')


#DOCTORA----------------------------------------------------------------------------------------------
@never_cache
@login_required(login_url='sin_acceso')
def inicio_doctora(request):
    if not es_personal_clinica(request.user):
        return redirect('sin_acceso')

    enviar_recordatorios()

    hoy = timezone.localdate()

    # citas de hoy sin las canceladas ordenadas por hora
    rango_hoy = rango_del_dia(hoy)
    citas_hoy = SolicitudCita.objects.select_related('tipo_consulta').filter(fecha_hora__range=rango_hoy)
    citas_hoy = citas_hoy.exclude(estado__iexact='cancelada')
    citas_hoy = citas_hoy.order_by('fecha_hora')

    # marcamos cual cita ya paso y cual es la siguiente por venir para destacarla en la lista
    ahora = timezone.now()
    ya_eligio_la_siguiente = False
    siguiente_cita = None
    citas_hoy_info = []
    for cita in citas_hoy:
        ya_paso = cita.fecha_hora < ahora
        es_siguiente = False
        if not ya_paso and not ya_eligio_la_siguiente:
            es_siguiente = True
            ya_eligio_la_siguiente = True
            siguiente_cita = cita
        citas_hoy_info.append({
            'cita': cita,
            'ya_paso': ya_paso,
            'es_siguiente': es_siguiente,
        })

    # suma de lo pagado desde el dia 1 de este mes
    inicio_mes, fin_mes = rango_del_dia(hoy.replace(day=1))
    pagos_del_mes = SolicitudCita.objects.filter(estado_pago='Pagado', fecha_pago__gte=inicio_mes)

    ingresos_mes = 0
    for pago in pagos_del_mes:
        if pago.monto_pagado:
            ingresos_mes = ingresos_mes + pago.monto_pagado
    salidas_del_mes = Movimiento.objects.filter(tipo='Salida', ficha__isnull=False, fecha__gte=inicio_mes)
    for salida in salidas_del_mes:
        ingresos_mes = ingresos_mes + salida.cantidad * salida.precio_unitario

    # separa los miles con punto
    ingresos_mes = format(ingresos_mes, ',').replace(',', '.')

    hora = timezone.localtime(ahora).hour
    if hora < 12:
        saludo = 'Buenos días'
    elif hora < 20:
        saludo = 'Buenas tardes'
    else:
        saludo = 'Buenas noches'

    proxima_cita = SolicitudCita.objects.filter(fecha_hora__gte=ahora, estado_pago__in=['Pagado', 'En clinica']).exclude(estado='Cancelada').order_by('fecha_hora').first()

    proxima_otro_dia = False
    if proxima_cita:
        if timezone.localtime(proxima_cita.fecha_hora).date() != hoy:
            proxima_otro_dia = True

    mostrar_resumen = False
    if request.user.rol == 'veterinaria':
        mostrar_resumen = True
    if proxima_cita is None:
        mostrar_resumen = True
    if proxima_otro_dia:
        mostrar_resumen = True

    fichas_pendientes = SolicitudCita.objects.filter(fecha_hora__lt=ahora, estado_pago__in=['Pagado', 'En clinica'], ficha_medica__isnull=True)
    fichas_pendientes = fichas_pendientes.exclude(estado='Cancelada').exclude(estado='Ausente').count()

    citas_pagadas = SolicitudCita.objects.filter(estado_pago='Pagado').exclude(estado='Cancelada').exclude(estado='Ausente')

    perros = citas_pagadas.filter(especie_mascota='Canino').count()
    gatos = citas_pagadas.filter(especie_mascota='Felino').count()
    otros = citas_pagadas.count() - perros - gatos
    total_especies = perros + gatos + otros

    mayor = perros
    if gatos > mayor:
        mayor = gatos
    if otros > mayor:
        mayor = otros

    nombres = ['Caninos', 'Felinos', 'Otros']
    cantidades = [perros, gatos, otros]
    especies = []
    for i in range(3):
        ancho = 0
        if mayor > 0:
            ancho = cantidades[i] * 100 // mayor
        especies.append({
            'nombre': nombres[i],
            'cantidad': cantidades[i],
            'ancho': ancho,
            'es_mayor': cantidades[i] == mayor,
        })

    meses_grafico = []
    atenciones_por_mes = []
    for mes in range(1, 13):
        cantidad = 0
        for cita in citas_pagadas:
            fecha = timezone.localtime(cita.fecha_hora)
            if fecha.month == mes and fecha.year == hoy.year:
                cantidad = cantidad + 1

        meses_grafico.append(MESES_ABREVIADOS[mes - 1].capitalize())
        atenciones_por_mes.append(cantidad)

    context = {
        'citas_hoy': citas_hoy,
        'citas_hoy_info': citas_hoy_info,
        'ingresos_mes': ingresos_mes,
        'hoy': hoy,
        'saludo': saludo,
        'siguiente_cita': siguiente_cita,
        'proxima_cita': proxima_cita,
        'proxima_otro_dia': proxima_otro_dia,
        'mostrar_resumen': mostrar_resumen,
        'fichas_pendientes': fichas_pendientes,
        'especies': especies,
        'total_especies': total_especies,
        'meses_grafico': meses_grafico,
        'atenciones_por_mes': atenciones_por_mes,
    }
    return render(request, 'usuarios/doctora/inicio.html', context)

@never_cache
@login_required(login_url='sin_acceso')
def agenda_doctora(request):
    if not es_personal_clinica(request.user) and not es_tecnico(request.user):
        return redirect('sin_acceso')

    enviar_recordatorios()

    try:
        semanas = int(request.GET.get('semana', 0))
    except ValueError:
        semanas = 0
    hoy = timezone.localdate()
    lunes_actual = hoy - timedelta(days=hoy.weekday())
    lunes_semana = lunes_actual + timedelta(weeks=semanas)

    dias_semana = []
    for i in range(6):
        dias_semana.append(lunes_semana + timedelta(days=i))

    horas = []
    for opcion in HORAS_ATENCION:
        hora = opcion[0]
        if hora:
            horas.append(hora)

    primer_dia_semana = dias_semana[0]
    ultimo_dia_semana = dias_semana[5]
    inicio_semana = rango_del_dia(primer_dia_semana)[0]
    fin_semana = rango_del_dia(ultimo_dia_semana)[1]
    rango_semana = (inicio_semana, fin_semana)

    citas_semana = SolicitudCita.objects.select_related('tipo_consulta').filter(fecha_hora__range=rango_semana)
    citas_semana = citas_semana.exclude(estado__iexact='cancelada')

    citas_por_dia_hora = {}
    for cita in citas_semana:
        hora_local = timezone.localtime(cita.fecha_hora)
        hora_texto = hora_local.strftime('%H:%M')
        clave = (hora_local.date(), hora_texto)
        citas_por_dia_hora[clave] = cita

    bloqueos_semana = BloqueoHorario.objects.select_related('cita').filter(fecha__range=(primer_dia_semana, ultimo_dia_semana))

    bloqueos_por_dia_hora = {}
    for bloqueo in bloqueos_semana:
        for hora in horas:
            if hora >= bloqueo.hora_inicio and hora < bloqueo.hora_fin:
                bloqueos_por_dia_hora[(bloqueo.fecha, hora)] = bloqueo

    dias_semana_info = []
    for dia in dias_semana:
        if dia == hoy:
            es_hoy = True
        else:
            es_hoy = False
        dias_semana_info.append({
            'fecha': dia,
            'es_hoy': es_hoy,
        })

    filas = []
    for hora in horas:
        celdas = []
        for dia in dias_semana:
            celdas.append({
                'cita': citas_por_dia_hora.get((dia, hora)),
                'bloqueo': bloqueos_por_dia_hora.get((dia, hora)),
            })

        filas.append({
            'hora': hora,
            'celdas': celdas,
        })

    mes_inicio = MESES_ABREVIADOS[primer_dia_semana.month - 1]
    mes_fin = MESES_ABREVIADOS[ultimo_dia_semana.month - 1]
    if primer_dia_semana.month == ultimo_dia_semana.month:
        subtitulo_semana = f'{primer_dia_semana.day} al {ultimo_dia_semana.day} {mes_fin} {ultimo_dia_semana.year}'
    else:
        subtitulo_semana = f'{primer_dia_semana.day} {mes_inicio} - {ultimo_dia_semana.day} {mes_fin} {ultimo_dia_semana.year}'

    if semanas == 0:
        es_semana_actual = True
    else:
        es_semana_actual = False

    context = {
        'dias_semana': dias_semana_info,
        'filas': filas,
        'total_citas': len(citas_por_dia_hora),
        'subtitulo_semana': subtitulo_semana,
        'es_semana_actual': es_semana_actual,
        'semana_anterior': semanas - 1,
        'semana_siguiente': semanas + 1,
    }
    return render(request, 'usuarios/doctora/agenda.html', context)

#TIPOS DE CONSULTA------------------------------------------------------------------------------------
@never_cache
@login_required(login_url='sin_acceso')
def tipos_servicios(request):
    if not es_personal_clinica(request.user):
        return redirect('sin_acceso')

    tipos_consulta = TipoConsulta.objects.all()
    return render(request, 'usuarios/doctora/tipos_servicios.html', {'tipos_consulta': tipos_consulta})


@login_required(login_url='sin_acceso')
def crear_tipo_consulta(request):
    if not es_personal_clinica(request.user):
        return redirect('sin_acceso')

    if request.method == 'POST':
        form = TipoConsultaForm(request.POST)
        if form.is_valid():
            tipo = form.save()
            messages.success(request, f'{tipo.nombre} fue agregado correctamente.')
            return redirect('tipos_servicios')
    else:
        form = TipoConsultaForm()
    return render(request, 'usuarios/doctora/crear_tipo_consulta.html', {'form': form})

@login_required(login_url='sin_acceso')
def editar_tipo_consulta(request, tipo_id):
    if not es_personal_clinica(request.user):
        return redirect('sin_acceso')

    tipo = get_object_or_404(TipoConsulta, id=tipo_id)
    if request.method == 'POST':
        form = TipoConsultaForm(request.POST, instance=tipo)
        if form.is_valid():
            form.save()
            messages.success(request, f'{tipo.nombre} fue actualizado correctamente.')
            return redirect('tipos_servicios')
    else:
        form = TipoConsultaForm(instance=tipo)
    return render(request, 'usuarios/doctora/editar_tipo_consulta.html', {'form': form, 'tipo': tipo})


@login_required(login_url='sin_acceso')
def ocultar_tipo_consulta(request, tipo_id):
    if not es_personal_clinica(request.user):
        return redirect('sin_acceso')
    tipo = get_object_or_404(TipoConsulta, id=tipo_id)
    if request.method == 'POST':
        if tipo.activo:
            tipo.activo = False
            messages.success(request, f'{tipo.nombre} fue ocultado y ya no se puede agendar.')
        else:
            tipo.activo = True
            messages.success(request, f'{tipo.nombre} se puede agendar de nuevo.')
        tipo.save()
    return redirect('tipos_servicios')

#BLOQUEOS DE HORARIO ----------------------------------------------------------------------------------
@never_cache
@login_required(login_url='sin_acceso')
def bloqueos_doctora(request):
    if not es_personal_clinica(request.user):
        return redirect('sin_acceso')

    if request.method == 'POST':
        form = BloqueoHorarioForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, 'Horario bloqueado correctamente.')
            return redirect('bloqueos_doctora')
        messages.error(request, 'Revisa los campos marcados en rojo.')
    else:
        form = BloqueoHorarioForm()

    hoy = timezone.localdate()
    form.fields['fecha'].widget.attrs['min'] = hoy.isoformat()

    bloqueos = BloqueoHorario.objects.filter(fecha__gte=hoy)
    bloqueos = bloqueos.order_by('fecha', 'hora_inicio')

    context = {
        'form': form,
        'bloqueos': bloqueos,
    }
    return render(request, 'usuarios/doctora/bloqueos.html', context)


@login_required(login_url='sin_acceso')
def eliminar_bloqueo(request, bloqueo_id):
    if not es_personal_clinica(request.user):
        return redirect('sin_acceso')

    bloqueo = get_object_or_404(BloqueoHorario, id=bloqueo_id)
    if request.method == 'POST':
        bloqueo.delete()
        messages.success(request, 'Bloqueo eliminado correctamente.')
    return redirect('bloqueos_doctora')


#USUARIOS---------------------------------------------------------------------------------------------
@never_cache
@login_required(login_url='sin_acceso')
def usuarios_list(request):
    if not es_veterinaria(request.user):
        return redirect('sin_acceso')

    buscar = request.GET.get('buscar', '')
    usuarios = Persona.objects.order_by('rol', 'first_name')
    if buscar:
        por_nombre = usuarios.filter(first_name__icontains=buscar)
        por_apellido = usuarios.filter(last_name__icontains=buscar)
        por_correo = usuarios.filter(email__icontains=buscar)
        por_rut = usuarios.filter(rut__icontains=buscar)
        # el | junta los resultados de las 4 busquedas en una sola lista
        usuarios = por_nombre | por_apellido | por_correo | por_rut

    paginador = Paginator(usuarios, 10)
    page_obj = paginador.get_page(request.GET.get('page'))
    context = {'usuarios': page_obj,'page_obj': page_obj,'buscar': buscar, 'sugerencias': Persona.objects.order_by('first_name', 'last_name')}
    return render(request, 'usuarios/doctora/usuarios_list.html', context)

@never_cache
@login_required(login_url='sin_acceso')
def crear_usuario(request):
    if not es_veterinaria(request.user):
        return redirect('sin_acceso')
    if request.method == 'POST':
        form = CrearUsuarioForm(request.POST)
        if form.is_valid():
            usuario = form.save()
            messages.success(request, f'Usuario {usuario.email} creado correctamente.')
            return redirect('usuarios_list')
        messages.error(request, 'Revisa los campos marcados en rojo.')
    else:
        form = CrearUsuarioForm()
    context = {
        'form': form,
        'titulo': 'Crear usuario',
        'texto_boton': 'Crear usuario',
    }
    return render(request, 'usuarios/doctora/usuario_form.html', context)
@never_cache
@login_required(login_url='sin_acceso')
def editar_usuario(request, usuario_id):
    if not es_veterinaria(request.user):
        return redirect('sin_acceso')
    usuario = get_object_or_404(Persona, id=usuario_id)
    if usuario == request.user:
        messages.error(request, 'No puedes editar tu propia cuenta desde aquí.')
        return redirect('usuarios_list')

    if request.method == 'POST':
        form = EditarUsuarioForm(request.POST, instance=usuario)
        if form.is_valid():
            form.save()
            messages.success(request, f'Los datos de {usuario.email} se guardaron correctamente.')
            return redirect('usuarios_list')
        messages.error(request, 'Revisa los campos marcados en rojo.')
    else:
        form = EditarUsuarioForm(instance=usuario)
    context = {
        'form': form,
        'titulo': 'Editar usuario',
        'texto_boton': 'Guardar cambios',
    }
    return render(request, 'usuarios/doctora/usuario_form.html', context)


# esto nos permite bloquear el usuario
@login_required(login_url='sin_acceso')
def bloquear_usuario(request, usuario_id):
    if not es_veterinaria(request.user):
        return redirect('sin_acceso')
    usuario = get_object_or_404(Persona, id=usuario_id)
    if request.method == 'POST':
        if usuario == request.user:
            messages.error(request, 'No puedes bloquear tu propia cuenta.')
        elif usuario.is_active:
            usuario.is_active = False
            usuario.save()
            messages.success(request, f'{usuario.email} fue bloqueado y ya no puede iniciar sesión.')
        else:
            usuario.is_active = True
            usuario.save()
            messages.success(request, f'{usuario.email} fue desbloqueado.')
    return redirect('usuarios_list')

#ERRORES----------------------------------------------------------------------------------------------
def error_404(request, exception=None):
    return render(request, '404.html', status=404)

def error_500(request):
    return render(request, '500.html', status=500)