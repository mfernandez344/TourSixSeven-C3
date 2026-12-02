from datetime import timedelta

import requests
from django.core.cache import cache
from django.utils import timezone

OPEN_METEO_URL = 'https://api.open-meteo.com/v1/forecast'
CACHE_TTL_SECONDS = 1800  # 30 minutos
REQUEST_TIMEOUT_SECONDS = 5

WMO_CODES_ES = {
    0: ('Despejado', 'bi-sun-fill'),
    1: ('Mayormente despejado', 'bi-sun'),
    2: ('Parcialmente nublado', 'bi-cloud-sun-fill'),
    3: ('Nublado', 'bi-clouds-fill'),
    45: ('Niebla', 'bi-cloud-fog2-fill'),
    48: ('Niebla con escarcha', 'bi-cloud-fog2-fill'),
    51: ('Llovizna ligera', 'bi-cloud-drizzle-fill'),
    53: ('Llovizna moderada', 'bi-cloud-drizzle-fill'),
    55: ('Llovizna intensa', 'bi-cloud-drizzle-fill'),
    56: ('Llovizna helada ligera', 'bi-cloud-sleet-fill'),
    57: ('Llovizna helada intensa', 'bi-cloud-sleet-fill'),
    61: ('Lluvia ligera', 'bi-cloud-rain-fill'),
    63: ('Lluvia moderada', 'bi-cloud-rain-heavy-fill'),
    65: ('Lluvia fuerte', 'bi-cloud-rain-heavy-fill'),
    66: ('Lluvia helada ligera', 'bi-cloud-sleet-fill'),
    67: ('Lluvia helada fuerte', 'bi-cloud-sleet-fill'),
    71: ('Nevada ligera', 'bi-cloud-snow-fill'),
    73: ('Nevada moderada', 'bi-cloud-snow-fill'),
    75: ('Nevada intensa', 'bi-cloud-snow-fill'),
    77: ('Granizo menudo', 'bi-cloud-hail-fill'),
    80: ('Chubascos ligeros', 'bi-cloud-rain-fill'),
    81: ('Chubascos moderados', 'bi-cloud-rain-heavy-fill'),
    82: ('Chubascos fuertes', 'bi-cloud-rain-heavy-fill'),
    85: ('Chubascos de nieve ligeros', 'bi-cloud-snow-fill'),
    86: ('Chubascos de nieve fuertes', 'bi-cloud-snow-fill'),
    95: ('Tormenta', 'bi-cloud-lightning-rain-fill'),
    96: ('Tormenta con granizo ligero', 'bi-cloud-lightning-rain-fill'),
    99: ('Tormenta con granizo fuerte', 'bi-cloud-lightning-rain-fill'),
}

MENSAJE_NO_DISPONIBLE = 'Pronóstico meteorológico temporalmente no disponible'


def traducir_codigo_wmo(codigo):
    """Traduce un código meteorológico WMO a descripción en español e ícono."""
    if codigo is None:
        return ('Condición variable', 'bi-cloud-fill')
    try:
        codigo_int = int(codigo)
    except (TypeError, ValueError):
        return ('Condición variable', 'bi-cloud-fill')
    return WMO_CODES_ES.get(codigo_int, ('Condición variable', 'bi-cloud-fill'))


def obtener_pronostico_experiencia(experiencia):
    """
    Obtiene el pronóstico diario desde Open-Meteo para una experiencia.

    Regla de ventana estricta: solo consulta cuando la fecha de la experiencia
    está entre hoy y hoy + 14 días. Fuera de esa ventana retorna None.
    """
    hoy = timezone.localdate()
    if not (hoy <= experiencia.fecha <= hoy + timedelta(days=14)):
        return None

    fecha_iso = experiencia.fecha.isoformat()
    cache_key = f'clima:{experiencia.latitud}:{experiencia.longitud}:{fecha_iso}'
    cached = cache.get(cache_key)
    if cached is not None:
        return cached

    params = {
        'latitude': str(experiencia.latitud),
        'longitude': str(experiencia.longitud),
        'daily': 'weather_code,temperature_2m_max,temperature_2m_min',
        'timezone': 'auto',
        'start_date': fecha_iso,
        'end_date': fecha_iso,
    }

    try:
        response = requests.get(
            OPEN_METEO_URL,
            params=params,
            timeout=REQUEST_TIMEOUT_SECONDS,
        )
        response.raise_for_status()
        payload = response.json()
        daily = payload['daily']

        fechas = daily['time']
        codigos = daily['weather_code']
        temps_max = daily['temperature_2m_max']
        temps_min = daily['temperature_2m_min']

        if not (fechas and codigos and temps_max and temps_min):
            return {'disponible': False, 'mensaje': MENSAJE_NO_DISPONIBLE}

        codigo_wmo = codigos[0]
        temp_max = temps_max[0]
        temp_min = temps_min[0]

        if temp_max is None or temp_min is None:
            return {'disponible': False, 'mensaje': MENSAJE_NO_DISPONIBLE}

        condicion, icono = traducir_codigo_wmo(codigo_wmo)
        resultado = {
            'disponible': True,
            'fecha': fechas[0],
            'weather_code': codigo_wmo,
            'condicion': condicion,
            'icono': icono,
            'temp_min': round(float(temp_min), 1),
            'temp_max': round(float(temp_max), 1),
        }
        cache.set(cache_key, resultado, CACHE_TTL_SECONDS)
        return resultado
    except (requests.RequestException, ValueError, KeyError, TypeError, IndexError):
        return {'disponible': False, 'mensaje': MENSAJE_NO_DISPONIBLE}
