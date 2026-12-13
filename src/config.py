"""
config.py
Configuración central del proyecto: rutas, URLs de las APIs, parámetros y
departamentos analizados. Si algo cambia (una URL, el periodo), se cambia
solo aquí y el resto del código lo toma automáticamente.
"""
from pathlib import Path

# ---------------------------------------------------------------- RUTAS
RAIZ = Path(__file__).resolve().parents[1]          # carpeta principal del repositorio
DIR_RAW = RAIZ / "data" / "raw"                     # datos tal como se descargan
DIR_PROCESADOS = RAIZ / "data" / "processed"        # datos limpios e integrados
DIR_FIGURAS = RAIZ / "outputs" / "figuras"          # gráficos en PNG
DIR_LOGS = RAIZ / "logs"                            # registro de consultas a las APIs

for carpeta in (DIR_RAW, DIR_PROCESADOS, DIR_FIGURAS, DIR_LOGS):
    carpeta.mkdir(parents=True, exist_ok=True)

# ---------------------------------------------------------------- CONEXIÓN
# El portal de datos abiertos tiene un firewall que rechaza (HTTP 418) a
# clientes que no se identifican; por eso enviamos un User-Agent propio.
USER_AGENT = "ProyectoDengueLP2-UNALM/1.0 (proyecto academico; python-requests)"
TIMEOUT = 60          # segundos máximos de espera por respuesta
REINTENTOS = 3        # intentos ante errores temporales (conexión, 429, 5xx)
ESPERA_BASE = 5       # segundos; la espera crece en cada reintento (5, 10, 15)

# ---------------------------------------------------------------- FUENTE 1: DENGUE (CDC-MINSA)
# La Plataforma Nacional de Datos Abiertos usa DKAN, que ofrece una API
# estilo CKAN. 'package_show' devuelve los metadatos del dataset y la URL
# de sus archivos (recursos).
URL_PACKAGE_SHOW = "https://www.datosabiertos.gob.pe/api/3/action/package_show"
IDS_DATASET_DENGUE = [
    "vigilancia-epidemiológica-de-dengue",          # nombre oficial (con tilde)
    "vigilancia-epidemiologica-de-dengue",          # variante sin tilde, por si acaso
]
PAGINA_DATASET_DENGUE = (
    "https://www.datosabiertos.gob.pe/dataset/vigilancia-epidemiol%C3%B3gica-de-dengue"
)
ARCHIVO_DENGUE = DIR_RAW / "dengue_cdc.csv"
CONDICIONES_DENGUE = (
    "Datos abiertos del Estado Peruano publicados por el CDC-MINSA. Uso libre "
    "citando la fuente. Son casos NOTIFICADOS (confirmados y probables) y se "
    "actualizan periódicamente, por lo que las cifras pueden cambiar."
)

# ---------------------------------------------------------------- FUENTE 2: CLIMA (OPEN-METEO)
URL_OPEN_METEO = "https://archive-api.open-meteo.com/v1/archive"
VARIABLES_CLIMA = "precipitation_sum,temperature_2m_mean,temperature_2m_max"
CONDICIONES_OPEN_METEO = (
    "Open-Meteo Historical Weather API: gratuita para uso no comercial, sin "
    "API key, licencia CC BY 4.0. Límite aproximado de 10 000 llamadas por "
    "día. Datos de reanálisis (modelo), no de estaciones."
)

# ---------------------------------------------------------------- PERIODO
ANIO_INICIO = 2017    # incluye el Niño costero 2017 y la epidemia de 2023

# ---------------------------------------------------------------- DEPARTAMENTOS
# Para cada departamento se usa un punto representativo de su zona endémica
# de dengue. En departamentos cuya capital está en la sierra (Cajamarca,
# Junín, Huánuco, Amazonas) se toma la ciudad de selva o ceja de selva donde
# se concentran los casos, porque el clima de la capital no representaría
# las condiciones del zancudo Aedes aegypti.
DEPARTAMENTOS = {
    # nombre (MAYÚSCULAS sin tildes): (ciudad, latitud, longitud)
    "TUMBES":        ("Tumbes",            -3.57, -80.45),
    "PIURA":         ("Piura",             -5.19, -80.63),
    "LAMBAYEQUE":    ("Chiclayo",          -6.77, -79.84),
    "LA LIBERTAD":   ("Trujillo",          -8.11, -79.03),
    "ICA":           ("Ica",              -14.07, -75.73),
    "LIMA":          ("Lima",             -12.05, -77.04),
    "CAJAMARCA":     ("Jaén",              -5.71, -78.81),
    "AMAZONAS":      ("Bagua",             -5.64, -78.53),
    "SAN MARTIN":    ("Tarapoto",          -6.49, -76.37),
    "LORETO":        ("Iquitos",           -3.75, -73.25),
    "UCAYALI":       ("Pucallpa",          -8.38, -74.55),
    "HUANUCO":       ("Tingo María",       -9.30, -75.99),
    "JUNIN":         ("La Merced",        -11.06, -75.33),
    "MADRE DE DIOS": ("Puerto Maldonado", -12.59, -69.19),
}

# ---------------------------------------------------------------- CLASIFICACIÓN CIE-10
# Códigos de la Clasificación Internacional de Enfermedades para dengue.
GRAVEDAD_CIE10 = {
    "0": "Sin signos de alarma",   # A97.0
    "1": "Con signos de alarma",   # A97.1
    "2": "Grave",                  # A97.2
}
