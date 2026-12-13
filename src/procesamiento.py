"""
procesamiento.py
Responsabilidad: CARGAR, SELECCIONAR, FILTRAR, LIMPIAR y TRANSFORMAR los datos.

- ProcesadorDengue: lee el CSV del CDC (más de 1 millón de filas) por partes,
  limpia los datos y clasifica la gravedad con una expresión regular.
- ProcesadorClima: pasa los datos diarios de Open-Meteo a mensuales.
"""
import re
import unicodedata

import pandas as pd

from src import config


def normalizar_texto(texto):
    """'San Martín ' -> 'SAN MARTIN'. Se usa en TODOS los nombres de departamento."""
    texto = unicodedata.normalize("NFKD", str(texto).strip().upper())
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto)


def normalizar_columna(nombre):
    """'Año ' -> 'ano', 'Tipo Dx' -> 'tipo_dx'."""
    return re.sub(r"[^a-z0-9]+", "_", normalizar_texto(nombre).lower()).strip("_")

