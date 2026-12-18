"""Estadística: resumen robusto, atípicos y comparación de dos grupos.

Ver nota de Obsidian "Estadística para análisis de datos".
"""

from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats


def resumen(serie: pd.Series) -> pd.Series:
    """Media y mediana juntas: si difieren mucho, los datos están sesgados."""
    q1, q3 = serie.quantile([0.25, 0.75])
    return pd.Series(
        {
            "n": serie.count(),
            "media": serie.mean(),
            "mediana": serie.median(),
            "desv_estandar": serie.std(ddof=1),
            "q1": q1,
            "q3": q3,
            "ric": q3 - q1,
            "min": serie.min(),
            "max": serie.max(),
        }
    )


def atipicos_tukey(serie: pd.Series, k: float = 1.5) -> pd.Series:
    """Marca como atípico lo que queda fuera de [Q1 - k*RIC, Q3 + k*RIC].
    Devuelve True/False por fila. Revisar los atípicos, no borrarlos a ciegas.
    """
    q1, q3 = serie.quantile([0.25, 0.75])
    ric = q3 - q1
    return (serie < q1 - k * ric) | (serie > q3 + k * ric)


def intervalo_media(serie: pd.Series, confianza: float = 0.95) -> tuple[float, float]:
    """Intervalo de confianza para la media con la distribución t."""
    datos = serie.dropna()
    n = len(datos)
    error = stats.sem(datos)
    t = stats.t.ppf((1 + confianza) / 2, df=n - 1)
    return float(datos.mean() - t * error), float(datos.mean() + t * error)


def comparar_dos_grupos(a: pd.Series, b: pd.Series) -> dict[str, float]:
    """Compara dos grupos (por ejemplo, ticket promedio entre semana vs fin de semana).

    - t de Welch: no supone varianzas iguales.
    - Mann-Whitney: alternativa cuando los datos están muy sesgados.
    - Tamaño del efecto: diferencia de medias y d de Cohen.
    Recordatorio ASA: el valor p NO es la probabilidad de que la hipótesis sea cierta
    y NO mide qué tan grande es la diferencia.
    """
    a, b = a.dropna(), b.dropna()
    welch = stats.ttest_ind(a, b, equal_var=False)
    mann = stats.mannwhitneyu(a, b, alternative="two-sided")
    desv_comb = np.sqrt((a.var(ddof=1) + b.var(ddof=1)) / 2)
    return {
        "media_a": float(a.mean()),
        "media_b": float(b.mean()),
        "diferencia": float(a.mean() - b.mean()),
        "d_cohen": float((a.mean() - b.mean()) / desv_comb) if desv_comb > 0 else float("nan"),
        "p_welch": float(welch.pvalue),
        "p_mann_whitney": float(mann.pvalue),
    }
