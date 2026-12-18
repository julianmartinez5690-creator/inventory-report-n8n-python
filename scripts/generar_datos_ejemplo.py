"""Genera datos de VENTAS FICTICIOS para practicar (una papelería inventada).

Incluye errores a propósito (duplicados, montos con "$", cantidades negativas,
fechas vacías y nombres mal escritos) para practicar la limpieza.

Uso (desde la carpeta del proyecto, con el entorno activado):
    python scripts/generar_datos_ejemplo.py
"""

from pathlib import Path

import numpy as np
import pandas as pd

SEMILLA = 42  # misma semilla = mismos datos cada vez (reproducible)
rng = np.random.default_rng(SEMILLA)

productos = {
    "Cuaderno profesional": 45.0,
    "Pluma azul": 12.0,
    "Lápiz": 6.0,
    "Copias (paquete 10)": 15.0,
    "Impresión a color": 8.0,
    "Folder": 4.0,
    "Calculadora": 180.0,
    "Mochila": 450.0,
    "Juego de geometría": 55.0,
    "Cartulina": 9.0,
    "Marcadores (4)": 60.0,
    "Engrapadora": 95.0,
}
nombres = list(productos)
# Popularidad desigual: pocos productos se venden mucho (para que el Pareto tenga sentido).
popularidad = rng.dirichlet(np.ones(len(nombres)) * 0.6)
clientes = [f"Cliente {i:03d}" for i in range(1, 121)] + ["Público general"]
peso_clientes = np.r_[rng.pareto(1.5, 120) + 1, 60.0]
peso_clientes = peso_clientes / peso_clientes.sum()

fechas = pd.date_range("2025-01-01", "2026-11-30", freq="D")
filas = []
ticket = 1000
for dia in fechas:
    # Más venta en agosto-septiembre (regreso a clases) y menos en domingo.
    base = 18 + (14 if dia.month in (8, 9) else 0) - (10 if dia.dayofweek == 6 else 0)
    for _ in range(rng.poisson(base)):
        ticket += 1
        cliente = rng.choice(clientes, p=peso_clientes)
        # Productos distintos dentro de un mismo ticket (sin repetir renglones).
        for producto in rng.choice(nombres, size=int(rng.integers(1, 4)), replace=False, p=popularidad):
            filas.append(
                {
                    "fecha": dia.strftime("%Y-%m-%d"),
                    "ticket": ticket,
                    "cliente": cliente,
                    "producto": producto,
                    "cantidad": int(rng.integers(1, 6)),
                    "precio_unitario": productos[producto],
                }
            )

df = pd.DataFrame(filas)

# --- Errores a propósito ---
# La columna pasa a tipo "object" para poder mezclar números y textos como "$45.00",
# igual que en un Excel real mal capturado (pandas 3 no permite meter texto en una columna numérica).
df["precio_unitario"] = df["precio_unitario"].astype(object)
con_signo = df.sample(frac=0.02, random_state=1).index
df.loc[con_signo, "precio_unitario"] = df.loc[con_signo, "precio_unitario"].map(lambda x: f"${x:,.2f}")
df.loc[df.sample(n=15, random_state=2).index, "cantidad"] = -1
df.loc[df.sample(n=10, random_state=3).index, "fecha"] = None
df.loc[df.sample(n=20, random_state=4).index, "cliente"] = "  cliente 007 "
df = pd.concat([df, df.sample(n=40, random_state=5)], ignore_index=True)  # duplicados

destino = Path(__file__).resolve().parents[1] / "data" / "ejemplo" / "ventas_ejemplo.csv"
destino.parent.mkdir(parents=True, exist_ok=True)
df.to_csv(destino, index=False, encoding="utf-8")
print(f"Guardado: {destino} ({len(df):,} filas)")
