"""Utilidades de geometria: curvas, tubos, petalos y normales."""

from __future__ import annotations

import math

import numpy as np

TAU = math.tau


def rgb(color) -> np.ndarray:
    return np.asarray(color, dtype=np.float32)


def normalizar(v: np.ndarray) -> np.ndarray:
    return v / np.maximum(np.linalg.norm(v, axis=-1, keepdims=True), 1e-9)


def suavizar(lo: float, hi: float, x):
    x = np.clip((x - lo) / (hi - lo), 0.0, 1.0)
    return x * x * (3.0 - 2.0 * x)


def mezclar(a, b, t):
    return a + (b - a) * np.asarray(t)[..., None]


def degradado(paradas, t) -> np.ndarray:
    """Interpola una lista de colores equiespaciados en t (0..1)."""
    paradas = np.asarray(paradas, float)
    x = np.linspace(0, 1, len(paradas))
    return np.stack([np.interp(t, x, paradas[:, k]) for k in range(3)], axis=-1)


def bezier(puntos, n: int) -> np.ndarray:
    p = np.asarray(puntos, float)
    t = np.linspace(0, 1, n)[:, None]
    return ((1 - t) ** 3 * p[0] + 3 * t * (1 - t) ** 2 * p[1]
            + 3 * t**2 * (1 - t) * p[2] + t**3 * p[3])


def longitud(curva: np.ndarray) -> float:
    return float(np.linalg.norm(np.diff(curva, axis=0), axis=1).sum())


def remuestrear(curva: np.ndarray, n: int) -> np.ndarray:
    pasos = np.concatenate([[0], np.cumsum(np.linalg.norm(np.diff(curva, axis=0), axis=1))])
    destino = np.linspace(0, pasos[-1], n)
    return np.stack([np.interp(destino, pasos, curva[:, k]) for k in range(3)], axis=1)


def normales(malla: np.ndarray) -> np.ndarray:
    return normalizar(np.cross(np.gradient(malla, axis=0), np.gradient(malla, axis=1)))


def marco(eje: np.ndarray, giro: float) -> np.ndarray:
    """Base ortonormal (lado, eje, otro) para orientar una flor hacia `eje`."""
    ref = np.array([0.0, 0.0, 1.0]) if abs(eje[1]) > 0.9 else np.array([0.0, 1.0, 0.0])
    lado = normalizar(np.cross(ref, eje))
    otro = np.cross(lado, eje)
    c, s = math.cos(giro), math.sin(giro)
    return np.stack([c * lado + s * otro, eje, c * otro - s * lado])


def tubo(curva: np.ndarray, radio, paso: float) -> tuple[np.ndarray, np.ndarray]:
    """Superficie tubular. `radio` admite un perfil a lo largo de la curva."""
    n = max(4, int(longitud(curva) / paso) + 1)
    centro = remuestrear(curva, n)
    perfil = np.atleast_1d(radio)
    r = np.interp(np.linspace(0, 1, n), np.linspace(0, 1, len(perfil)), perfil)
    m = max(6, int(TAU * r.max() / paso) + 1)
    tangente = normalizar(np.gradient(centro, axis=0))
    lado = normalizar(np.cross(tangente, [0.31, 0.22, 0.92]))
    arriba = np.cross(lado, tangente)
    a = np.linspace(0, TAU, m, endpoint=False)[None, :, None]
    nrm = lado[:, None] * np.cos(a) + arriba[:, None] * np.sin(a)
    return centro[:, None] + nrm * r[:, None, None], nrm


def petalo(s, u, nodos, angulos, largo, semiancho, r0, abrazo=2.0):
    """Petalo como lamina curvada alrededor del eje Y de la flor.

    `angulos` (grados desde la vertical en cada nodo de s) define la curva del
    petalo de base a punta: 0 sube recto, 90 sale horizontal, >90 cae.
    `s` puede ser 2D para redondear la punta; `semiancho` es longitud de arco.
    """
    fino = np.linspace(0, 1, 160)
    alfa = np.radians(np.interp(fino, nodos, angulos))
    alfa = np.convolve(np.pad(alfa, 12, mode="edge"), np.ones(25) / 25, mode="valid")
    dr, dy = np.sin(alfa), np.cos(alfa)
    paso = largo / (len(fino) - 1)
    r = r0 + paso * np.concatenate([[0], np.cumsum((dr[1:] + dr[:-1]) / 2)])
    y = paso * np.concatenate([[0], np.cumsum((dy[1:] + dy[:-1]) / 2)])
    radio, alto = np.interp(s, fino, r), np.interp(s, fino, y)
    giro = np.clip(semiancho * u / np.maximum(radio, 0.03), -abrazo, abrazo)
    return radio, alto, giro
