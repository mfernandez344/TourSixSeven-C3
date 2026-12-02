from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models
from django.db.models import Sum
from django.templatetags.static import static
from django.utils import timezone


class Categoria(models.Model):
    """Categoría temática para clasificar experiencias turísticas."""

    nombre = models.CharField(max_length=100, unique=True)
    descripcion = models.TextField(blank=True)

    class Meta:
        verbose_name = 'Categoría'
        verbose_name_plural = 'Categorías'
        ordering = ['nombre']

    def __str__(self):
        return self.nombre


class Experiencia(models.Model):
    """Experiencia turística nacional ofrecida por la agencia."""

    nombre = models.CharField(max_length=200)
    descripcion = models.TextField()
    ubicacion = models.CharField(
        max_length=200,
        help_text='Ej. San Pedro de Atacama, Antofagasta',
    )
    latitud = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        validators=[MinValueValidator(Decimal('-90')), MaxValueValidator(Decimal('90'))],
    )
    longitud = models.DecimalField(
        max_digits=9,
        decimal_places=6,
        validators=[MinValueValidator(Decimal('-180')), MaxValueValidator(Decimal('180'))],
    )
    imagen = models.ImageField(upload_to='experiencias/', blank=True, null=True)
    imagen_url = models.URLField(
        max_length=500,
        blank=True,
        help_text='URL externa opcional para datos de demostración',
    )
    fecha = models.DateField()
    duracion = models.CharField(
        max_length=80,
        help_text='Ej. 4 horas, Día completo',
    )
    precio_por_persona = models.PositiveIntegerField(
        help_text='Precio en CLP por participante',
    )
    capacidad_maxima = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    publicada = models.BooleanField(default=False)
    categorias = models.ManyToManyField(
        Categoria,
        related_name='experiencias',
    )

    class Meta:
        verbose_name = 'Experiencia'
        verbose_name_plural = 'Experiencias'
        ordering = ['fecha', 'nombre']

    def __str__(self):
        return f'{self.nombre} ({self.fecha})'

    @property
    def url_imagen(self):
        """Retorna la imagen subida, luego imagen_url y finalmente un fallback estático."""
        if self.imagen and self.imagen.name:
            return self.imagen.url
        if self.imagen_url:
            return self.imagen_url
        return static('img/default-experiencia.svg')

    @property
    def cupos_reservados(self):
        """Suma de participantes en reservas activas para esta experiencia."""
        total = self.reservas.filter(estado=Reserva.ESTADO_ACTIVA).aggregate(
            total=Sum('cantidad_participantes')
        )['total']
        return total or 0

    @property
    def cupos_disponibles(self):
        """Cupos restantes disponibles sin bajar de cero."""
        return max(0, self.capacidad_maxima - self.cupos_reservados)

    @property
    def es_proxima(self):
        """Indica si la experiencia ocurre entre hoy y los próximos 14 días."""
        hoy = timezone.localdate()
        return hoy <= self.fecha <= hoy + timedelta(days=14)

    @property
    def es_fecha_pasada(self):
        """Indica si la fecha de la experiencia ya transcurrió."""
        return self.fecha < timezone.localdate()

    @property
    def esta_disponible_para_reserva(self):
        """Determina si la experiencia acepta reservas activas actualmente."""
        hoy = timezone.localdate()
        return self.publicada and self.fecha >= hoy and self.cupos_disponibles > 0


class Reserva(models.Model):
    """Reserva de cupos realizada por un cliente autenticado."""

    ESTADO_ACTIVA = 'ACTIVA'
    ESTADO_CANCELADA = 'CANCELADA'
    ESTADO_CHOICES = [
        (ESTADO_ACTIVA, 'Activa'),
        (ESTADO_CANCELADA, 'Cancelada'),
    ]

    cliente = models.ForeignKey(
        User,
        on_delete=models.CASCADE,
        related_name='reservas',
    )
    experiencia = models.ForeignKey(
        Experiencia,
        on_delete=models.CASCADE,
        related_name='reservas',
    )
    cantidad_participantes = models.PositiveIntegerField(
        validators=[MinValueValidator(1)],
    )
    costo_total = models.PositiveIntegerField()
    estado = models.CharField(
        max_length=15,
        choices=ESTADO_CHOICES,
        default=ESTADO_ACTIVA,
    )
    fecha_reserva = models.DateTimeField(auto_now_add=True)
    fecha_cancelacion = models.DateTimeField(null=True, blank=True)

    class Meta:
        verbose_name = 'Reserva'
        verbose_name_plural = 'Reservas'
        ordering = ['-fecha_reserva']

    def __str__(self):
        return f'Reserva #{self.pk} - {self.cliente.username} - {self.experiencia.nombre}'

    def cancelar(self):
        """Cancela una reserva activa registrando su marca temporal."""
        if self.estado == self.ESTADO_ACTIVA:
            self.estado = self.ESTADO_CANCELADA
            self.fecha_cancelacion = timezone.now()
            self.save(update_fields=['estado', 'fecha_cancelacion'])
            return True
        return False
