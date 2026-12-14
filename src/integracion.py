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

    @staticmethod
    def correlacion_spearman(x, y):
        """Correlación de Spearman = correlación de los rangos (no exige relación lineal)."""
        pares = pd.DataFrame({"x": x, "y": y}).dropna()
        if len(pares) < 6 or pares["x"].nunique() < 2 or pares["y"].nunique() < 2:
            return float("nan")
        return pares["x"].rank().corr(pares["y"].rank())

    def resumen_departamentos(self, tabla):
        n_anios = tabla["anio"].nunique()
        filas = []
        for departamento, grupo in tabla.groupby("departamento"):
            por_mes = grupo.groupby("mes")["casos"].mean()
            total = grupo["casos"].sum()
            filas.append({
                "departamento": departamento,
                "casos_total": int(total),
                "casos_promedio_anual": round(total / n_anios, 1),
                "pct_alarma_grave": round(100 * grupo["casos_alarma_grave"].sum() / total, 1) if total else 0.0,
                "mes_pico": NOMBRES_MES[int(por_mes.idxmax()) - 1] if por_mes.max() > 0 else "-",
                "corr_lluvia_mes_anterior": round(
                    self.correlacion_spearman(grupo["lluvia_mes_anterior"], grupo["casos"]), 2),
                "corr_temperatura_mes_anterior": round(
                    self.correlacion_spearman(grupo["temp_mes_anterior"], grupo["casos"]), 2),
            })
        resumen = pd.DataFrame(filas).sort_values("casos_promedio_anual", ascending=False)

        # Prioridad: tercio superior de casos promedio = Alta, medio = Media, inferior = Baja
        percentil = resumen["casos_promedio_anual"].rank(pct=True)
        resumen["prioridad"] = pd.cut(percentil, bins=[0, 1 / 3, 2 / 3, 1],
                                      labels=["Baja", "Media", "Alta"], include_lowest=True)
        return resumen.reset_index(drop=True)

    def estacionalidad_nacional(self, tabla):
        """Casos totales (de los departamentos analizados) por año y mes."""
        nacional = tabla.groupby(["anio", "mes"], as_index=False)["casos"].sum()
        nacional["nombre_mes"] = nacional["mes"].map(lambda m: NOMBRES_MES[m - 1])
        return nacional
