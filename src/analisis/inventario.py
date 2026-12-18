"""Inventario: clasificación ABC y punto de reorden.

Ver nota de Obsidian "Análisis de ventas, clientes e inventario".
"""

from __future__ import annotations

import math

import pandas as pd
from scipy.stats import norm


def clasificar_abc(
    df: pd.DataFrame,
    columna: str = "producto",
    valor: str = "importe",
    corte_a: float = 0.80,
    corte_b: float = 0.95,
) -> pd.DataFrame:
    """Clasifica productos en A, B o C según su % acumulado del valor.

    Los cortes NO son una regla fija: se eligen con el negocio y se dicen en el informe.
    Un producto es A si, ANTES de sumarlo, el acumulado aún no llegaba a `corte_a`
    (así el producto que cruza el 80 % también queda en A).
    """
    tabla = (
        df.groupby(columna, as_index=False)[valor]
        .sum()
        .sort_values(valor, ascending=False, ignore_index=True)
    )
    tabla["pct"] = tabla[valor] / tabla[valor].sum()
    tabla["pct_acumulado"] = tabla["pct"].cumsum()
    acumulado_previo = tabla["pct_acumulado"] - tabla["pct"]
    tabla["clase"] = "C"
    tabla.loc[acumulado_previo < corte_b, "clase"] = "B"
    tabla.loc[acumulado_previo < corte_a, "clase"] = "A"
    return tabla


def punto_de_reorden(
    demanda_diaria: pd.Series,
    dias_entrega: float,
    nivel_servicio: float = 0.95,
) -> dict[str, float]:
    """ROP = demanda promedio x días de entrega + stock de seguridad.
    SS  = z x desviación de la demanda diaria x raíz(días de entrega).

    Supuestos (decirlos al cliente): demanda estable y aproximadamente normal,
    días de entrega fijos. `demanda_diaria` debe incluir los días SIN venta (ceros).
    """
    if not 0 < nivel_servicio < 1:
        raise ValueError("nivel_servicio debe estar entre 0 y 1")
    z = float(norm.ppf(nivel_servicio))
    promedio = float(demanda_diaria.mean())
    desviacion = float(demanda_diaria.std(ddof=1))
    stock_seguridad = z * desviacion * math.sqrt(dias_entrega)
    return {
        "z": z,
        "demanda_promedio": promedio,
        "desviacion": desviacion,
        "stock_seguridad": stock_seguridad,
        "punto_reorden": promedio * dias_entrega + stock_seguridad,
    }
