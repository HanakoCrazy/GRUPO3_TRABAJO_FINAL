"""
integracion.py
Responsabilidad: COMBINAR dengue + clima y generar los RESÚMENES que apoyan
la decisión (qué departamentos priorizar y en qué meses).
"""
import pandas as pd

NOMBRES_MES = ["Ene", "Feb", "Mar", "Abr", "May", "Jun",
               "Jul", "Ago", "Set", "Oct", "Nov", "Dic"]


class Integrador:
    def combinar(self, dengue_mensual, clima_mensual):
        """
        Une por departamento, año y mes. Se parte del CLIMA (tiene todos los meses)
        y se le agregan los casos: un mes sin casos notificados queda con 0,
        en lugar de desaparecer de la tabla.
        """
        tabla = clima_mensual.merge(dengue_mensual, on=["departamento", "anio", "mes"], how="left")
        tabla[["casos", "casos_alarma_grave"]] = (
            tabla[["casos", "casos_alarma_grave"]].fillna(0).astype(int))
        # Solo hasta el último mes con datos de dengue (evita ceros falsos al final)
        ultimo = dengue_mensual["anio"] * 100 + dengue_mensual["mes"]
        tabla = tabla[tabla["anio"] * 100 + tabla["mes"] <= ultimo.max()]

        tabla = tabla.sort_values(["departamento", "anio", "mes"]).reset_index(drop=True)
        tabla["fecha"] = pd.to_datetime(dict(year=tabla["anio"], month=tabla["mes"], day=1))
        # Rezago de 1 mes: el zancudo necesita semanas para reproducirse tras la lluvia
        tabla["lluvia_mes_anterior"] = tabla.groupby("departamento")["lluvia_mm"].shift(1)
        tabla["temp_mes_anterior"] = tabla.groupby("departamento")["temp_media_c"].shift(1)
        return tabla

