"""Reconocer columnas sin importar el orden ni cómo las nombró el cliente.

Problema: un cliente manda "Fecha, Artículo, Piezas, Precio", otro manda
"PRODUCTO, Total, Cant., Día". El análisis siempre necesita los mismos nombres.

Solución: una lista de SINÓNIMOS por cada columna que necesitamos. Se normaliza
cada encabezado (minúsculas, sin acentos, sin símbolos) y se busca en la lista.
Si a un cliente nuevo no se le reconoce una columna, se agrega su nombre aquí.
"""

from __future__ import annotations

import re

import pandas as pd

from analisis.limpieza import normalizar_texto

# Nombre que usa nuestro código  ->  formas en que lo puede escribir un cliente
SINONIMOS: dict[str, list[str]] = {
    "fecha": ["fecha", "dia", "date", "fecha venta", "fecha de venta", "fecha pedido", "fecha de pedido"],
    "producto": ["producto", "articulo", "item", "descripcion", "concepto", "sku", "nombre producto", "product"],
    "cantidad": ["cantidad", "cant", "piezas", "pzas", "unidades", "qty", "quantity", "cantidad vendida"],
    "precio_unitario": ["precio unitario", "precio", "precio u", "p unitario", "costo unitario", "price", "unit price"],
    "importe": ["importe", "total", "monto", "subtotal", "venta", "total venta", "amount"],
    "cliente": ["cliente", "nombre cliente", "customer", "comprador"],
    "ticket": ["ticket", "folio", "nota", "pedido", "orden", "no pedido", "num pedido", "factura"],
}

OBLIGATORIAS = ["fecha", "producto", "cantidad"]


def _limpiar_encabezado(nombre: object) -> str:
    """ "Precio_Unitario ($)" -> "precio unitario" """
    texto = normalizar_texto(nombre)
    texto = re.sub(r"[^a-z0-9]+", " ", str(texto))
    return texto.strip()


def reconocer_columnas(df: pd.DataFrame) -> tuple[pd.DataFrame, dict[str, str]]:
    """Renombra las columnas del cliente a nuestros nombres estándar.

    Devuelve (tabla_renombrada, mapa) donde mapa dice qué columna original
    se usó para cada una, para poder revisarlo y ponerlo en el informe.
    Lanza un error claro si falta algo indispensable.
    """
    mapa: dict[str, str] = {}
    usadas: set[str] = set()
    for estandar, opciones in SINONIMOS.items():
        for original in df.columns:
            if original in usadas:
                continue
            if _limpiar_encabezado(original) in opciones:
                mapa[estandar] = original
                usadas.add(original)
                break

    faltan = [c for c in OBLIGATORIAS if c not in mapa]
    if "precio_unitario" not in mapa and "importe" not in mapa:
        faltan.append("precio_unitario o importe")
    if faltan:
        raise ValueError(
            f"No encontré estas columnas: {faltan}. Columnas del archivo: {list(df.columns)}. "
            "Agrega el nombre que usa el cliente en SINONIMOS (src/analisis/columnas.py)."
        )

    datos = df.rename(columns={original: estandar for estandar, original in mapa.items()})
    datos = datos[list(mapa.keys())].copy()

    # Si el cliente solo trae el total del renglón, sacamos el precio: total / cantidad
    if "precio_unitario" not in datos.columns:
        cantidad = pd.to_numeric(datos["cantidad"], errors="coerce")
        total = datos["importe"].map(_a_numero)
        datos["precio_unitario"] = total / cantidad
    # Columnas opcionales: si no vienen, se rellenan para que la limpieza funcione igual
    for opcional in ["cliente", "ticket"]:
        if opcional not in datos.columns:
            datos[opcional] = "sin dato"
    # El importe se recalcula siempre en la limpieza (cantidad x precio)
    datos = datos.drop(columns=["importe"], errors="ignore")
    return datos, mapa


def _a_numero(valor: object) -> float:
    from analisis.limpieza import limpiar_monto

    return limpiar_monto(valor)
