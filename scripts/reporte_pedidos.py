"""Reporte de pedidos: qué productos resurtir y cuántos.

Recibe el archivo de ventas de CUALQUIER cliente (CSV o Excel, columnas en
cualquier orden y con nombres distintos) y genera:
  - reports/pedidos_<fecha>.xlsx  -> tabla para el dueño
  - reports/pedidos_<fecha>.html  -> el mismo reporte listo para mandar por correo
  - un resumen en JSON en la pantalla (lo leerá n8n después)

Uso (desde la carpeta analisis-datos, con el .venv activo):
    python scripts/reporte_pedidos.py data/ejemplo/ventas_ejemplo.csv
    python scripts/reporte_pedidos.py ventas.xlsx --dias-entrega 5 --inventario existencias.csv

Es lo mismo que hiciste a mano en el notebook, pero en orden y sin tocar nada:
leer -> reconocer columnas -> limpiar -> ABC -> punto de reorden -> reporte.
"""

from __future__ import annotations

import argparse
import json
import math
import sys
from datetime import date
from pathlib import Path

import pandas as pd

# Para poder importar nuestro "motor" de src/analisis sin instalar nada extra
RAIZ = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(RAIZ / "src"))

from analisis.columnas import reconocer_columnas  # noqa: E402
from analisis.inventario import clasificar_abc, punto_de_reorden  # noqa: E402
from analisis.limpieza import limpiar_ventas, normalizar_texto  # noqa: E402


# ---------------------------------------------------------------- 1. Leer
def leer_archivo(ruta: Path) -> pd.DataFrame:
    """Lee CSV o Excel. Si el CSV viene de Excel en Windows (acentos raros), reintenta."""
    if ruta.suffix.lower() in {".xlsx", ".xls"}:
        return pd.read_excel(ruta)
    for codificacion in ("utf-8-sig", "latin-1"):
        try:
            # sep=None deja que pandas adivine si separa con coma, punto y coma o tabulador
            return pd.read_csv(ruta, sep=None, engine="python", encoding=codificacion)
        except UnicodeDecodeError:
            continue
    raise ValueError(f"No pude leer {ruta}")


# ------------------------------------------------ 4. Demanda diaria con ceros
def demanda_diaria(ventas: pd.DataFrame) -> pd.DataFrame:
    """Tabla: una fila por DÍA del calendario, una columna por producto.

    Importante: los días en que un producto no se vendió valen 0. En el notebook
    usamos solo los días con venta, y eso hace que la variación salga más baja
    de lo real (y el colchón de seguridad quede corto).
    """
    tabla = ventas.pivot_table(
        index=ventas["fecha"].dt.normalize(), columns="producto", values="cantidad", aggfunc="sum"
    )
    calendario = pd.date_range(tabla.index.min(), tabla.index.max(), freq="D")
    return tabla.reindex(calendario).fillna(0)


# --------------------------------------------- 5. Cuánto y cuándo pedir
def calcular_pedidos(ventas, dias_entrega, nivel_servicio, dias_cobertura, existencias):
    abc = clasificar_abc(ventas)
    diaria = demanda_diaria(ventas)

    filas = []
    for producto in abc["producto"]:
        r = punto_de_reorden(diaria[producto], dias_entrega, nivel_servicio)
        fila = {
            "producto": producto,
            "clase": abc.loc[abc["producto"] == producto, "clase"].iloc[0],
            "venta_diaria": round(r["demanda_promedio"], 1),
            "colchon_seguridad": math.ceil(r["stock_seguridad"]),
            "pedir_cuando_queden": math.ceil(r["punto_reorden"]),
        }
        if existencias is not None:
            existencia = existencias.get(producto)
            fila["existencia"] = existencia
            if existencia is None:
                fila["accion"] = "Sin dato de existencia"
                fila["cantidad_sugerida"] = None
            elif existencia <= fila["pedir_cuando_queden"]:
                # Pedir lo que falta para llegar al punto de reorden + N días de venta
                objetivo = r["punto_reorden"] + r["demanda_promedio"] * dias_cobertura
                fila["accion"] = "PEDIR YA"
                fila["cantidad_sugerida"] = math.ceil(objetivo - existencia)
            else:
                fila["accion"] = "OK"
                fila["cantidad_sugerida"] = 0
        filas.append(fila)
    return pd.DataFrame(filas)


def leer_existencias(ruta: Path | None) -> dict[str, float] | None:
    """Archivo opcional con dos columnas: producto y existencia (piezas en tienda)."""
    if ruta is None:
        return None
    df = leer_archivo(ruta)
    df.columns = [normalizar_texto(c) for c in df.columns]
    col_prod = next(c for c in df.columns if c in {"producto", "articulo", "item", "descripcion"})
    col_exis = next(c for c in df.columns if c in {"existencia", "existencias", "stock", "inventario", "cantidad"})
    return dict(zip(df[col_prod].map(normalizar_texto), pd.to_numeric(df[col_exis], errors="coerce")))


# ------------------------------------------------------------ 6. Reporte
# Misma paleta que la plantilla "Cotización Inteligente"
AZUL, NARANJA, GRIS_FONDO, GRIS_LINEA, TEXTO, TEXTO_SUAVE = "#14213D", "#FCA311", "#F7F7F7", "#E5E5E5", "#2B2B2B", "#666666"
FUENTE = "Lato,Arial,Helvetica,sans-serif"
COLOR_CLASE = {"A": (AZUL, "#FFFFFF"), "B": (NARANJA, AZUL), "C": (GRIS_LINEA, TEXTO)}


def _etiqueta(texto: str, fondo: str, letra: str) -> str:
    return (
        f'<span style="display:inline-block;padding:2px 10px;border-radius:12px;'
        f'background:{fondo};color:{letra};font-size:12px;font-weight:bold">{texto}</span>'
    )


def html_correo(pedidos: pd.DataFrame, dias_entrega: float, hoy: str) -> str:
    """Correo con estilos 'en línea' (inline): Gmail y Outlook ignoran casi todo el CSS
    de <style>, por eso cada etiqueta lleva su propio style=. Ancho máximo 600 px."""
    tiene_existencias = "accion" in pedidos
    urgentes = pedidos[pedidos["accion"] == "PEDIR YA"] if tiene_existencias else pedidos.iloc[0:0]

    celda = f"padding:10px 12px;border-bottom:1px solid {GRIS_LINEA};font-size:14px;color:{TEXTO}"
    cabeza = f"padding:10px 12px;font-size:12px;color:#FFFFFF;background:{AZUL};text-align:left"

    # Bloque 1: lo urgente, arriba y en grande
    if len(urgentes):
        filas = "".join(
            f'<tr><td style="{celda}"><b>{p.producto.capitalize()}</b></td>'
            f'<td style="{celda};text-align:right">{int(p.existencia)}</td>'
            f'<td style="{celda};text-align:right"><b>{int(p.cantidad_sugerida)} pzas</b></td></tr>'
            for p in urgentes.itertuples()
        )
        bloque_urgente = f"""
        <h3 style="margin:24px 0 8px;font-size:16px;color:{AZUL};border-left:4px solid {NARANJA};padding-left:10px">Pedir esta semana</h3>
        <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse">
          <tr><th style="{cabeza}">Producto</th><th style="{cabeza};text-align:right">Tienes</th>
              <th style="{cabeza};text-align:right">Pedir</th></tr>{filas}
        </table>"""
    else:
        bloque_urgente = '<p style="font-size:15px;color:{AZUL}"><b>Todo en orden:</b> no hace falta pedir nada esta semana.</p>'

    # Bloque 2: todos los productos, para consulta
    filas = ""
    for p in pedidos.itertuples():
        fondo, letra = COLOR_CLASE[p.clase]
        estado = ""
        if tiene_existencias:
            estado = _etiqueta("Pedir", NARANJA, AZUL) if p.accion == "PEDIR YA" else _etiqueta("OK", GRIS_LINEA, TEXTO_SUAVE)
            estado = f'<td style="{celda};text-align:center">{estado}</td>'
        filas += (
            f'<tr><td style="{celda}">{p.producto.capitalize()}</td>'
            f'<td style="{celda};text-align:center">{_etiqueta(p.clase, fondo, letra)}</td>'
            f'<td style="{celda};text-align:right">{p.venta_diaria:g}</td>'
            f'<td style="{celda};text-align:right">{p.pedir_cuando_queden}</td>{estado}</tr>'
        )
    col_estado = f'<th style="{cabeza};text-align:center">Estado</th>' if tiene_existencias else ""

    return f"""<!doctype html><html><body style="margin:0;padding:0;background:{GRIS_FONDO}">
<table width="100%" cellpadding="0" cellspacing="0" style="background:{GRIS_FONDO};padding:24px 0"><tr><td align="center">
<table width="600" cellpadding="0" cellspacing="0" style="max-width:600px;width:100%;background:#FFFFFF;border-radius:8px;font-family:{FUENTE}">
  <tr><td style="background:{AZUL};padding:24px 28px;border-radius:8px 8px 0 0;border-bottom:4px solid {NARANJA}">
    <div style="font-size:13px;color:{NARANJA};font-weight:bold">Reporte semanal · {hoy}</div>
    <div style="font-size:22px;color:#FFFFFF;font-weight:bold;margin-top:4px">Reporte de pedidos</div>
  </td></tr>
  <tr><td style="padding:20px 28px 8px">
    <table width="100%" cellpadding="0" cellspacing="0"><tr>
      <td style="background:{NARANJA};border-radius:6px;padding:14px;text-align:center;width:50%">
        <div style="font-size:28px;font-weight:bold;color:{AZUL}">{len(urgentes)}</div>
        <div style="font-size:12px;color:{AZUL}">productos por pedir</div></td>
      <td style="width:12px"></td>
      <td style="background:{GRIS_FONDO};border:1px solid {GRIS_LINEA};border-radius:6px;padding:14px;text-align:center;width:50%">
        <div style="font-size:28px;font-weight:bold;color:{AZUL}">{dias_entrega:g} días</div>
        <div style="font-size:12px;color:{TEXTO_SUAVE}">tarda el proveedor</div></td>
    </tr></table>
    {bloque_urgente}
    <h3 style="margin:28px 0 8px;font-size:16px;color:{AZUL};border-left:4px solid {NARANJA};padding-left:10px">Todos los productos</h3>
    <table width="100%" cellpadding="0" cellspacing="0" style="border-collapse:collapse">
      <tr><th style="{cabeza}">Producto</th><th style="{cabeza};text-align:center">Clase</th>
          <th style="{cabeza};text-align:right">Venta diaria</th><th style="{cabeza};text-align:right">Pedir al llegar a</th>{col_estado}</tr>
      {filas}
    </table>
    <p style="font-size:12px;color:{TEXTO_SUAVE};line-height:1.5;margin:20px 0 24px">
      <b>Clase A:</b> los que más dinero dejan, nunca deben faltar. <b>B:</b> importancia media. <b>C:</b> poco peso en ventas.<br>
      "Pedir al llegar a" ya incluye un colchón para semanas de más venta, como el regreso a clases.
    </p>
  </td></tr>
</table></td></tr></table></body></html>"""


def guardar_reporte(pedidos, registro, mapa, dias_entrega, carpeta: Path) -> dict:
    carpeta.mkdir(parents=True, exist_ok=True)
    hoy = date.today().isoformat()
    excel = carpeta / f"pedidos_{hoy}.xlsx"
    html = carpeta / f"pedidos_{hoy}.html"

    # El detalle técnico de la limpieza se queda en el Excel (para ti), no en el correo del dueño
    with pd.ExcelWriter(excel) as escritor:
        pedidos.to_excel(escritor, sheet_name="Qué pedir", index=False)
        pd.Series(registro, name="filas").to_excel(escritor, sheet_name="Limpieza")
        pd.Series(mapa, name="columna del cliente").to_excel(escritor, sheet_name="Columnas usadas")

    html.write_text(html_correo(pedidos, dias_entrega, hoy), encoding="utf-8")
    urgentes = pedidos[pedidos["accion"] == "PEDIR YA"] if "accion" in pedidos else pedidos.iloc[0:0]
    return {
        "fecha": hoy,
        "excel": str(excel),
        "html": str(html),
        "productos": len(pedidos),
        "pedir_ya": urgentes["producto"].tolist(),
        "limpieza": registro,
    }


def main() -> None:
    p = argparse.ArgumentParser(description="Reporte de pedidos a partir de ventas.")
    p.add_argument("archivo", type=Path, help="CSV o Excel de ventas del cliente")
    p.add_argument("--dias-entrega", type=float, default=7, help="días que tarda el proveedor (default 7)")
    p.add_argument("--nivel-servicio", type=float, default=0.95, help="0.95 = cubrirse el 95%% de las veces")
    p.add_argument("--dias-cobertura", type=float, default=14, help="días de venta extra que cubre cada pedido")
    p.add_argument("--inventario", type=Path, help="CSV/Excel opcional con producto y existencia")
    p.add_argument("--salida", type=Path, default=RAIZ / "reports")
    args = p.parse_args()

    crudo = leer_archivo(args.archivo)                      # 1. leer
    estandar, mapa = reconocer_columnas(crudo)              # 2. reconocer columnas
    ventas, registro = limpiar_ventas(estandar)             # 3. limpiar
    pedidos = calcular_pedidos(                             # 4-5. ABC y reorden
        ventas, args.dias_entrega, args.nivel_servicio, args.dias_cobertura, leer_existencias(args.inventario)
    )
    # Para el reporte, regresamos los nombres con acentos (la limpieza los quita para comparar)
    nombres = estandar.groupby(estandar["producto"].map(normalizar_texto))["producto"].agg(lambda x: x.mode()[0])
    pedidos["producto"] = pedidos["producto"].map(lambda n: str(nombres.get(n, n)).strip().capitalize())
    resumen = guardar_reporte(pedidos, registro, mapa, args.dias_entrega, args.salida)  # 6. reporte
    print(json.dumps(resumen, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
