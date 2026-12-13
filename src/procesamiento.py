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

# ====================================================================== DENGUE
class ProcesadorDengue:
    # EXPRESIÓN REGULAR 1: código CIE-10 de dengue (A97.0, A97.1, A97.2; también 'A970')
    PATRON_CIE10 = re.compile(r"\bA97\.?([0-2])\b", re.IGNORECASE)
    # EXPRESIÓN REGULAR 2: ubigeo válido = exactamente 6 dígitos
    PATRON_UBIGEO = re.compile(r"^\d{6}$")

    # Posibles nombres de cada columna (ya normalizados). El primero que exista se usa.
    SINONIMOS = {
        "departamento": ["departamento", "dpto", "departamento_residencia"],
        "anio": ["ano", "anio", "year"],
        "semana": ["semana", "semana_epidemiologica", "se"],
        "enfermedad": ["enfermedad"],
        "diagnostico": ["diagnostic", "diagnostico", "cie10", "cie_10"],
        "tipo_dx": ["tipo_dx", "tipo_diagnostico", "tipo"],
        "ubigeo": ["ubigeo"],
        "edad": ["edad"],
        "sexo": ["sexo"],
    }
    OBLIGATORIAS = ["departamento", "anio", "semana"]

    def __init__(self, ruta_csv):
        self.ruta = ruta_csv
        self.reporte = {}          # aquí se documenta cada decisión de limpieza

    def detectar_formato(self):
        """Detecta codificación (utf-8 o latin-1) y separador (; o ,) leyendo una muestra de 2 MB."""
        with open(self.ruta, "rb") as f:
            muestra = f.read(2_000_000)
        muestra = muestra[:muestra.rfind(b"\n") + 1] or muestra   # cortar en un fin de línea completo
        try:
            texto = muestra.decode("utf-8")
            codificacion = "utf-8"
        except UnicodeDecodeError:          # las tildes y la Ñ no son UTF-8 -> archivo en latin-1
            texto = muestra.decode("latin-1")
            codificacion = "latin-1"
        encabezado = texto.lstrip("﻿").splitlines()[0]
        separador = ";" if encabezado.count(";") > encabezado.count(",") else ","
        return codificacion, separador, encabezado

    def mapear_columnas(self, encabezado, separador):
        originales = [c.strip().strip('"') for c in encabezado.strip().split(separador)]
        normalizadas = {normalizar_columna(c): c for c in originales}
        mapa = {}
        for nombre_estandar, opciones in self.SINONIMOS.items():
            for opcion in opciones:
                if opcion in normalizadas:
                    mapa[normalizadas[opcion]] = nombre_estandar
                    break
        faltan = [c for c in self.OBLIGATORIAS if c not in mapa.values()]
        if faltan:
            raise ValueError(f"Estructura inesperada en el CSV: faltan columnas {faltan}. "
                             f"Columnas encontradas: {originales}")
        return mapa

    def cargar(self, anio_inicio=config.ANIO_INICIO, filas_por_bloque=200_000):
        """CARGA + SELECCIÓN (solo columnas útiles) + FILTRADO (desde anio_inicio), por bloques."""
        codificacion, separador, encabezado = self.detectar_formato()
        mapa = self.mapear_columnas(encabezado, separador)
        bloques, total = [], 0
        lector = pd.read_csv(self.ruta, sep=separador, encoding=codificacion,
                             usecols=list(mapa.keys()), dtype=str, chunksize=filas_por_bloque)
        for bloque in lector:
            total += len(bloque)
            bloque = bloque.rename(columns=mapa)
            bloque["anio"] = pd.to_numeric(bloque["anio"], errors="coerce")
            bloques.append(bloque[bloque["anio"] >= anio_inicio])
        datos = pd.concat(bloques, ignore_index=True)
        self.reporte.update({"filas_archivo": total, "filas_desde_anio_inicio": len(datos),
                             "codificacion": codificacion, "separador": separador,
                             "columnas_usadas": list(mapa.values())})
        return datos

    def clasificar_gravedad(self, fila_diagnostico, fila_enfermedad):
        """Usa el código CIE-10 si existe; si no, el texto de 'enfermedad'."""
        coincidencia = self.PATRON_CIE10.search(str(fila_diagnostico))
        if coincidencia:
            return config.GRAVEDAD_CIE10[coincidencia.group(1)]
        texto = normalizar_texto(fila_enfermedad)
        if "GRAVE" in texto:
            return "Grave"
        if "CON SIGNOS" in texto:
            return "Con signos de alarma"
        return "Sin signos de alarma"

    def limpiar(self, datos):
        inicial = len(datos)
        datos = datos.copy()

        # 1) Departamento estandarizado y solo los departamentos analizados
        datos["departamento"] = datos["departamento"].map(normalizar_texto)
        datos = datos[datos["departamento"].isin(config.DEPARTAMENTOS.keys())]
        self.reporte["filas_fuera_de_departamentos"] = inicial - len(datos)

        # 2) Semana epidemiológica válida (1 a 53) y año sin vacíos
        datos["semana"] = pd.to_numeric(datos["semana"], errors="coerce")
        validas = datos["semana"].between(1, 53) & datos["anio"].notna()
        self.reporte["filas_semana_o_anio_invalido"] = int((~validas).sum())
        datos = datos[validas].copy()
        datos["anio"] = datos["anio"].astype(int)
        datos["semana"] = datos["semana"].astype(int)

        # 3) Gravedad con expresión regular (CIE-10) o texto de respaldo
        diag = datos["diagnostico"] if "diagnostico" in datos else pd.Series("", index=datos.index)
        enf = datos["enfermedad"] if "enfermedad" in datos else pd.Series("", index=datos.index)
        datos["gravedad"] = [self.clasificar_gravedad(d, e) for d, e in zip(diag, enf)]

        # 4) Validación de ubigeo con expresión regular (solo se reporta, no se elimina)
        if "ubigeo" in datos:
            ubigeo = datos["ubigeo"].fillna("").str.strip().str.zfill(6)
            datos["ubigeo_valido"] = ubigeo.str.match(self.PATRON_UBIGEO.pattern)
            self.reporte["ubigeos_invalidos"] = int((~datos["ubigeo_valido"]).sum())

        # 5) Fecha aproximada de la semana epidemiológica -> mes
        #    (semana 1 = primeros 7 días del año; aproximación documentada)
        datos["fecha"] = (pd.to_datetime(datos["anio"].astype(str) + "-01-01")
                          + pd.to_timedelta((datos["semana"] - 1) * 7, unit="D"))
        datos["mes"] = datos["fecha"].dt.month
        # la semana 53 puede caer en enero del año siguiente: se mantiene en diciembre
        datos.loc[(datos["semana"] >= 52) & (datos["mes"] == 1), "mes"] = 12

        self.reporte["filas_limpias"] = len(datos)
        return datos

    def agregar_mensual(self, datos):
        """TRANSFORMACIÓN + RESUMEN: de casos individuales a casos por departamento y mes."""
        datos = datos.assign(alarma_o_grave=datos["gravedad"].isin(["Con signos de alarma", "Grave"]))
        return (datos.groupby(["departamento", "anio", "mes"])
                .agg(casos=("gravedad", "size"),
                     casos_alarma_grave=("alarma_o_grave", "sum"))
                .reset_index())


# ====================================================================== CLIMA
class ProcesadorClima:
    def limpiar(self, clima_diario):
        datos = clima_diario.rename(columns={"time": "fecha",
                                             "precipitation_sum": "lluvia_mm",
                                             "temperature_2m_mean": "temp_media_c",
                                             "temperature_2m_max": "temp_max_c"})
        datos["fecha"] = pd.to_datetime(datos["fecha"])
        antes = len(datos)
        datos = datos.dropna(subset=["lluvia_mm", "temp_media_c"])
        self.dias_sin_dato = antes - len(datos)
        datos["anio"] = datos["fecha"].dt.year
        datos["mes"] = datos["fecha"].dt.month
        return datos

    def agregar_mensual(self, datos):
        mensual = (datos.groupby(["departamento", "anio", "mes"])
                   .agg(lluvia_mm=("lluvia_mm", "sum"),
                        temp_media_c=("temp_media_c", "mean"),
                        temp_max_c=("temp_max_c", "mean"),
                        dias=("fecha", "count"))
                   .reset_index())
        # Se descartan meses incompletos (por ejemplo, el mes en curso)
        return mensual[mensual["dias"] >= 25].drop(columns="dias").round(2)
