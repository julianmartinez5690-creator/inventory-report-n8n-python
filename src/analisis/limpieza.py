"""Limpieza de datos: funciones pequeñas que se pueden probar una por una.

Principios (ver nota de Obsidian "Proceso de análisis de datos"):
- Nunca modificar los datos crudos: cada función devuelve una COPIA.
- Nada se borra en silencio: cada paso devuelve también un registro de lo que hizo.
"""

from __future__ import annotations

import re
import unicodedata

import pandas as pd


def normalizar_texto(valor: object) -> object:
    """Quita espacios extra y acentos, y pasa a minúsculas.

    "  Juan  Pérez " -> "juan perez". Los valores vacíos (NaN) se respetan.
    """
    if pd.isna(valor):
        return valor
    texto = unicodedata.normalize("NFKD", str(valor))
    texto = "".join(c for c in texto if not unicodedata.combining(c))
    return re.sub(r"\s+", " ", texto).strip().lower()


def limpiar_monto(valor: object) -> float:
    """Convierte "$1,250.50" o "1250.5" a número. Si no se puede, devuelve NaN."""
    if pd.isna(valor):
        return float("nan")
    texto = str(valor).replace("$", "").replace(",", "").strip()
    try:
        return float(texto)
    except ValueError:
        return float("nan")


def limpiar_ventas(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, int]]:
    """Limpia una tabla de ventas con columnas:
    fecha, ticket, cliente, producto, cantidad, precio_unitario.

    Devuelve (tabla_limpia, registro). El registro cuenta cuántas filas
    se quitaron y por qué, para ponerlo en el informe al cliente.
    """
    registro: dict[str, int] = {"filas_iniciales": len(df)}
    datos = df.copy()

    # 1) Tipos correctos
    datos["fecha"] = pd.to_datetime(datos["fecha"], errors="coerce")
    datos["precio_unitario"] = datos["precio_unitario"].map(limpiar_monto)
    datos["cantidad"] = pd.to_numeric(datos["cantidad"], errors="coerce")
    datos["cliente"] = datos["cliente"].map(normalizar_texto)
    datos["producto"] = datos["producto"].map(normalizar_texto)

    # 2) Duplicados exactos (después de normalizar el texto)
    #    OJO: si el sistema del cliente permite dos renglones idénticos legítimos en un
    #    mismo ticket, primero hay que pedir un ID de renglón. Revisar con el cliente
    #    cuántos duplicados salieron antes de quitarlos.
    antes = len(datos)
    datos = datos.drop_duplicates()
    registro["duplicados_quitados"] = antes - len(datos)

    # 3) Filas sin fecha o sin monto válido
    antes = len(datos)
    datos = datos.dropna(subset=["fecha", "cantidad", "precio_unitario"])
    registro["sin_fecha_o_monto"] = antes - len(datos)

    # 4) Valores imposibles: cantidades o precios menores o iguales a cero.
    #    (Las devoluciones, si existen, deberían venir en otra tabla.)
    antes = len(datos)
    datos = datos[(datos["cantidad"] > 0) & (datos["precio_unitario"] > 0)]
    registro["valores_imposibles"] = antes - len(datos)

    datos["importe"] = datos["cantidad"] * datos["precio_unitario"]
    registro["filas_finales"] = len(datos)
    return datos.reset_index(drop=True), registro
