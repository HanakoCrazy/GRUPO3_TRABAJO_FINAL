# Dengue y clima: ¿dónde y cuándo priorizar la prevención?

Prototipo en Python para el curso **Lenguaje de Programación II · 2026-II · UNALM** que obtiene, procesa e integra datos de vigilancia epidemiológica del dengue (CDC-MINSA) y clima histórico (Open-Meteo) para apoyar decisiones de prevención y control vectorial en el Perú.

## Integrantes
- Laura Isabel Oxsa Quispe - 20250415
- Nahomi Alessandra Anaya Yarleque - 20250380
- Ximena Valery Guerra Vilchez - 20250404
- Adolfo Yoel de la torre contreras - 20250396


## Objetivo
Identificar en qué departamentos y en qué meses conviene concentrar las acciones de prevención y control del dengue, y evaluar si la lluvia del mes anterior aporta información útil de alerta temprana.

## Problemática
El dengue es endémico en distintas zonas del Perú y alcanzó en 2023 un pico epidémico histórico. dado que los recursos preventivos son limitados y los datos sanitarios y meteorológicos provienen de fuentes separadas, se requiere un flujo reproducible que integre ambos conjuntos de datos para anticipar la respuesta.

## Usuario y decisión
- **Usuario:** Equipo de Salud Ambiental o Epidemiología de una DIRESA o de la Dirección de Prevención y Control de Enfermedades Metaxénicas del MINSA.
- **Decisión que apoya:** Definir qué departamentos tienen mayor prioridad de intervención, en qué meses se concentran los casos para adelantar campañas y si la lluvia rezagada sirve como señal de apoyo.

## Fuentes de datos y condiciones de uso
| Fuente | Tipo / Formato | Endpoint | Restricciones y condiciones de uso |
| :--- | :--- | :--- | :--- |
| CDC-MINSA (Plataforma Nacional de Datos Abiertos) | API DKAN / JSON y CSV | `https://www.datosabiertos.gob.pe/api/3/action/package_show` | Uso libre citando la fuente; casos notificados sujetos a actualización; CSV de gran tamaño y requisito de `User-Agent`. |
| Open-Meteo Historical Weather API | API REST / JSON | `https://archive-api.open-meteo.com/v1/archive` | Gratuita para uso no comercial sin clave, licencia CC BY 4.0, límite diario de consultas y datos de reanálisis. |

Cada consulta queda registrada de forma automática en `logs/registro_consultas.csv` junto con fecha, fuente, URL, parámetros, resultado y condiciones de uso.
