"""Pinta la rejilla de letras en pixeles: imagen y fotogramas de video."""

from __future__ import annotations

from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .escena import Letras, desenfocar

FUENTES = (
    "/usr/share/fonts/truetype/jetbrains-mono/JetBrainsMono-Bold.ttf",
    "/Library/Fonts/JetBrainsMono-Bold.ttf",
    "/usr/share/fonts/truetype/dejavu/DejaVuSansMono-Bold.ttf",
    "/System/Library/Fonts/Menlo.ttc",
    "C:/Windows/Fonts/consolab.ttf",
)


def cargar_fuente(tam: int, ruta: str | None = None) -> ImageFont.FreeTypeFont:
    for candidata in (ruta, *FUENTES):
        if candidata and Path(candidata).exists():
            return ImageFont.truetype(candidata, tam)
    raise FileNotFoundError("No hay fuente monoespaciada. Indicar una con --fuente RUTA.ttf")


class Lienzo:
    def __init__(self, ancho: int, alto: int, tam_letra: int, fuente: str | None = None):
        self.ancho, self.alto = ancho, alto
        self.fuente = cargar_fuente(tam_letra, fuente)
        self.celda_w = max(1, round(self.fuente.getlength("0")))
        self.celda_h = max(1, round(tam_letra * 0.98))
        self.columnas = -(-ancho // self.celda_w)
        self.filas = -(-alto // self.celda_h)
        self.letras = Letras()
        self.atlas = self._atlas()

    @property
    def razon(self) -> float:
        return self.celda_h / self.celda_w

    def _atlas(self) -> np.ndarray:
        """Tinta (0..1) de cada letra. La ultima entrada es una celda vacia (indice -1)."""
        sube, baja = self.fuente.getmetrics()
        y = (self.celda_h - (sube + baja)) / 2
        atlas = np.zeros((len(self.letras.alfabeto) + 1, self.celda_h, self.celda_w), np.float32)
        for i, letra in enumerate(self.letras.alfabeto):
            celda = Image.new("L", (self.celda_w, self.celda_h))
            ImageDraw.Draw(celda).text((0, y), letra, fill=255, font=self.fuente)
            atlas[i] = np.asarray(celda, np.float32) / 255.0
        return atlas

    def pintar(self, cuadro, halo: float = 0.12, ventana=None, t: float = 0.0) -> np.ndarray:
        """Convierte un Cuadro en una imagen RGB uint8, con ventana de codigo opcional."""
        color = np.where((cuadro.letra < 0)[..., None], 0, cuadro.color).astype(np.float32)
        tinta = self.atlas[cuadro.letra]
        fondo = cuadro.fondo[..., None, None].astype(np.float32)
        mascara = (fondo + (1 - fondo) * tinta).transpose(0, 2, 1, 3)
        alto, ancho = self.filas * self.celda_h, self.columnas * self.celda_w
        imagen = (mascara[..., None] * color[:, None, :, None, :]).reshape(alto, ancho, 3)
        if halo:
            brillo = color * (0.35 + 0.65 * cuadro.fondo[..., None] / max(cuadro.fondo.max(), 1e-3))
            for radio in (3, 6):
                brillo = desenfocar(desenfocar(brillo, radio, 0), radio, 1)
            resplandor = Image.fromarray(np.clip(brillo * halo, 0, 255).astype(np.uint8))
            imagen += np.asarray(resplandor.resize((ancho, alto), Image.BICUBIC), np.float32)
        # Al construir, las letras salen por detras de la ventana; al soltar, pasan por delante.
        if ventana and t >= ventana.t_suelta:
            ventana.componer(imagen, t, cuadro)
        if cuadro.vuelo is not None:
            self._volar(imagen, cuadro.vuelo)
        if ventana and t < ventana.t_suelta:
            ventana.componer(imagen, t, cuadro)
        y, x = (alto - self.alto) // 2, (ancho - self.ancho) // 2
        return np.clip(imagen[y : y + self.alto, x : x + self.ancho], 0, 255).astype(np.uint8)

    def _volar(self, imagen: np.ndarray, vuelo) -> None:
        """Estampa letras sueltas en posiciones libres, conservando el maximo."""
        alto, ancho = imagen.shape[:2]
        x = np.rint(vuelo.col * self.celda_w).astype(int)
        y = np.rint(vuelo.fila * self.celda_h).astype(int)
        ok = (x >= 0) & (y >= 0) & (x < ancho - self.celda_w) & (y < alto - self.celda_h)
        x, y = x[ok], y[ok]
        dy, dx = np.indices((self.celda_h, self.celda_w))
        donde = ((y[:, None, None] + dy) * ancho + x[:, None, None] + dx).ravel()
        for k in range(3):
            valor = self.atlas[vuelo.letra[ok]] * vuelo.color[ok, k][:, None, None]
            capa = np.zeros(alto * ancho, np.float32)
            np.maximum.at(capa, donde, valor.ravel().astype(np.float32))
            np.maximum(imagen[..., k], capa.reshape(alto, ancho), out=imagen[..., k])
