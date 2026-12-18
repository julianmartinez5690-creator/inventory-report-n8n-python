"""Pronósticos de referencia y métricas de error.

Regla (Hyndman): todo modelo se compara contra el ingenuo y el ingenuo estacional.
Ver nota de Obsidian "Pronósticos y cómo medir el error".
"""

from __future__ import annotations

import numpy as np
import pandas as pd


def ingenuo(entrenamiento: pd.Series, horizonte: int) -> np.ndarray:
    """Repite el último valor observado."""
    return np.repeat(entrenamiento.iloc[-1], horizonte).astype(float)


def ingenuo_estacional(entrenamiento: pd.Series, horizonte: int, periodo: int) -> np.ndarray:
    """Repite el valor de la misma temporada anterior (ej. periodo=7 para datos diarios)."""
    ultima_temporada = entrenamiento.iloc[-periodo:].to_numpy(dtype=float)
    repeticiones = int(np.ceil(horizonte / periodo))
    return np.tile(ultima_temporada, repeticiones)[:horizonte]


def mae(real: np.ndarray, pronostico: np.ndarray) -> float:
    return float(np.mean(np.abs(np.asarray(real) - np.asarray(pronostico))))


def rmse(real: np.ndarray, pronostico: np.ndarray) -> float:
    return float(np.sqrt(np.mean((np.asarray(real) - np.asarray(pronostico)) ** 2)))


def mase(real: np.ndarray, pronostico: np.ndarray, entrenamiento: pd.Series, periodo: int = 1) -> float:
    """MAE del pronóstico dividido entre el MAE del ingenuo (estacional) DENTRO del entrenamiento.
    MASE < 1: le gana al ingenuo. MASE > 1: mejor usar el ingenuo.
    """
    y = entrenamiento.to_numpy(dtype=float)
    escala = np.mean(np.abs(y[periodo:] - y[:-periodo]))
    if escala == 0:
        return float("nan")
    return mae(real, pronostico) / float(escala)
