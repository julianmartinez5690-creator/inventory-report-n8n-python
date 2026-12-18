"""Análisis de ventas y clientes: Pareto de productos y RFM de clientes.

Ver nota de Obsidian "Análisis de ventas, clientes e inventario".
"""

from __future__ import annotations

import pandas as pd


def pareto(df: pd.DataFrame, columna: str = "producto", valor: str = "importe") -> pd.DataFrame:
    """Ordena de mayor a menor y calcula el % acumulado.

    Sirve para medir (no suponer) si pocos productos hacen la mayoría del ingreso.
    """
    tabla = (
        df.groupby(columna, as_index=False)[valor]
        .sum()
        .sort_values(valor, ascending=False, ignore_index=True)
    )
    total = tabla[valor].sum()
    tabla["pct"] = tabla[valor] / total
    tabla["pct_acumulado"] = tabla["pct"].cumsum()
    return tabla


def rfm(df: pd.DataFrame, fecha_corte: pd.Timestamp | None = None, grupos: int = 5) -> pd.DataFrame:
    """Calcula Recencia, Frecuencia y Monto por cliente y los califica de 1 a `grupos`.

    - recencia: días desde la última compra hasta la fecha de corte (menos es mejor).
    - frecuencia: número de tickets distintos.
    - monto: suma del importe.

    Las calificaciones se hacen por cuantiles sobre el RANGO (rank) para evitar
    errores cuando hay muchos valores repetidos (por ejemplo, muchos clientes con 1 compra).
    """
    if fecha_corte is None:
        fecha_corte = df["fecha"].max() + pd.Timedelta(days=1)

    tabla = df.groupby("cliente").agg(
        ultima_compra=("fecha", "max"),
        frecuencia=("ticket", "nunique"),
        monto=("importe", "sum"),
    )
    tabla["recencia"] = (fecha_corte - tabla["ultima_compra"]).dt.days

    etiquetas = list(range(1, grupos + 1))
    # Recencia: más reciente = calificación más alta, por eso se invierte el orden.
    tabla["R"] = pd.qcut(tabla["recencia"].rank(method="first", ascending=False), grupos, labels=etiquetas).astype(int)
    tabla["F"] = pd.qcut(tabla["frecuencia"].rank(method="first"), grupos, labels=etiquetas).astype(int)
    tabla["M"] = pd.qcut(tabla["monto"].rank(method="first"), grupos, labels=etiquetas).astype(int)
    tabla["segmento"] = tabla.apply(_segmento, axis=1)
    return tabla.sort_values(["R", "F", "M"], ascending=False)


def _segmento(fila: pd.Series) -> str:
    """Reglas sencillas y explicables. Ajustarlas con el cliente si hace falta."""
    r, f, m = fila["R"], fila["F"], fila["M"]
    if r >= 4 and f >= 4 and m >= 4:
        return "campeones"
    if r >= 4 and f <= 2:
        return "nuevos"
    if r <= 2 and f >= 4:
        return "en riesgo"
    if r <= 2 and f <= 2:
        return "perdidos"
    return "regulares"
