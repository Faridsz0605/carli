"""Rasterizador: proyecta la nube y resuelve color, material y profundidad por celda."""

from __future__ import annotations

import math

import numpy as np

from .config import CINTA, ESTAMBRE, HOJA, LIRIO, LUZ_MINIMA, PALABRAS, PETALO, ROSA, SEPARADOR, TALLO, TULIPAN, VACIO, Config
from .geometria import normalizar, suavizar

MATERIALES = 9
AMBIENTE = np.zeros(MATERIALES, np.float32)
AMBIENTE[[ROSA, LIRIO, TULIPAN, ESTAMBRE, TALLO, HOJA, CINTA, PETALO]] = (0.38, 0.30, 0.42, 0.42, 0.36, 0.32, 0.38, 0.45)
ESPECULAR = np.zeros(MATERIALES, np.float32)
ESPECULAR[[ROSA, LIRIO, TULIPAN, ESTAMBRE, TALLO, HOJA, CINTA, PETALO]] = (0.07, 0.08, 0.10, 0.15, 0.10, 0.16, 0.30, 0.05)


def desenfocar(campo: np.ndarray, radio: int, eje: int) -> np.ndarray:
    relleno = [(radio + 1, radio) if k == eje else (0, 0) for k in range(campo.ndim)]
    total = np.cumsum(np.pad(campo, relleno, mode="edge"), axis=eje, dtype=np.float64)
    n, tramo = campo.shape[eje], 2 * radio + 1
    return (np.take(total, np.arange(tramo, tramo + n), eje) - np.take(total, np.arange(n), eje)) / tramo


class Escena:
    """Una rejilla de celdas de texto que mira una nube de puntos.

    Cada celda se divide en `muestras` (x, y) subceldas con z-buffer propio; el
    promedio suaviza bordes y evita parpadeo mientras el bouquet gira.
    """

    def __init__(self, nube, cfg: Config, columnas: int, filas: int, razon_celda: float,
                 muestras=(2, 3), camara=None, eje_y=0.5):
        self.cfg, self.cam = cfg, camara or cfg.camara
        self.pos, self.nrm, self.color, self.material = nube
        self.columnas, self.filas, self.muestras = columnas, filas, muestras
        self.razon = razon_celda  # alto / ancho de la celda
        self.eje_y = eje_y        # altura del bouquet en pantalla, 0 arriba, 1 abajo
        self.tam = self.tam_celda(columnas, filas, razon_celda, self.cam)
        self.luz = normalizar(np.array(cfg.luz.direccion, np.float32))

    @staticmethod
    def tam_celda(columnas, filas, razon, cam) -> float:
        """Ancho de celda en unidades del mundo para encuadrar el bouquet."""
        return max(cam.ancho_visible / columnas, cam.alto_visible / (filas * razon))

    @classmethod
    def paso_nube(cls, columnas, filas, razon, cam, muestras=(2, 3)) -> float:
        tam = cls.tam_celda(columnas, filas, razon, cam)
        return 0.92 * tam * min(1 / muestras[0], razon / muestras[1])

    def _rotacion(self, giro: float, inclinacion: float) -> np.ndarray:
        g, i = math.radians(giro), math.radians(inclinacion)
        cg, sg, ci, si = math.cos(g), math.sin(g), math.cos(i), math.sin(i)
        guinada = np.array([[cg, 0, sg], [0, 1, 0], [-sg, 0, cg]])
        cabeceo = np.array([[1, 0, 0], [0, ci, -si], [0, si, ci]])
        return (cabeceo @ guinada).T.astype(np.float32)

    def dibujar(self, giro: float, inclinacion: float | None = None, zoom: float = 1.0):
        """Devuelve (color 0..255, material) por celda."""
        rot = self._rotacion(giro, self.cam.inclinacion if inclinacion is None else inclinacion)
        centro = np.array([0, self.cam.centro_y, 0], np.float32)
        return self.trazar((self.pos - centro) @ rot, self.nrm, rot, self.color, self.material, zoom)

    def trazar(self, pos, nrm, rot, base, tipo, zoom=1.0):
        """Proyecta puntos ya ubicados frente a la camara."""
        mx, my = self.muestras
        cols, filas = self.columnas * mx, self.filas * my
        prof = self.cam.distancia - pos[:, 2]
        escala = zoom * self.cam.distancia / (self.tam * prof)
        col = np.floor((self.columnas / 2 + escala * pos[:, 0]) * mx).astype(np.int32)
        fila = np.floor((self.filas * self.eje_y - escala * pos[:, 1] / self.razon) * my).astype(np.int32)
        dentro = np.flatnonzero((col >= 0) & (col < cols) & (fila >= 0) & (fila < filas))
        sub, prof = fila[dentro] * cols + col[dentro], prof[dentro]

        total = filas * cols
        cerca = np.full(total, np.inf, np.float32)
        np.minimum.at(cerca, sub, prof)
        frente = np.flatnonzero(prof <= cerca[sub] + 0.020)
        ids, sub, prof = dentro[frente], sub[frente], prof[frente]
        luz = self._iluminar(tipo[ids], base[ids], pos[ids], nrm[ids] @ rot)

        cuenta = np.maximum(np.bincount(sub, minlength=total), 1)
        color = np.stack([np.bincount(sub, luz[:, k], minlength=total) / cuenta for k in range(3)], axis=1)
        material = np.zeros(total, np.int64)
        primero = prof == cerca[sub]
        material[sub[primero]] = tipo[ids[primero]]
        cerca, material = cerca.reshape(filas, cols), material.reshape(filas, cols)
        color = color.reshape(filas, cols, 3) * self._contacto(cerca, zoom)[..., None]
        return self._reducir(color, material)

    def _iluminar(self, material, base, pos, nrm) -> np.ndarray:
        vista = normalizar(np.array([0, 0, self.cam.distancia], np.float32) - pos)
        nrm = nrm * np.where(np.einsum("ij,ij->i", nrm, vista) < 0, -1.0, 1.0)[:, None]
        incidencia = nrm @ self.luz
        difusa = np.maximum((incidencia + 0.30) / 1.30, 0.0)
        reflejo = np.maximum(np.einsum("ij,ij->i", nrm, normalizar(self.luz + vista)), 0.0)
        ambiente = AMBIENTE[material]
        fina = np.isin(material, (ROSA, LIRIO, TULIPAN, HOJA, PETALO))
        traspaso = self.cfg.luz.translucidez * np.maximum(-incidencia, 0.0) * fina
        luz = (ambiente + (1.10 - ambiente) * difusa + traspaso)
        tinte = np.array([1.0, 0.965, 0.93], np.float32)
        color = base * luz[:, None] * tinte
        return color + (255.0 * ESPECULAR[material] * reflejo**18)[:, None]

    def _contacto(self, cerca: np.ndarray, zoom: float) -> np.ndarray:
        """Oclusion y contorno a partir de diferencias de profundidad."""
        mx, my = self.muestras
        lleno = np.where(np.isfinite(cerca), cerca, 99.0)
        prof = np.minimum(lleno, self.cam.distancia + 3.0)
        sombra = np.ones_like(prof, dtype=np.float32)
        for tam, fuerza in ((0.16, 0.6), (0.06, 0.4)):
            rx = max(1, round(tam * zoom / self.tam * mx))
            ry = max(1, round(tam * zoom / (self.tam * self.razon) * my))
            medio = desenfocar(desenfocar(prof, rx, 1), ry, 0)
            sombra *= 1.0 - self.cfg.luz.oclusion * fuerza * suavizar(0.01, 4.2 * tam, prof - medio)
        borde = np.pad(lleno, ((my, my), (mx, mx)), constant_values=99.0)
        vecino = np.minimum.reduce([borde[:-2 * my, mx:-mx], borde[2 * my:, mx:-mx],
                                    borde[my:-my, :-2 * mx], borde[my:-my, 2 * mx:]])
        return sombra * (1.0 - self.cfg.luz.contorno * suavizar(0.05, 0.32, lleno - vecino))

    def _reducir(self, color, material):
        """Promedia subceldas; el material de la celda es el mas frecuente."""
        mx, my = self.muestras
        forma = (self.filas, my, self.columnas, mx)
        lleno = (material != VACIO).reshape(forma)
        cobertura = lleno.mean(axis=(1, 3))
        suma = color.reshape(*forma, 3).sum(axis=(1, 3))
        color = suma / np.maximum(lleno.sum(axis=(1, 3)), 1)[..., None]
        color = color * self.cfg.luz.brillo * np.minimum(1.0, 1.35 * cobertura)[..., None]
        color *= 255.0 / np.maximum(color.max(axis=2, keepdims=True), 255.0)
        votos = np.stack([(material == m).reshape(forma).sum(axis=(1, 3)) for m in range(1, MATERIALES)])
        ganador = np.where(cobertura > 0.2, votos.argmax(axis=0) + 1, VACIO)
        return np.clip(color, 0, 255), ganador


class Letras:
    """Escribe las palabras de cada material sobre la rejilla, una fila tras otra."""

    def __init__(self, palabras=PALABRAS):
        textos = {m: SEPARADOR.join(p) + SEPARADOR for m, p in palabras.items()}
        self.largo = np.ones(MATERIALES, np.int64)
        self.alfabeto = sorted(set("".join(textos.values())) | {" "})
        self.blanco = self.alfabeto.index(" ")
        self.tabla = np.full((MATERIALES, max(map(len, textos.values()))), self.blanco, np.int64)
        for m, texto in textos.items():
            self.largo[m] = len(texto)
            self.tabla[m, : len(texto)] = [self.alfabeto.index(ch) for ch in texto]

    def elegir(self, color: np.ndarray, material: np.ndarray) -> np.ndarray:
        filas, cols = np.indices(material.shape)
        letra = self.tabla[material, (cols + 7 * filas) % self.largo[material]]
        return np.where((color.max(axis=2) < LUZ_MINIMA) | (material == VACIO), -1, letra)
