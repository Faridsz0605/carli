"""Nube de puntos 3D: posicion, normal, color y material."""

from __future__ import annotations

import numpy as np


class Nube:
    """Acumula puntos con normal, color base y material."""

    def __init__(self, paso: float):
        self.paso = paso
        self._partes: list[tuple[np.ndarray, ...]] = []

    def agregar(self, pos, nrm, color, material: int, sombra=1.0) -> None:
        pos = np.asarray(pos, np.float32)
        color = np.broadcast_to(np.asarray(color, np.float32), pos.shape)
        sombra = np.broadcast_to(np.asarray(sombra, np.float32), pos.shape[:-1])
        nrm = np.broadcast_to(np.asarray(nrm, np.float32), pos.shape)
        pos, nrm = pos.reshape(-1, 3), nrm.reshape(-1, 3)
        color = (color * sombra[..., None]).reshape(-1, 3)
        self._partes.append((pos, nrm, color, np.full(len(pos), material, np.int8)))

    def compilar(self) -> tuple[np.ndarray, ...]:
        """Devuelve (posicion, normal, color, material) concatenados."""
        return tuple(np.concatenate(campo) for campo in zip(*self._partes))

    def rejilla(self, largo: float, ancho: float) -> tuple[np.ndarray, np.ndarray]:
        s = np.linspace(0, 1, max(8, int(1.12 * largo / self.paso)))[:, None]
        u = np.linspace(-1, 1, max(7, int(1.12 * ancho / self.paso)))[None]
        return s, u


def colocar(radio, alto, giro, base, orientacion, escala):
    malla = np.stack(np.broadcast_arrays(radio * np.cos(giro), alto, radio * np.sin(giro)), axis=-1)
    return base + malla * escala @ orientacion
