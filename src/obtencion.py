"""
obtencion.py
Responsabilidad: OBTENER los datos de las APIs con requests.

- RegistroConsultas: deja constancia de cada consulta (fuente, fecha,
  URL, parámetros, resultado y condiciones de uso).
- ClienteAPI: clase base con el manejo de errores común a todas las APIs.
- ClienteDatosAbiertos: API de la Plataforma Nacional de Datos Abiertos
  (casos de dengue del CDC-MINSA).
- ClienteOpenMeteo: API de clima histórico Open-Meteo.
"""
import csv
import json
import re
import time
from datetime import datetime

import pandas as pd
import requests

from src import config


class ErrorAPI(Exception):
    """Error controlado al consultar una API (lo lanzamos nosotros con un mensaje claro)."""


# ====================================================================== REGISTRO
class RegistroConsultas:
    """Guarda en logs/registro_consultas.csv cada consulta realizada."""

    COLUMNAS = ["fecha_consulta", "fuente", "url", "parametros",
                "resultado", "detalle", "condiciones_uso"]

    def __init__(self, ruta=config.DIR_LOGS / "registro_consultas.csv"):
        self.ruta = ruta
        if not self.ruta.exists():
            with open(self.ruta, "w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerow(self.COLUMNAS)

    def registrar(self, fuente, url, parametros, resultado, detalle, condiciones):
        fila = [datetime.now().isoformat(timespec="seconds"), fuente, url,
                json.dumps(parametros, ensure_ascii=False), resultado, detalle, condiciones]
        with open(self.ruta, "a", newline="", encoding="utf-8") as f:
            csv.writer(f).writerow(fila)

    def como_tabla(self):
        return pd.read_csv(self.ruta)


# ====================================================================== CLASE BASE
class ClienteAPI:
    """
    Hace solicitudes GET y controla los errores que pide el proyecto:
      1. Error de conexión o tiempo de espera agotado  -> reintenta
      2. Código HTTP distinto de 200                    -> reintenta si es temporal (429, 5xx);
                                                           si no, lanza ErrorAPI
      3. Respuesta vacía                                -> ErrorAPI
      4. Respuesta que no es JSON                       -> ErrorAPI
    (Los parámetros inválidos y las estructuras inesperadas se validan en
    cada cliente hijo, porque dependen de cada API.)
    """
    CODIGOS_TEMPORALES = {429, 500, 502, 503, 504}

    def __init__(self, nombre_fuente, condiciones, registro):
        self.fuente = nombre_fuente
        self.condiciones = condiciones
        self.registro = registro
        self.sesion = requests.Session()
        self.sesion.headers.update({"User-Agent": config.USER_AGENT})

    def _anotar(self, url, parametros, resultado, detalle):
        self.registro.registrar(self.fuente, url, parametros, resultado, detalle, self.condiciones)

    def get_json(self, url, parametros):
        for intento in range(1, config.REINTENTOS + 1):
            try:
                respuesta = self.sesion.get(url, params=parametros, timeout=config.TIMEOUT)
            except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as error:
                self._anotar(url, parametros, "error_conexion", f"intento {intento}: {type(error).__name__}")
                print(f"   [{self.fuente}] Sin conexión (intento {intento}/{config.REINTENTOS})")
                time.sleep(config.ESPERA_BASE * intento)
                continue

            if respuesta.status_code != 200:
                self._anotar(url, parametros, f"http_{respuesta.status_code}", respuesta.text[:200])
                if respuesta.status_code in self.CODIGOS_TEMPORALES:
                    print(f"   [{self.fuente}] HTTP {respuesta.status_code}, reintentando ({intento}/{config.REINTENTOS})")
                    time.sleep(config.ESPERA_BASE * intento)
                    continue
                raise ErrorAPI(f"{self.fuente}: HTTP {respuesta.status_code}. {respuesta.text[:200]}")

            if not respuesta.content.strip():
                self._anotar(url, parametros, "vacia", "respuesta sin contenido")
                raise ErrorAPI(f"{self.fuente}: la respuesta llegó vacía")

            try:
                datos = respuesta.json()
            except ValueError:
                self._anotar(url, parametros, "no_json", respuesta.text[:200])
                raise ErrorAPI(f"{self.fuente}: la respuesta no es JSON válido")

            self._anotar(url, parametros, "ok", f"{len(respuesta.content)} bytes")
            return datos

        raise ErrorAPI(f"{self.fuente}: no se obtuvo respuesta tras {config.REINTENTOS} intentos")

    def descargar_archivo(self, url, destino):
        """Descarga un archivo grande por partes (stream) para no llenar la memoria."""
        try:
            with self.sesion.get(url, stream=True, timeout=config.TIMEOUT) as respuesta:
                if respuesta.status_code != 200:
                    self._anotar(url, {}, f"http_{respuesta.status_code}", "descarga de archivo")
                    raise ErrorAPI(f"{self.fuente}: HTTP {respuesta.status_code} al descargar {url}")
                with open(destino, "wb") as archivo:
                    for bloque in respuesta.iter_content(chunk_size=1024 * 1024):
                        archivo.write(bloque)
        except (requests.exceptions.ConnectionError, requests.exceptions.Timeout) as error:
            self._anotar(url, {}, "error_conexion", f"descarga: {type(error).__name__}")
            raise ErrorAPI(f"{self.fuente}: se perdió la conexión durante la descarga")

        tamano_mb = destino.stat().st_size / 1e6
        if tamano_mb == 0:
            raise ErrorAPI(f"{self.fuente}: el archivo descargado está vacío")
        self._anotar(url, {}, "ok", f"archivo descargado: {tamano_mb:.1f} MB")
        return destino


# ====================================================================== FUENTE 1
class ClienteDatosAbiertos(ClienteAPI):
    """Obtiene el CSV de vigilancia de dengue del CDC-MINSA mediante la API del portal."""

    PATRON_ANIO = re.compile(r"(20\d{2})")   # para elegir el recurso más reciente por su nombre

    def __init__(self, registro):
        super().__init__("Datos Abiertos - CDC MINSA (dengue)", config.CONDICIONES_DENGUE, registro)
        self.metadatos = {}

    def _extraer_dataset(self, datos):
        """Valida la estructura de la respuesta de package_show."""
        if not isinstance(datos, dict) or "result" not in datos:
            raise ErrorAPI("Estructura inesperada: la respuesta no tiene la clave 'result'")
        if datos.get("success") is False:
            raise ErrorAPI(f"La API respondió success=false: {datos.get('error')}")
        resultado = datos["result"]
        # DKAN devuelve el dataset dentro de una lista; CKAN lo devuelve como diccionario
        if isinstance(resultado, list):
            if not resultado:
                raise ErrorAPI("La API devolvió una lista vacía: no se encontró el dataset")
            resultado = resultado[0]
        if "resources" not in resultado:
            raise ErrorAPI("Estructura inesperada: el dataset no tiene 'resources'")
        return resultado

    def obtener_url_csv(self):
        ultimo_error = None
        for id_dataset in config.IDS_DATASET_DENGUE:
            try:
                datos = self.get_json(config.URL_PACKAGE_SHOW, {"id": id_dataset})
                dataset = self._extraer_dataset(datos)
                break
            except ErrorAPI as error:
                ultimo_error = error
                print(f"   No funcionó con id='{id_dataset}': {error}")
        else:
            raise ErrorAPI(f"No se pudo consultar el dataset de dengue. Último error: {ultimo_error}")

        recursos_csv = [r for r in dataset["resources"]
                        if str(r.get("format", "")).lower() == "csv"
                        or str(r.get("url", "")).lower().endswith(".csv")]
        if not recursos_csv:
            raise ErrorAPI("El dataset no tiene recursos en formato CSV")

        def anio_mayor(recurso):
            texto = f"{recurso.get('name', '')} {recurso.get('url', '')}"
            anios = [int(a) for a in self.PATRON_ANIO.findall(texto)]
            return max(anios) if anios else 0

        elegido = max(recursos_csv, key=anio_mayor)
        self.metadatos = {
            "titulo": dataset.get("title"),
            "recurso": elegido.get("name"),
            "url": elegido.get("url"),
            "modificado": elegido.get("last_modified") or dataset.get("metadata_modified"),
            "licencia": dataset.get("license_title"),
        }
        return elegido["url"]

    def obtener_dengue(self, forzar_descarga=False):
        """Devuelve la ruta del CSV de dengue; lo descarga solo si aún no existe."""
        if config.ARCHIVO_DENGUE.exists() and not forzar_descarga:
            print(f"   Usando el archivo ya descargado: {config.ARCHIVO_DENGUE.name}")
            self._anotar(str(config.ARCHIVO_DENGUE), {}, "cache", "se reutilizó la descarga previa")
            return config.ARCHIVO_DENGUE
        url = self.obtener_url_csv()
        print(f"   Descargando {self.metadatos['recurso']} (puede tardar unos minutos)...")
        return self.descargar_archivo(url, config.ARCHIVO_DENGUE)


# ====================================================================== FUENTE 2
class ClienteOpenMeteo(ClienteAPI):
    """Obtiene lluvia y temperatura diarias de la API Open-Meteo."""

    PATRON_FECHA = re.compile(r"^\d{4}-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])$")   # AAAA-MM-DD

    def __init__(self, registro):
        super().__init__("Open-Meteo (clima histórico)", config.CONDICIONES_OPEN_METEO, registro)

    def validar_parametros(self, latitud, longitud, inicio, fin):
        """Detecta parámetros inválidos ANTES de llamar a la API."""
        if not -90 <= latitud <= 90 or not -180 <= longitud <= 180:
            raise ValueError(f"Coordenadas fuera de rango: ({latitud}, {longitud})")
        for fecha in (inicio, fin):
            if not self.PATRON_FECHA.match(fecha):
                raise ValueError(f"Fecha con formato inválido: '{fecha}' (se espera AAAA-MM-DD)")
        if inicio > fin:
            raise ValueError(f"La fecha de inicio {inicio} es posterior a la final {fin}")

    def obtener_clima(self, departamento, latitud, longitud, inicio, fin):
        self.validar_parametros(latitud, longitud, inicio, fin)
        parametros = {"latitude": latitud, "longitude": longitud,
                      "start_date": inicio, "end_date": fin,
                      "daily": config.VARIABLES_CLIMA, "timezone": "America/Lima"}
        datos = self.get_json(config.URL_OPEN_METEO, parametros)

        # Estructura esperada: {"daily": {"time": [...], "precipitation_sum": [...], ...}}
        if datos.get("error"):
            raise ErrorAPI(f"Open-Meteo rechazó la consulta: {datos.get('reason')}")
        diario = datos.get("daily")
        if not isinstance(diario, dict) or "time" not in diario:
            raise ErrorAPI("Estructura inesperada: falta 'daily' o 'daily.time'")
        faltantes = [v for v in config.VARIABLES_CLIMA.split(",") if v not in diario]
        if faltantes:
            raise ErrorAPI(f"Estructura inesperada: faltan variables {faltantes}")

        tabla = pd.DataFrame(diario)
        if tabla.empty:
            raise ErrorAPI(f"Open-Meteo devolvió 0 días para {departamento}")
        tabla["departamento"] = departamento
        return tabla

    def obtener_todos(self, departamentos, inicio, fin):
        tablas, fallidos = [], []
        for nombre, (ciudad, lat, lon) in departamentos.items():
            try:
                tabla = self.obtener_clima(nombre, lat, lon, inicio, fin)
                tablas.append(tabla)
                print(f"   {nombre:14s} ({ciudad}): {len(tabla)} días")
            except (ErrorAPI, ValueError) as error:
                fallidos.append(nombre)
                print(f"   {nombre:14s}: ERROR -> {error}")
            time.sleep(1)   # pausa para respetar el límite de uso de la API
        if not tablas:
            raise ErrorAPI("No se obtuvo clima de ningún departamento")
        return pd.concat(tablas, ignore_index=True), fallidos
