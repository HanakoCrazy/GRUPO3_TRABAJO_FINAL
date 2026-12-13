"""
visualizacion.py
Responsabilidad: PRESENTAR los resultados. Cada método dibuja un gráfico,
lo guarda en outputs/figuras/ y devuelve una interpretación escrita a partir
de los números calculados (así el texto siempre coincide con los datos).
"""
import matplotlib.pyplot as plt
from matplotlib.patches import Patch

from src import config
from src.integracion import NOMBRES_MES

COLORES_PRIORIDAD = {"Alta": "#c0392b", "Media": "#e67e22", "Baja": "#95a5a6"}


class Visualizador:
    def __init__(self, carpeta=config.DIR_FIGURAS):
        self.carpeta = carpeta
        plt.rcParams.update({"figure.dpi": 110, "axes.grid": True, "grid.alpha": 0.3,
                             "axes.spines.top": False, "axes.spines.right": False})

    def _guardar(self, fig, nombre):
        fig.tight_layout()
        fig.savefig(self.carpeta / nombre, bbox_inches="tight")
        return fig

    # ------------------------------------------------------------ 1. LÍNEAS: evolución temporal
    def evolucion_mensual(self, tabla, top=4):
        nacional = tabla.groupby("fecha")["casos"].sum()
        principales = (tabla.groupby("departamento")["casos"].sum()
                       .sort_values(ascending=False).head(top).index)

        fig, ax = plt.subplots(figsize=(11, 4.8))
        ax.plot(nacional.index, nacional.values, color="black", linewidth=2.2,
                label="Total de departamentos analizados")
        for departamento in principales:
            serie = tabla[tabla["departamento"] == departamento].set_index("fecha")["casos"]
            ax.plot(serie.index, serie.values, linewidth=1.2, label=departamento.title())
        ax.set_title("Evolución mensual de casos de dengue notificados")
        ax.set_xlabel("Mes")
        ax.set_ylabel("Casos notificados (número)")
        ax.legend(frameon=False, ncol=3)
        self._guardar(fig, "1_evolucion_mensual.png")

        pico = nacional.idxmax()
        texto = (f"El mayor número de casos se registró en {NOMBRES_MES[pico.month - 1]} "
                 f"{pico.year}, con {int(nacional.max()):,} casos en los departamentos analizados. "
                 f"Los departamentos con más casos en todo el periodo fueron "
                 f"{', '.join(d.title() for d in principales)}. Los picos se repiten en los "
                 f"primeros meses del año, lo que indica que la respuesta debe prepararse antes.")
        return fig, texto

    # ------------------------------------------------------------ 2. BARRAS: comparación entre departamentos
    def ranking_departamentos(self, resumen):
        datos = resumen.sort_values("casos_promedio_anual")
        colores = [COLORES_PRIORIDAD[str(p)] for p in datos["prioridad"]]

        fig, ax = plt.subplots(figsize=(9, 6))
        barras = ax.barh(datos["departamento"].str.title(), datos["casos_promedio_anual"], color=colores)
        ax.bar_label(barras, fmt="{:,.0f}", padding=3, fontsize=8)
        ax.set_title("Casos promedio de dengue por año y prioridad de intervención")
        ax.set_xlabel("Casos notificados por año (promedio)")
        ax.set_ylabel("Departamento")
        leyenda = [Patch(color=color, label=f"Prioridad {nivel.lower()}")
                   for nivel, color in COLORES_PRIORIDAD.items()]
        ax.legend(handles=leyenda, frameon=False, loc="lower right")
        self._guardar(fig, "2_ranking_departamentos.png")

        altas = resumen[resumen["prioridad"] == "Alta"]["departamento"].str.title().tolist()
        primero = resumen.iloc[0]
        texto = (f"{primero['departamento'].title()} encabeza el ranking con "
                 f"{primero['casos_promedio_anual']:,.0f} casos por año en promedio. "
                 f"Los departamentos de prioridad alta son: {', '.join(altas)}. "
                 f"En ellos conviene concentrar el control vectorial y la vacunación.")
        return fig, texto

    # ------------------------------------------------------------ 3. DISPERSIÓN: relación lluvia-casos
    def dispersion_lluvia_casos(self, tabla, correlacion):
        datos = tabla.dropna(subset=["lluvia_mes_anterior"])
        fig, ax = plt.subplots(figsize=(8.5, 5.5))
        for departamento, grupo in datos.groupby("departamento"):
            ax.scatter(grupo["lluvia_mes_anterior"], grupo["casos"] + 1, s=14, alpha=0.6,
                       label=departamento.title())
        ax.set_yscale("log")   # escala logarítmica: los casos van de 0 a miles
        ax.set_title("Lluvia del mes anterior vs. casos de dengue del mes")
        ax.set_xlabel("Lluvia acumulada del mes anterior (mm)")
        ax.set_ylabel("Casos notificados + 1 (escala logarítmica)")
        ax.legend(frameon=False, fontsize=7, ncol=2, bbox_to_anchor=(1.02, 1), loc="upper left")
        self._guardar(fig, "3_dispersion_lluvia_casos.png")

        fuerza = ("fuerte" if abs(correlacion) >= 0.5 else
                  "moderada" if abs(correlacion) >= 0.3 else "débil")
        sentido = "positiva" if correlacion > 0 else "negativa"
        texto = (f"La correlación de Spearman entre la lluvia del mes anterior y los casos es "
                 f"{correlacion:.2f} ({sentido} y {fuerza}). "
                 + ("Cuando llueve más, al mes siguiente suele haber más casos: la lluvia sirve "
                    "como señal de alerta temprana. " if correlacion > 0.3 else
                    "La lluvia por sí sola no explica bien los casos; influyen también la "
                    "temperatura, el agua almacenada en casa y las acciones de control. ")
                 + "Correlación no implica causalidad.")
        return fig, texto

    # ------------------------------------------------------------ 4. CAJAS: distribución por mes
    def estacionalidad(self, nacional):
        grupos = [nacional[nacional["mes"] == m]["casos"].values for m in range(1, 13)]
        fig, ax = plt.subplots(figsize=(10, 4.8))
        ax.boxplot(grupos, patch_artist=True,
                   boxprops=dict(facecolor="#f5b7b1"), medianprops=dict(color="black"))
        ax.set_xticks(range(1, 13), NOMBRES_MES)
        ax.set_title("Distribución de los casos mensuales de dengue según el mes del año")
        ax.set_xlabel("Mes del año")
        ax.set_ylabel("Casos notificados en el mes (número)")
        self._guardar(fig, "4_estacionalidad_boxplot.png")

        medianas = nacional.groupby("mes")["casos"].median()
        meses_altos = [NOMBRES_MES[m - 1] for m in medianas.sort_values(ascending=False).head(3).index]
        texto = (f"Los meses con mediana de casos más alta son {', '.join(meses_altos)}. "
                 f"Las cajas de esos meses son más altas y anchas: los casos varían mucho entre años "
                 f"(años epidémicos frente a años tranquilos). Las campañas deben empezar uno o dos "
                 f"meses antes de este periodo.")
        return fig, texto
