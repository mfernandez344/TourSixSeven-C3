from datetime import timedelta
from decimal import Decimal
from unittest.mock import Mock, patch

import requests
from django.contrib.auth.models import User
from django.core.cache import cache
from django.core.management import call_command
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework import status
from rest_framework.test import APIClient

from .models import Categoria, Experiencia, Reserva
from .services.clima import MENSAJE_NO_DISPONIBLE, obtener_pronostico_experiencia


class ReservasNegocioTests(TestCase):
    """Pruebas unitarias y funcionales para RF05 (Reservas y cancelaciones)."""

    def setUp(self):
        cache.clear()
        self.hoy = timezone.localdate()
        self.cliente1 = User.objects.create_user(username='cliente1', password='password123')
        self.cliente2 = User.objects.create_user(username='cliente2', password='password123')
        self.categoria = Categoria.objects.create(nombre='Aventura')

        self.exp_vigente = Experiencia.objects.create(
            nombre='Trekking Cordillera',
            descripcion='Ruta de montaña.',
            ubicacion='Cajón del Maipo, Metropolitana',
            latitud=Decimal('-33.640000'),
            longitud=Decimal('-70.350000'),
            fecha=self.hoy + timedelta(days=5),
            duracion='6 horas',
            precio_por_persona=40000,
            capacidad_maxima=5,
            publicada=True,
        )
        self.exp_vigente.categorias.add(self.categoria)

        self.exp_pasada = Experiencia.objects.create(
            nombre='Salida Histórica',
            descripcion='Evento pasado.',
            ubicacion='Santiago, Metropolitana',
            latitud=Decimal('-33.448890'),
            longitud=Decimal('-70.669265'),
            fecha=self.hoy - timedelta(days=3),
            duracion='3 horas',
            precio_por_persona=25000,
            capacidad_maxima=10,
            publicada=True,
        )
        self.exp_pasada.categorias.add(self.categoria)

        self.exp_oculta = Experiencia.objects.create(
            nombre='Experiencia Borrador',
            descripcion='No publicada.',
            ubicacion='Valdivia, Los Ríos',
            latitud=Decimal('-39.814220'),
            longitud=Decimal('-73.245890'),
            fecha=self.hoy + timedelta(days=4),
            duracion='4 horas',
            precio_por_persona=30000,
            capacidad_maxima=8,
            publicada=False,
        )

    def test_reservar_requiere_autenticacion(self):
        url = reverse('crear_reserva', args=[self.exp_vigente.pk])
        response = self.client.post(url, {'cantidad_participantes': 2})
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse('login'), response.url)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_crear_reserva_valida_calcula_total_en_servidor_y_descuenta_cupos(self):
        self.client.force_login(self.cliente1)
        url = reverse('crear_reserva', args=[self.exp_vigente.pk])
        response = self.client.post(
            url,
            {
                'cantidad_participantes': 3,
                'costo_total': 1,  # Intento de alteración desde el cliente
            },
        )
        self.assertRedirects(response, reverse('mis_reservas'))
        reserva = Reserva.objects.get(cliente=self.cliente1, experiencia=self.exp_vigente)
        self.assertEqual(reserva.cantidad_participantes, 3)
        self.assertEqual(reserva.costo_total, 120000)
        self.assertEqual(reserva.estado, Reserva.ESTADO_ACTIVA)
        self.assertEqual(self.exp_vigente.cupos_disponibles, 2)

    def test_no_permite_superar_cupos_disponibles_ni_valores_invalidos(self):
        self.client.force_login(self.cliente1)
        url = reverse('crear_reserva', args=[self.exp_vigente.pk])

        resp_cero = self.client.post(url, {'cantidad_participantes': 0})
        self.assertEqual(resp_cero.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 0)

        resp_exceso = self.client.post(url, {'cantidad_participantes': 6})
        self.assertEqual(resp_exceso.status_code, 200)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_no_permite_reservar_fecha_pasada_ni_no_publicada(self):
        self.client.force_login(self.cliente1)

        resp_pasada = self.client.post(
            reverse('crear_reserva', args=[self.exp_pasada.pk]),
            {'cantidad_participantes': 1},
        )
        self.assertRedirects(resp_pasada, reverse('detalle', args=[self.exp_pasada.pk]))
        self.assertEqual(Reserva.objects.count(), 0)

        resp_oculta = self.client.post(
            reverse('crear_reserva', args=[self.exp_oculta.pk]),
            {'cantidad_participantes': 1},
        )
        self.assertEqual(resp_oculta.status_code, 404)
        self.assertEqual(Reserva.objects.count(), 0)

    def test_cancelar_reserva_propia_libera_cupos(self):
        reserva = Reserva.objects.create(
            cliente=self.cliente1,
            experiencia=self.exp_vigente,
            cantidad_participantes=4,
            costo_total=160000,
            estado=Reserva.ESTADO_ACTIVA,
        )
        self.assertEqual(self.exp_vigente.cupos_disponibles, 1)

        self.client.force_login(self.cliente1)
        response = self.client.post(reverse('cancelar_reserva', args=[reserva.pk]))
        self.assertRedirects(response, reverse('mis_reservas'))

        reserva.refresh_from_db()
        self.assertEqual(reserva.estado, Reserva.ESTADO_CANCELADA)
        self.assertIsNotNone(reserva.fecha_cancelacion)
        self.assertEqual(self.exp_vigente.cupos_disponibles, 5)

    def test_cliente_no_puede_ver_ni_cancelar_reservas_de_otro(self):
        reserva_c1 = Reserva.objects.create(
            cliente=self.cliente1,
            experiencia=self.exp_vigente,
            cantidad_participantes=2,
            costo_total=80000,
            estado=Reserva.ESTADO_ACTIVA,
        )
        self.client.force_login(self.cliente2)

        resp_list = self.client.get(reverse('mis_reservas'))
        self.assertEqual(resp_list.status_code, 200)
        self.assertNotContains(resp_list, self.exp_vigente.nombre)

        resp_cancel = self.client.post(reverse('cancelar_reserva', args=[reserva_c1.pk]))
        self.assertEqual(resp_cancel.status_code, 404)
        reserva_c1.refresh_from_db()
        self.assertEqual(reserva_c1.estado, Reserva.ESTADO_ACTIVA)


class ClimaServiceTests(TestCase):
    """Pruebas unitarias para RF06 (ventana de 14 días y resiliencia Open-Meteo)."""

    def setUp(self):
        cache.clear()
        self.hoy = timezone.localdate()

    def _crear_experiencia(self, nombre, dias_delta):
        return Experiencia.objects.create(
            nombre=nombre,
            descripcion='Descripción de prueba.',
            ubicacion='San Pedro de Atacama, Antofagasta',
            latitud=Decimal('-22.927778'),
            longitud=Decimal('-68.293056'),
            fecha=self.hoy + timedelta(days=dias_delta),
            duracion='5 horas',
            precio_por_persona=50000,
            capacidad_maxima=10,
            publicada=True,
        )

    @patch('experiencias.services.clima.requests.get')
    def test_fuera_de_ventana_14_dias_retorna_none_y_no_llama_api(self, mock_get):
        exp_pasada = self._crear_experiencia('Pasada', -1)
        exp_lejana = self._crear_experiencia('Lejana', 15)

        self.assertIsNone(obtener_pronostico_experiencia(exp_pasada))
        self.assertIsNone(obtener_pronostico_experiencia(exp_lejana))
        mock_get.assert_not_called()

        resp_detalle = self.client.get(reverse('detalle', args=[exp_lejana.pk]))
        self.assertEqual(resp_detalle.status_code, 200)
        self.assertNotContains(resp_detalle, 'Pronóstico meteorológico')

    @patch('experiencias.services.clima.requests.get')
    def test_dentro_de_ventana_14_dias_consulta_open_meteo_y_traduce_wmo(self, mock_get):
        exp_limite = self._crear_experiencia('En el límite 14d', 14)
        mock_response = Mock()
        mock_response.raise_for_status.return_value = None
        mock_response.json.return_value = {
            'daily': {
                'time': [exp_limite.fecha.isoformat()],
                'weather_code': [2],
                'temperature_2m_max': [24.6],
                'temperature_2m_min': [8.4],
            }
        }
        mock_get.return_value = mock_response

        pronostico = obtener_pronostico_experiencia(exp_limite)
        self.assertIsNotNone(pronostico)
        self.assertTrue(pronostico['disponible'])
        self.assertEqual(pronostico['condicion'], 'Parcialmente nublado')
        self.assertEqual(pronostico['temp_min'], 8.4)
        self.assertEqual(pronostico['temp_max'], 24.6)
        mock_get.assert_called_once()

        # Segunda llamada debe usar caché
        pronostico_cached = obtener_pronostico_experiencia(exp_limite)
        self.assertEqual(pronostico_cached, pronostico)
        mock_get.assert_called_once()

    @patch('experiencias.services.clima.requests.get')
    def test_error_api_retorna_fallback_sin_romper_detalle(self, mock_get):
        exp_proxima = self._crear_experiencia('Próxima con falla API', 3)
        mock_get.side_effect = requests.Timeout('Timeout simulado')

        pronostico = obtener_pronostico_experiencia(exp_proxima)
        self.assertEqual(
            pronostico,
            {'disponible': False, 'mensaje': MENSAJE_NO_DISPONIBLE},
        )

        resp_detalle = self.client.get(reverse('detalle', args=[exp_proxima.pk]))
        self.assertEqual(resp_detalle.status_code, 200)
        self.assertContains(resp_detalle, MENSAJE_NO_DISPONIBLE)


class ApiExperienciasTests(TestCase):
    """Pruebas de API REST para RF07 (DRF solo lectura, filtros y 405 estricto)."""

    def setUp(self):
        cache.clear()
        self.client_api = APIClient()
        self.hoy = timezone.localdate()

        self.cat_aventura = Categoria.objects.create(nombre='Aventura')
        self.cat_cultura = Categoria.objects.create(nombre='Cultura')

        self.exp_pub_1 = Experiencia.objects.create(
            nombre='Torres del Paine',
            descripcion='Trekking en Magallanes.',
            ubicacion='Torres del Paine, Magallanes',
            latitud=Decimal('-50.942326'),
            longitud=Decimal('-73.406788'),
            fecha=self.hoy + timedelta(days=4),
            duracion='8 horas',
            precio_por_persona=85000,
            capacidad_maxima=10,
            publicada=True,
        )
        self.exp_pub_1.categorias.add(self.cat_aventura)

        self.exp_pub_2 = Experiencia.objects.create(
            nombre='Valparaíso Patrimonial',
            descripcion='Recorrido por cerros.',
            ubicacion='Valparaíso, Valparaíso',
            latitud=Decimal('-33.047238'),
            longitud=Decimal('-71.612688'),
            fecha=self.hoy + timedelta(days=8),
            duracion='4 horas',
            precio_por_persona=35000,
            capacidad_maxima=12,
            publicada=True,
        )
        self.exp_pub_2.categorias.add(self.cat_cultura)

        self.exp_no_pub = Experiencia.objects.create(
            nombre='Experiencia Oculta',
            descripcion='No visible en API.',
            ubicacion='Castro, Chiloé',
            latitud=Decimal('-42.482419'),
            longitud=Decimal('-73.764297'),
            fecha=self.hoy + timedelta(days=6),
            duracion='5 horas',
            precio_por_persona=60000,
            capacidad_maxima=10,
            publicada=False,
        )
        self.exp_no_pub.categorias.add(self.cat_cultura)

        usuario = User.objects.create_user(username='user_api', password='password123')
        Reserva.objects.create(
            cliente=usuario,
            experiencia=self.exp_pub_1,
            cantidad_participantes=3,
            costo_total=255000,
            estado=Reserva.ESTADO_ACTIVA,
        )

    def test_listado_api_retorna_solo_publicadas_y_campos_publicos(self):
        response = self.client_api.get('/api/experiencias/')
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response['Content-Type'], 'application/json')

        data = response.json()
        self.assertEqual(len(data), 2)
        nombres = {item['nombre'] for item in data}
        self.assertEqual(nombres, {'Torres del Paine', 'Valparaíso Patrimonial'})

        primero = next(item for item in data if item['nombre'] == 'Torres del Paine')
        self.assertEqual(
            set(primero.keys()),
            {
                'id',
                'nombre',
                'descripcion',
                'ubicacion',
                'latitud',
                'longitud',
                'imagen',
                'fecha',
                'duracion',
                'precio_por_persona',
                'capacidad_maxima',
                'cupos_disponibles',
                'categorias',
            },
        )
        self.assertEqual(primero['cupos_disponibles'], 7)
        self.assertNotIn('reservas', primero)
        self.assertNotIn('cliente', primero)

    def test_filtro_categoria_por_id_y_nombre(self):
        resp_id = self.client_api.get(f'/api/experiencias/?categoria={self.cat_aventura.id}')
        self.assertEqual(resp_id.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_id.json()), 1)
        self.assertEqual(resp_id.json()[0]['nombre'], 'Torres del Paine')

        resp_nombre = self.client_api.get('/api/experiencias/?categoria=cultura')
        self.assertEqual(resp_nombre.status_code, status.HTTP_200_OK)
        self.assertEqual(len(resp_nombre.json()), 1)
        self.assertEqual(resp_nombre.json()[0]['nombre'], 'Valparaíso Patrimonial')

    def test_detalle_publicada_200_y_no_publicada_o_inexistente_404(self):
        resp_ok = self.client_api.get(f'/api/experiencias/{self.exp_pub_1.pk}/')
        self.assertEqual(resp_ok.status_code, status.HTTP_200_OK)
        self.assertEqual(resp_ok.json()['id'], self.exp_pub_1.pk)

        resp_oculto = self.client_api.get(f'/api/experiencias/{self.exp_no_pub.pk}/')
        self.assertEqual(resp_oculto.status_code, status.HTTP_404_NOT_FOUND)

        resp_inexistente = self.client_api.get('/api/experiencias/999999/')
        self.assertEqual(resp_inexistente.status_code, status.HTTP_404_NOT_FOUND)

    def test_metodos_no_permitidos_retornan_405_en_listado_y_detalle(self):
        urls = [
            '/api/experiencias/',
            f'/api/experiencias/{self.exp_pub_1.pk}/',
        ]
        metodos = ['post', 'put', 'patch', 'delete', 'head', 'options']

        for url in urls:
            for metodo in metodos:
                client_method = getattr(self.client_api, metodo)
                response = client_method(url, {})
                self.assertEqual(
                    response.status_code,
                    status.HTTP_405_METHOD_NOT_ALLOWED,
                    msg=f'Se esperaba 405 para {metodo.upper()} {url}, se obtuvo {response.status_code}',
                )


class ComandoYCargasWebTests(TestCase):
    """Pruebas de comando cargar_datos y vistas públicas de catálogo/home."""

    def setUp(self):
        cache.clear()

    def test_comando_cargar_datos_idempotente_y_vistas_web(self):
        call_command('cargar_datos')
        conteo_inicial = Experiencia.objects.count()
        self.assertGreaterEqual(conteo_inicial, 6)

        # Segunda ejecución no debe duplicar datos
        call_command('cargar_datos')
        self.assertEqual(Experiencia.objects.count(), conteo_inicial)

        with patch('experiencias.services.clima.requests.get') as mock_get:
            mock_get.side_effect = requests.RequestException('Sin red en test')
            resp_home = self.client.get(reverse('home'))
            self.assertEqual(resp_home.status_code, 200)

        resp_catalogo = self.client.get(reverse('catalogo'), {'disponibles': '1'})
        self.assertEqual(resp_catalogo.status_code, 200)
        self.assertNotContains(resp_catalogo, 'Navegación por Fiordos y Palafitos de Chiloé')
