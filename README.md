# Certamen N°3 — Agencia de Turismo Nacional (`Chile Explora`)

Plataforma web y API REST desarrollada con **Python**, **Django** y **Django REST Framework (DRF)** para la gestión de experiencias turísticas nacionales, consulta de pronóstico meteorológico en línea mediante **Open-Meteo** y administración de reservas de clientes.

---

## Integrantes del Equipo

| Nombre Completo | Rol / Responsabilidad | Correo |
| 
| *Maximiliano Fernandez* | Base del proyecto / Modelos y Admin — RF01 / Login y API propia — RF04 y RF07 / Pruebas y docs de API | *mfernandezveg@usm.cl* |
| *Luciano Yañez* | Diseño base y Catálogo — RF02 / API Open-Meteo y Detalle — RF03 y RF06 / Reservas y datos de demo — RF05 / Pruebas y cierre de docs | *lyanez@usm.cl* |


---

## Requisitos del Sistema

- Python 3.8 o superior
- `pip` y `venv`
- Dependencias listadas en `requirements.txt`:
  - `Django`
  - `djangorestframework`
  - `requests`
  - `python-dotenv`
  - `Pillow`

---

## Instalación y Puesta en Marcha

### 1. Clonar o ubicarse en la carpeta del proyecto

```bash
git clone [https://github.com/mfernandez344/TourSixSeven-C3.git](https://github.com/mfernandez344/TourSixSeven-C3.git)
cd "TourSixSeven-C3"
```

### 2. Crear y activar el entorno virtual

En Windows (PowerShell):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

En Linux / macOS:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Configurar variables de entorno (`.env`)

Copiar el archivo de ejemplo y definir una `SECRET_KEY` propia:

```powershell
Copy-Item .env.example .env
```

Contenido de referencia de `.env`:

```env
SECRET_KEY=tu-clave-secreta-segura-aqui
DEBUG=True
ALLOWED_HOSTS=127.0.0.1,localhost
```

### 5. Aplicar migraciones y crear superusuario

```bash
python manage.py migrate
python manage.py createsuperuser
```

### 6. Cargar datos de demostración

El comando personalizado `cargar_datos` es idempotente y crea 4 categorías, 6 experiencias en Chile con fechas relativas al día actual, 2 clientes de prueba y 1 reserva inicial:

```bash
python manage.py cargar_datos
```

### 7. Ejecutar pruebas automatizadas

```bash
python manage.py test experiencias -v 2
```

### 8. Iniciar el servidor de desarrollo

```bash
python manage.py runserver
```

Accesos principales:
- **Inicio:** `http://127.0.0.1:8000/`
- **Catálogo con filtros:** `http://127.0.0.1:8000/catalogo/`
- **Mis Reservas:** `http://127.0.0.1:8000/mis-reservas/`
- **Login clientes:** `http://127.0.0.1:8000/login/`
- **Django Admin:** `http://127.0.0.1:8000/admin/`
- **API REST pública:** `http://127.0.0.1:8000/api/experiencias/`

---

## Credenciales de Prueba

> Los clientes no disponen de registro público; las cuentas se administran desde Django Admin o mediante `cargar_datos`.

| Tipo | Usuario | Contraseña | Uso |
| :--- | :--- | :--- | :--- |
| Cliente 1 | `cliente1` | `turismo123` | Posee 1 reserva activa de ejemplo |
| Cliente 2 | `cliente2` | `turismo123` | Cliente adicional para probar aislamiento de reservas |
| Administrador | *(el creado con `createsuperuser`)* | *(tu contraseña)* | Gestión total en `/admin/` |

---

## Arquitectura del Proyecto

```text
turismo_project/
├── settings.py          # Configuración con python-dotenv, es-cl, America/Santiago, DRF JSONRenderer
└── urls.py              # Enrutamiento admin, API (/api/) y vistas web ('')
experiencias/
├── models.py            # Categoria, Experiencia y Reserva (propiedades de cupos y ventana 14 días)
├── admin.py             # Panel administrativo completo con list_editable y cupos disponibles
├── forms.py             # LoginForm y ReservaForm con validación de servidor
├── views.py             # Vistas MVT (home, catalogo, detalle, crear_reserva, mis_reservas, cancelar_reserva)
├── urls.py              # Rutas web y autenticación
├── serializers.py       # CategoriaSerializer y ExperienciaPublicaSerializer
├── api_views.py         # ExperienciaPublicaViewSet (solo GET; 405 para otros verbos)
├── api_urls.py          # SimpleRouter registrado con 'experiencias'
├── services/
│   └── clima.py         # Cliente Open-Meteo con ventana estricta de 14 días, caché 30 min y fallback
├── management/
│   └── commands/
│       └── cargar_datos.py
├── templates/           # base.html, home.html, catalogo.html, detalle.html, mis_reservas.html, login.html
├── static/
│   ├── css/styles.css
│   ├── js/main.js
│   └── img/default-experiencia.svg
└── tests.py             # Pruebas RF05, RF06 y RF07
```

---

## Documentación de la API REST (RF07)

La API está construida con **Django REST Framework** y configurada exclusivamente con `JSONRenderer`, `AllowAny` y `http_method_names = ['get']`. Expone únicamente experiencias con `publicada=True` y **no incluye** información de reservas ni datos privados de clientes.

### Endpoints Disponibles

| Método | Endpoint | Descripción | Códigos de Estado |
| :--- | :--- | :--- | :--- |
| `GET` | `/api/experiencias/` | Lista todas las experiencias publicadas ordenadas por fecha | `200 OK` |
| `GET` | `/api/experiencias/?categoria=<id_o_nombre>` | Filtra experiencias publicadas por ID o nombre exacto (case-insensitive) de categoría | `200 OK` |
| `GET` | `/api/experiencias/<id>/` | Obtiene el detalle de una experiencia publicada | `200 OK` / `404 Not Found` |
| `POST`, `PUT`, `PATCH`, `DELETE`, `HEAD`, `OPTIONS` | `/api/experiencias/` y `/api/experiencias/<id>/` | Métodos explícitamente rechazados (API de solo lectura) | `405 Method Not Allowed` |

> Si se solicita `/api/experiencias/<id>/` para un ID inexistente o una experiencia con `publicada=False`, la API responde `404 Not Found`.

### Ejemplo de Respuesta: `GET /api/experiencias/` (`200 OK`)

```json
[
  {
    "id": 1,
    "nombre": "Trekking Mirador Base Las Torres",
    "descripcion": "Caminata guiada por el Valle Ascencio hasta el icónico anfiteatro de granito en el Parque Nacional Torres del Paine, con vistas panorámicas a los glaciares patagónicos.",
    "ubicacion": "Torres del Paine, Magallanes",
    "latitud": "-50.942326",
    "longitud": "-73.406788",
    "imagen": "https://images.unsplash.com/photo-1518509562904-e7ef99cdcc86?auto=format&fit=crop&w=1200&q=80",
    "fecha": "2026-12-04",
    "duracion": "Día completo (9 horas)",
    "precio_por_persona": 85000,
    "capacidad_maxima": 12,
    "cupos_disponibles": 10,
    "categorias": [
      {
        "id": 1,
        "nombre": "Aventura",
        "descripcion": "Expediciones de trekking, ascensos, rafting y deportes al aire libre en la cordillera y el sur."
      },
      {
        "id": 2,
        "nombre": "Naturaleza",
        "descripcion": "Parques nacionales, salares, fiordos, glaciares y observación de flora y fauna nativa."
      }
    ]
  }
]
```

### Ejemplo de Respuesta: `GET /api/experiencias/?categoria=Cultura` (`200 OK`)

```json
[
  {
    "id": 3,
    "nombre": "Ruta Patrimonial Cerros, Ascensores y Sabores Porteños",
    "descripcion": "Paseo a pie por los cerros Alegre y Concepción, viaje en ascensores centenarios, murales históricos y degustación de empanadas y mariscos frente al Pacífico.",
    "ubicacion": "Valparaíso, Valparaíso",
    "latitud": "-33.047238",
    "longitud": "-71.612688",
    "imagen": "https://images.unsplash.com/photo-1589308078059-be1415eab4c3?auto=format&fit=crop&w=1200&q=80",
    "fecha": "2026-12-12",
    "duracion": "4 horas",
    "precio_por_persona": 38000,
    "capacidad_maxima": 18,
    "cupos_disponibles": 18,
    "categorias": [
      {
        "id": 3,
        "nombre": "Cultura",
        "descripcion": "Recorridos patrimoniales, historia local, arquitectura y tradiciones vivas de Chile."
      },
      {
        "id": 4,
        "nombre": "Gastronomía",
        "descripcion": "Rutas de vinos, cocina chilena de autor, mercados costeros y sabores regionales."
      }
    ]
  }
]
```

### Ejemplo de Respuesta ante Experiencia No Publicada o Inexistente (`404 Not Found`)

```json
{
  "detail": "No encontrado."
}
```

### Ejemplo de Respuesta ante Método HTTP No Permitido (`405 Method Not Allowed`)

```json
{
  "detail": "Método \"POST\" no permitido."
}
```
