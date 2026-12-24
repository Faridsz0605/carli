"""Composicion del bouquet: que flor va donde, tallos en espiral, follaje y lazo."""

from __future__ import annotations

import math

import numpy as np

from .config import CINTA, SEMILLA, Config
from .flores import Nube, boton_lirio, hoja, lazo, lirio, rosa, tallo, tulipan
from .geometria import TAU, bezier, normalizar, suavizar

NUDO = np.array([0.0, -2.05, 0.0])
CENTRO_DOMO = np.array([0.0, -0.10, 0.0])
RADIO_DOMO = 1.56

# REVIEW: distribucion de flores. (tipo, angulo polar, azimut, escala)
# R = rosa, L = lirio, T = tulipan, B = boton de lirio. Polar 0 = cima, 90 = ecuador.
FLORES = (
    ("R", 5, 40, 1.00),
    ("L", 42, 0, 0.90), ("R", 44, 60, 1.00), ("T", 40, 120, 1.05),
    ("L", 42, 180, 0.90), ("R", 44, 240, 1.00), ("T", 40, 300, 1.05),
    ("T", 74, 18, 1.02), ("R", 82, 54, 1.00), ("L", 79, 92, 0.88), ("R", 82, 129, 0.98),
    ("T", 74, 163, 1.02), ("R", 82, 200, 1.00), ("T", 74, 233, 1.00), ("L", 79, 268, 0.90),
    ("R", 82, 305, 0.98), ("L", 80, 342, 0.86),
    ("B", 24, 90, 0.84), ("B", 25, 210, 0.82), ("B", 62, 38, 0.78), ("B", 62, 215, 0.78),
)
HOJAS_COLLAR = 20


def _direccion(polar: float, azimut: float) -> np.ndarray:
    p, a = math.radians(polar), math.radians(azimut)
    return np.array([math.sin(p) * math.sin(a), math.cos(p), math.sin(p) * math.cos(a)])


def _tallo_espiral(nube: Nube, cfg: Config, base: np.ndarray, eje: np.ndarray, orden: int, total: int):
    """Tallo que baja de la flor, cruza el nudo y abre en abanico por debajo."""
    a = math.atan2(base[0], base[2])
    r = 0.24 * math.sqrt((orden + 0.7) / total)
    cruce = NUDO + np.array([r * math.sin(a + 1.1), 0.0, r * math.cos(a + 1.1)])
    arriba = bezier([base, base - eje * 0.7, cruce + (cruce - NUDO) * 0.5 + (0, 0.9, 0), cruce], 40)
    caida = normalizar(arriba[-1] - arriba[-4])
    largo = 1.42 + 0.16 * math.sin(orden * 2.4)
    abre = np.array([math.sin(a + 2.6), 0.0, math.cos(a + 2.6)]) * (0.30 + 0.9 * r)
    abajo = bezier([cruce, cruce + caida * 0.4, cruce + abre * 0.6 + (0, -0.9, 0),
                    cruce + abre + (0, -largo, 0)], 30)
    tallo(nube, cfg, np.concatenate([arriba, abajo[1:]]), 0.050)


def armar(cfg: Config, paso: float) -> tuple[np.ndarray, ...]:
    """Construye la nube completa con separacion `paso` entre puntos."""
    rng = np.random.default_rng(SEMILLA)
    nube = Nube(paso)
    for orden, (tipo, polar, azimut, escala) in enumerate(FLORES):
        eje = normalizar(_direccion(polar, azimut) + rng.uniform(-0.07, 0.07, 3) + (0, 0.10, 0))
        lugar = CENTRO_DOMO + _direccion(polar, azimut) * RADIO_DOMO * (1, 0.86, 1)
        if tipo == "R":
            base = lugar - eje * 0.12
            rosa(nube, cfg, base, eje, rng, escala)
        elif tipo == "L":
            base = lugar - eje * 0.22
            lirio(nube, cfg, base, eje, rng, escala)
        elif tipo == "T":
            # Mas erguido y hacia afuera: se ve de perfil, no de punta.
            eje = normalizar(eje + (0, 1.15 * math.sin(math.radians(polar)), 0))
            base = lugar * (1.10, 1, 1.10) - eje * 0.62
            tulipan(nube, cfg, base, eje, rng, escala)
        else:
            base = lugar - eje * 0.10
            boton_lirio(nube, cfg, base, eje, rng, escala)
        _tallo_espiral(nube, cfg, base, eje, orden, len(FLORES))

    for k in range(HOJAS_COLLAR):
        a = TAU * k / HOJAS_COLLAR + rng.uniform(-0.12, 0.12)
        fuera = np.array([math.sin(a), 0.0, math.cos(a)])
        alcance, sube = rng.uniform(1.80, 2.25), rng.uniform(-0.95, -0.35)
        curva = bezier([NUDO + fuera * 0.18 + (0, 0.1, 0), NUDO + fuera * 0.55 + (0, 0.9, 0),
                        fuera * alcance * 0.75 + (0, sube + 0.25, 0),
                        fuera * alcance + (0, sube - rng.uniform(0.0, 0.35), 0)], 40)
        hoja(nube, cfg, curva, rng.uniform(0.17, 0.25), rng, lanza=k % 3 != 0)
    # Hojas entre flores: tapan huecos del domo.
    for k in range(22):
        d = _direccion(18 + 62 * ((k * 0.618) % 1.0), 137.5 * k + 20)
        fin = CENTRO_DOMO + d * (1.96 + rng.uniform(-0.1, 0.12)) * (1, 0.88, 1)
        curva = bezier([d * 0.4, d * 0.9, d * 1.4 + (0, 0.05, 0), fin], 30)
        hoja(nube, cfg, curva, rng.uniform(0.15, 0.20), rng, lanza=k % 2 == 0)
    lazo(nube, cfg, NUDO, 0.36)

    pos, nrm, color, material = nube.compilar()
    # Oclusion fija: el interior del domo recibe menos luz.
    radio = np.linalg.norm((pos - CENTRO_DOMO.astype(np.float32)) / np.float32([1, 0.92, 1]), axis=1)
    hueco = 0.34 + 0.66 * suavizar(1.02, 1.88, radio)
    hueco = np.where((pos[:, 1] < NUDO[1] + 0.55) | (material == CINTA), 1.0, hueco)
    return pos, nrm, color * hueco[:, None].astype(np.float32), material
