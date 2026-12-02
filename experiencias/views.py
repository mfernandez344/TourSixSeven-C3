from datetime import date, timedelta

from django.contrib import messages
from django.contrib.auth.decorators import login_required
from django.db import transaction
from django.db.models import F, IntegerField, Q, Sum, Value
from django.db.models.functions import Coalesce
from django.shortcuts import get_object_or_404, redirect, render
from django.utils import timezone
from django.views.decorators.http import require_POST

from .forms import ReservaForm
from .models import Categoria, Experiencia, Reserva
from .services.clima import obtener_pronostico_experiencia


def home(request):
    """Página principal destacando experiencias próximas (14 días) con su clima."""
    hoy = timezone.localdate()
    limite = hoy + timedelta(days=14)

    experiencias_proximas = (
        Experiencia.objects.filter(
            publicada=True,
            fecha__gte=hoy,
            fecha__lte=limite,
        )
        .prefetch_related('categorias')
        .order_by('fecha', 'nombre')
    )

    proximas_con_clima = [
        {
            'experiencia': exp,
            'pronostico': obtener_pronostico_experiencia(exp),
        }
        for exp in experiencias_proximas
    ]

    categorias = Categoria.objects.all()
    total_publicadas = Experiencia.objects.filter(publicada=True).count()

    return render(
        request,
        'home.html',
        {
            'proximas_con_clima': proximas_con_clima,
            'categorias': categorias,
            'total_publicadas': total_publicadas,
        },
    )


def catalogo(request):
    """Catálogo público de experiencias con búsqueda y filtros combinables vía GET."""
    hoy = timezone.localdate()
    limite_proximas = hoy + timedelta(days=14)

    queryset = (
        Experiencia.objects.filter(publicada=True)
        .prefetch_related('categorias')
        .order_by('fecha', 'nombre')
    )

    q = request.GET.get('q', '').strip()
    categoria_param = request.GET.get('categoria', '').strip()
    ubicacion = request.GET.get('ubicacion', '').strip()
    fecha_param = request.GET.get('fecha', '').strip()
    solo_proximas = request.GET.get('proximas', '').lower() in ('1', 'true', 'on', 'si')
    solo_disponibles = request.GET.get('disponibles', '').lower() in ('1', 'true', 'on', 'si')

    if q:
        queryset = queryset.filter(
            Q(nombre__icontains=q)
            | Q(descripcion__icontains=q)
            | Q(ubicacion__icontains=q)
        )

    if categoria_param:
        if categoria_param.isdigit():
            queryset = queryset.filter(categorias__id=int(categoria_param))
        else:
            queryset = queryset.filter(categorias__nombre__iexact=categoria_param)

    if ubicacion:
        queryset = queryset.filter(ubicacion__icontains=ubicacion)

    if fecha_param:
        try:
            fecha_filtrada = date.fromisoformat(fecha_param)
            queryset = queryset.filter(fecha=fecha_filtrada)
        except ValueError:
            messages.warning(request, 'La fecha ingresada en el filtro no es válida.')

    if solo_proximas:
        queryset = queryset.filter(fecha__gte=hoy, fecha__lte=limite_proximas)

    if solo_disponibles:
        queryset = queryset.annotate(
            reservados_activos=Coalesce(
                Sum(
                    'reservas__cantidad_participantes',
                    filter=Q(reservas__estado=Reserva.ESTADO_ACTIVA),
                ),
                Value(0),
                output_field=IntegerField(),
            )
        ).filter(
            fecha__gte=hoy,
            capacidad_maxima__gt=F('reservados_activos'),
        )

    experiencias = queryset.distinct()
    categorias = Categoria.objects.all()

    return render(
        request,
        'catalogo.html',
        {
            'experiencias': experiencias,
            'categorias': categorias,
            'filtros': {
                'q': q,
                'categoria': categoria_param,
                'ubicacion': ubicacion,
                'fecha': fecha_param,
                'proximas': solo_proximas,
                'disponibles': solo_disponibles,
            },
        },
    )


def detalle(request, pk):
    """Vista de detalle de una experiencia publicada con pronóstico y formulario."""
    experiencia = get_object_or_404(
        Experiencia.objects.prefetch_related('categorias'),
        pk=pk,
        publicada=True,
    )
    pronostico = obtener_pronostico_experiencia(experiencia)
    form = ReservaForm(experiencia=experiencia)

    return render(
        request,
        'detalle.html',
        {
            'experiencia': experiencia,
            'pronostico': pronostico,
            'form': form,
        },
    )


@login_required
@require_POST
def crear_reserva(request, pk):
    """Crea una reserva validando disponibilidad, fecha y cálculo en el servidor."""
    with transaction.atomic():
        experiencia = get_object_or_404(
            Experiencia.objects.select_for_update(),
            pk=pk,
            publicada=True,
        )
        hoy = timezone.localdate()

        if experiencia.fecha < hoy:
            messages.error(
                request,
                'No es posible reservar una experiencia cuya fecha ya transcurrió.',
            )
            return redirect('detalle', pk=experiencia.pk)

        form = ReservaForm(request.POST, experiencia=experiencia)
        if not form.is_valid():
            for error_list in form.errors.values():
                for error in error_list:
                    messages.error(request, error)
            pronostico = obtener_pronostico_experiencia(experiencia)
            return render(
                request,
                'detalle.html',
                {
                    'experiencia': experiencia,
                    'pronostico': pronostico,
                    'form': form,
                },
            )

        cantidad = form.cleaned_data['cantidad_participantes']
        if cantidad <= 0 or cantidad > experiencia.cupos_disponibles:
            messages.error(
                request,
                'No hay cupos suficientes para la cantidad solicitada.',
            )
            return redirect('detalle', pk=experiencia.pk)

        costo_total = experiencia.precio_por_persona * cantidad
        Reserva.objects.create(
            cliente=request.user,
            experiencia=experiencia,
            cantidad_participantes=cantidad,
            costo_total=costo_total,
            estado=Reserva.ESTADO_ACTIVA,
        )

    messages.success(
        request,
        f'Reserva confirmada para "{experiencia.nombre}" ({cantidad} participante(s)).',
    )
    return redirect('mis_reservas')


@login_required
def mis_reservas(request):
    """Lista exclusivamente las reservas pertenecientes al cliente autenticado."""
    reservas = (
        Reserva.objects.filter(cliente=request.user)
        .select_related('experiencia')
        .order_by('-fecha_reserva')
    )
    return render(
        request,
        'mis_reservas.html',
        {
            'reservas': reservas,
        },
    )


@login_required
@require_POST
def cancelar_reserva(request, pk):
    """Cancela una reserva activa del cliente autenticado y libera sus cupos."""
    with transaction.atomic():
        reserva = get_object_or_404(
            Reserva.objects.select_for_update(),
            pk=pk,
            cliente=request.user,
        )
        if reserva.cancelar():
            messages.success(
                request,
                f'La reserva #{reserva.pk} fue cancelada y los cupos fueron liberados.',
            )
        else:
            messages.info(
                request,
                f'La reserva #{reserva.pk} ya se encontraba cancelada.',
            )

    return redirect('mis_reservas')
