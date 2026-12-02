from datetime import timedelta
from decimal import Decimal

from django.contrib.auth.models import User
from django.core.management.base import BaseCommand
from django.db import transaction
from django.utils import timezone

from experiencias.models import Categoria, Experiencia, Reserva


class Command(BaseCommand):
    help = 'Pobla de forma idempotente categorías, experiencias reales de Chile, clientes y una reserva inicial.'

    @transaction.atomic
    def handle(self, *args, **options):
        hoy = timezone.localdate()

        categorias_data = [
            (
                'Aventura',
                'Expediciones de trekking, ascensos, rafting y deportes al aire libre en la cordillera y el sur.',
            ),
            (
                'Naturaleza',
                'Parques nacionales, salares, fiordos, glaciares y observación de flora y fauna nativa.',
            ),
            (
                'Cultura',
                'Recorridos patrimoniales, historia local, arquitectura y tradiciones vivas de Chile.',
            ),
            (
                'Gastronomía',
                'Rutas de vinos, cocina chilena de autor, mercados costeros y sabores regionales.',
            ),
        ]

        categorias = {}
        for nombre, descripcion in categorias_data:
            categoria, _ = Categoria.objects.update_or_create(
                nombre=nombre,
                defaults={'descripcion': descripcion},
            )
            categorias[nombre] = categoria

        experiencias_data = [
            {
                'nombre': 'Trekking Mirador Base Las Torres',
                'descripcion': (
                    'Caminata guiada por el Valle Ascencio hasta el icónico anfiteatro de granito '
                    'en el Parque Nacional Torres del Paine, con vistas panorámicas a los glaciares patagónicos.'
                ),
                'ubicacion': 'Torres del Paine, Magallanes',
                'latitud': Decimal('-50.942326'),
                'longitud': Decimal('-73.406788'),
                'imagen_url': 'https://images.unsplash.com/photo-1518509562904-e7ef99cdcc86?auto=format&fit=crop&w=1200&q=80',
                'fecha': hoy + timedelta(days=3),
                'duracion': 'Día completo (9 horas)',
                'precio_por_persona': 85000,
                'capacidad_maxima': 12,
                'publicada': True,
                'categorias': ['Aventura', 'Naturaleza'],
            },
            {
                'nombre': 'Atardecer en Valle de la Luna y Salar de Atacama',
                'descripcion': (
                    'Recorrido por formaciones salinas, dunas milenarias y miradores del desierto más árido '
                    'del mundo, culminando con la puesta de sol sobre la Cordillera de la Sal.'
                ),
                'ubicacion': 'San Pedro de Atacama, Antofagasta',
                'latitud': Decimal('-22.927778'),
                'longitud': Decimal('-68.293056'),
                'imagen_url': 'https://images.unsplash.com/photo-1519681393784-d120267933ba?auto=format&fit=crop&w=1200&q=80',
                'fecha': hoy + timedelta(days=7),
                'duracion': '5 horas',
                'precio_por_persona': 52000,
                'capacidad_maxima': 15,
                'publicada': True,
                'categorias': ['Naturaleza', 'Aventura'],
            },
            {
                'nombre': 'Ruta Patrimonial Cerros, Ascensores y Sabores Porteños',
                'descripcion': (
                    'Paseo a pie por los cerros Alegre y Concepción, viaje en ascensores centenarios, '
                    'murales históricos y degustación de empanadas y mariscos frente al Pacífico.'
                ),
                'ubicacion': 'Valparaíso, Valparaíso',
                'latitud': Decimal('-33.047238'),
                'longitud': Decimal('-71.612688'),
                'imagen_url': 'https://images.unsplash.com/photo-1589308078059-be1415eab4c3?auto=format&fit=crop&w=1200&q=80',
                'fecha': hoy + timedelta(days=11),
                'duracion': '4 horas',
                'precio_por_persona': 38000,
                'capacidad_maxima': 18,
                'publicada': True,
                'categorias': ['Cultura', 'Gastronomía'],
            },
            {
                'nombre': 'Cata de Vinos Reserva y Maridaje en Colchagua',
                'descripcion': (
                    'Visita privada a bodegas tradicionales del Valle de Colchagua, recorrido por viñedos '
                    'orgánicos y almuerzo de cuatro tiempos con cepas Carménère y Syrah.'
                ),
                'ubicacion': 'Santa Cruz, Valle de Colchagua',
                'latitud': Decimal('-34.637397'),
                'longitud': Decimal('-71.366585'),
                'imagen_url': 'https://images.unsplash.com/photo-1506377247377-2a5b3b417ebb?auto=format&fit=crop&w=1200&q=80',
                'fecha': hoy + timedelta(days=25),
                'duracion': '6 horas',
                'precio_por_persona': 74000,
                'capacidad_maxima': 10,
                'publicada': True,
                'categorias': ['Gastronomía', 'Cultura'],
            },
            {
                'nombre': 'Ascenso Guiado al Volcán Villarrica',
                'descripcion': (
                    'Expedición técnica de alta montaña con crampones, piolet y equipo completo de seguridad '
                    'hasta el cráter activo del Ruka Pillán, con vista a los lagos del sur.'
                ),
                'ubicacion': 'Pucón, La Araucanía',
                'latitud': Decimal('-39.420833'),
                'longitud': Decimal('-71.939167'),
                'imagen_url': '',
                'fecha': hoy - timedelta(days=5),
                'duracion': '8 horas',
                'precio_por_persona': 115000,
                'capacidad_maxima': 8,
                'publicada': True,
                'categorias': ['Aventura', 'Naturaleza'],
            },
            {
                'nombre': 'Navegación por Fiordos y Palafitos de Chiloé',
                'descripcion': (
                    'Travesía cultural por iglesias patrimoniales de madera, palafitos de Castro y '
                    'curanto tradicional preparado en hoyo junto a comunidades locales.'
                ),
                'ubicacion': 'Castro, Chiloé',
                'latitud': Decimal('-42.482419'),
                'longitud': Decimal('-73.764297'),
                'imagen_url': '',
                'fecha': hoy + timedelta(days=5),
                'duracion': 'Día completo (7 horas)',
                'precio_por_persona': 65000,
                'capacidad_maxima': 14,
                'publicada': False,
                'categorias': ['Cultura', 'Naturaleza', 'Gastronomía'],
            },
        ]

        experiencias_creadas = {}
        for item in experiencias_data:
            cats = item.pop('categorias')
            nombre = item['nombre']
            exp, _ = Experiencia.objects.update_or_create(
                nombre=nombre,
                defaults=item,
            )
            exp.categorias.set([categorias[c] for c in cats])
            experiencias_creadas[nombre] = exp

        clientes = {}
        for username, first_name, last_name, email in [
            ('cliente1', 'Camila', 'Rojas', 'cliente1@turismochile.cl'),
            ('cliente2', 'Mateo', 'Fuentes', 'cliente2@turismochile.cl'),
        ]:
            user, created = User.objects.get_or_create(
                username=username,
                defaults={
                    'first_name': first_name,
                    'last_name': last_name,
                    'email': email,
                    'is_active': True,
                },
            )
            if created:
                user.set_password('turismo123')
                user.save()
            clientes[username] = user

        exp_demo = experiencias_creadas['Trekking Mirador Base Las Torres']
        if not Reserva.objects.filter(
            cliente=clientes['cliente1'],
            experiencia=exp_demo,
            estado=Reserva.ESTADO_ACTIVA,
        ).exists():
            participantes = 2
            Reserva.objects.create(
                cliente=clientes['cliente1'],
                experiencia=exp_demo,
                cantidad_participantes=participantes,
                costo_total=exp_demo.precio_por_persona * participantes,
                estado=Reserva.ESTADO_ACTIVA,
            )

        self.stdout.write(
            self.style.SUCCESS(
                'Datos de demostración cargados correctamente '
                f'({Categoria.objects.count()} categorías, '
                f'{Experiencia.objects.count()} experiencias, '
                f'{Reserva.objects.count()} reserva(s)).'
            )
        )
