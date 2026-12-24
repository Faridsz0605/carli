"""Guion animado: construir, contemplar, deconstruir y escribir la frase final.

Todo depende solo del tiempo `t`: cualquier cuadro se calcula de forma aislada,
lo que permite repartir el video entre procesos.
"""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw, ImageFont

from .config import PETALO, ROSA, ROSADOS, VACIO, Config, Guion, Petalos
from .escena import Escena, Letras, desenfocar
from .geometria import TAU, degradado, normales, suavizar

FUENTE_FRASE = Path(__file__).parent / "fuentes" / "Courgette-Regular.woff"

RELLENO_FRASE = 0.72  # mas solido que el bouquet: trazo fino, debe leerse


@dataclass
class Vuelo:
    """Letras sueltas, en coordenadas de celda con decimales."""

    fila: np.ndarray
    col: np.ndarray
    letra: np.ndarray
    color: np.ndarray


@dataclass
class Cuadro:
    color: np.ndarray   # RGB 0..255 por celda
    letra: np.ndarray   # indice en Letras.alfabeto, -1 = vacio
    fondo: np.ndarray   # relleno de celda detras de la letra, 0..1
    vuelo: Vuelo | None = None


class Lluvia:
    """Petalos sueltos que caen girando, en bucle, detras del bouquet."""

    def __init__(self, escena: Escena, cfg: Config, ajuste: Petalos):
        self.escena, self.ajuste = escena, ajuste
        rng = np.random.default_rng(41)
        n = ajuste.cantidad
        cam = escena.cam
        self.alto = 1.25 * max(escena.filas * escena.razon * escena.tam, cam.alto_visible)
        ancho = 1.25 * escena.columnas * escena.tam
        # Azar estratificado: reparto parejo, sin cumulos ni vacios.
        self.x = ancho * ((np.arange(n) * 0.618 + rng.uniform(0, 0.25, n)) % 1.0 - 0.5)
        self.y = self.alto * ((np.arange(n) + rng.random(n)) / n)
        self.z = rng.uniform(*ajuste.fondo, n)
        self.cae = rng.uniform(*ajuste.caida, n)
        self.vaiven, self.fase = rng.uniform(0.10, 0.34, n), rng.uniform(0, TAU, (3, n))
        self.ritmo = rng.uniform(0.25, 0.60, (3, n))
        lado = max(5, int(1.3 * 2 * ajuste.tamano[1] * escena.muestras[0] / escena.tam))
        s, u = np.meshgrid(np.linspace(0, 1, lado), np.linspace(-1, 1, lado), indexing="ij")
        ancho_petalo = 0.72 * np.sin(np.pi * (0.06 + 0.82 * s)) ** 0.7
        hoja = np.stack([ancho_petalo * u, 2 * s - 1, 0.55 * ancho_petalo * u**2 + 0.35 * s**2], axis=-1)
        escala = rng.uniform(*ajuste.tamano, n)
        self.puntos = (hoja.reshape(1, -1, 3) * escala[:, None, None]).astype(np.float32)
        self.nrm = normales(hoja).reshape(-1, 3).astype(np.float32)
        c = cfg.colores
        rosas = ROSADOS[cfg.rosado]
        gamas = [(rosas[0], rosas[1], rosas[2]), (rosas[1], rosas[2], rosas[3]),
                 (c.tulipan_filo, c.tulipan, c.tulipan_hondo)]
        tono = np.clip(1 - s + 0.15 * np.cos(9 * u), 0, 1).ravel()
        self.color = np.concatenate([degradado(gamas[k % 3], tono) for k in range(n)]).astype(np.float32)
        self.tipo = np.full(len(self.color), PETALO, np.int8)

    def dibujar(self, t: float):
        a, b, c = self.fase + self.ritmo * t
        ca, sa, cb, sb, cc, sc = np.cos(a), np.sin(a), np.cos(b), np.sin(b), np.cos(c), np.sin(c)
        rot = np.stack([np.stack([ca * cb, ca * sb * sc - sa * cc, ca * sb * cc + sa * sc]),
                        np.stack([sa * cb, sa * sb * sc + ca * cc, sa * sb * cc - ca * sc]),
                        np.stack([-sb, cb * sc, cb * cc])]).transpose(2, 0, 1).astype(np.float32)
        y = (self.y - self.cae * t) % self.alto - self.alto / 2
        # El origen vertical de la escena esta en eje_y; los petalos cubren la pantalla.
        y = y + (self.escena.eje_y - 0.5) * self.escena.filas * self.escena.razon * self.escena.tam
        lugar = np.stack([self.x + self.vaiven * np.sin(0.45 * t + self.fase[0]), y, self.z], axis=1)
        pos = (self.puntos @ rot + lugar[:, None]).reshape(-1, 3).astype(np.float32)
        nrm = (self.nrm[None] @ rot).reshape(-1, 3)
        return self.escena.trazar(pos, nrm, np.eye(3, dtype=np.float32), self.color, self.tipo)


class Secuencia:
    def __init__(self, escena: Escena, letras: Letras, cfg: Config, guion: Guion,
                 ventana=None, celda=(1, 1)):
        self.escena, self.letras, self.cfg, self.guion = escena, letras, cfg, guion
        self.ventana, self.celda = ventana, celda
        self.lluvia = Lluvia(escena, cfg, Petalos())
        self.forma = (escena.filas, escena.columnas)
        g = guion
        self.t_nace = g.negro_inicial
        self.t_pleno = self.t_nace + g.construir
        self.t_suelta = self.t_pleno + g.contemplar
        self.t_vacio = self.t_suelta + g.deconstruir
        self.t_frase = self.t_vacio + g.reunir
        self.t_apaga = self.t_frase + g.leer
        if ventana:
            ventana.giro = self.giro
        self._preparar()

    # --- Preparacion ---------------------------------------------------------
    def giro(self, t: float) -> float:
        """Derecha a izquierda, con frenado suave durante la deconstruccion."""
        freno = self.t_vacio - self.t_suelta
        x = np.clip(t - self.t_suelta, 0.0, freno)
        recorrido = min(t, self.t_suelta) + x - x**2 / (2 * freno)
        return 10.0 - 360.0 * recorrido / self.guion.vuelta

    def _preparar(self) -> None:
        rng = np.random.default_rng(23)
        filas, cols = self.forma
        color, material = self.escena.dibujar(self.giro(self.t_vacio))
        letra = self.letras.elegir(color, material)
        # Rango vertical real, valido para cualquier angulo.
        ocupadas = np.flatnonzero((material != VACIO).any(axis=1))
        arriba, abajo = ocupadas[0] - 1, ocupadas[-1] + 1
        self.altura = np.clip((abajo - np.arange(filas)) / (abajo - arriba), 0, 1)[:, None]
        self.azar = rng.random(self.forma)
        # Momento (0..1) en que aparece y en que se suelta cada celda.
        self.nace = 0.80 * self.altura + 0.12 * self.azar
        self.suelta = 0.80 * (1 - self.altura) + 0.14 * rng.random(self.forma)

        self.frase_color, self.frase_cubre = self._frase()
        frase_material = np.where(self.frase_cubre > 0.36, ROSA, VACIO)
        self.frase_letra = self.letras.elegir(self.frase_color, frase_material)

        # Letras que llegan durante la construccion.
        r, c = np.nonzero(np.ones(self.forma, bool) & (rng.random(self.forma) < 0.30))
        self.sube = (r, c, rng.normal(0, 9, len(r)), rng.uniform(7, 26, len(r)))

        # Viaje bouquet -> frase: cada letra de la frase sale de una celda del bouquet.
        origen = np.argwhere(letra >= 0)
        destino = np.argwhere(self.frase_letra >= 0)
        n = len(destino)
        elegido = origen[rng.choice(len(origen), n, replace=len(origen) < n)]
        # Orden por columna para que los caminos no se crucen de extremo a extremo.
        elegido = elegido[np.argsort(elegido[:, 1] + rng.normal(0, cols * 0.10, n))]
        destino = destino[np.argsort(destino[:, 1] + rng.normal(0, cols * 0.10, n))]
        self.o, self.d = elegido, destino
        o, d = tuple(elegido.T), tuple(destino.T)
        self.viaje_letra = letra[o], self.frase_letra[d]
        self.viaje_color = color[o], self.frase_color[d]
        self.sale = self.t_suelta + (self.t_vacio - self.t_suelta) * self.suelta[o] / 0.94
        if self.ventana:
            self._desde_codigo(rng)
        self.llega = self.t_vacio + self.guion.reunir * (0.35 + 0.63 * rng.random(n))
        self.deriva = np.stack([rng.normal(-0.10, 0.10, n) * filas, rng.normal(0, 0.16, n) * cols], axis=1)
        self.fase = rng.uniform(0, 2 * np.pi, n)

    def _desde_codigo(self, rng) -> None:
        """Parte de la frase nace de las letras del codigo en pantalla."""
        x, y, letra, color, sale = self.ventana.letras_finales()
        n = min(len(x), len(self.o) * 2 // 5)
        quien = rng.choice(len(self.o), n, replace=False)
        cual = rng.choice(len(x), n, replace=False)
        self.o = self.o.astype(float)
        self.o[quien] = np.stack([y[cual] / self.celda[1], x[cual] / self.celda[0]], axis=1)
        self.viaje_color[0][quien] = color[cual]
        indice = {ch: i for i, ch in enumerate(self.letras.alfabeto)}
        self.viaje_letra[0][quien] = [indice.get(letra[k], self.viaje_letra[0][q])
                                      for k, q in zip(cual, quien)]
        self.sale[quien] = sale[cual]

    def _frase(self) -> tuple[np.ndarray, np.ndarray]:
        """Dibuja la frase en la rejilla con volumen y degradado de las rosas."""
        filas, cols = self.forma
        px = 6
        py = max(1, round(px * self.escena.razon))
        ancho, alto = cols * px, filas * py
        lineas = self.guion.frase
        tam = 40
        while True:
            fuente = ImageFont.truetype(str(FUENTE_FRASE), tam + 4)
            if (max(fuente.getlength(x) for x in lineas) > 0.84 * ancho
                    or 1.30 * (tam + 4) * len(lineas) > 0.80 * alto):
                break
            tam += 4
        fuente = ImageFont.truetype(str(FUENTE_FRASE), tam)
        lamina = Image.new("L", (ancho, alto))
        lapiz = ImageDraw.Draw(lamina)
        salto = 1.30 * tam
        for i, linea in enumerate(lineas):
            y = alto / 2 + (i - (len(lineas) - 1) / 2) * salto
            lapiz.text((ancho / 2, y), linea, fill=255, font=fuente, anchor="mm")
        tinta = np.asarray(lamina, np.float32) / 255.0
        # Relieve: la mascara desenfocada actua como altura; su pendiente, como normal.
        radio = max(2, round(tam * 0.022))
        alzado = tinta
        for eje in (0, 1, 0, 1):
            alzado = desenfocar(alzado, radio, eje)
        gy, gx = np.gradient(alzado * radio * 2.2)
        largo = np.sqrt(gx**2 + gy**2 + 1)
        luz = (-gx * -0.55 + -gy * -0.62 + 0.56) / largo
        centro = suavizar(0.45, 0.98, alzado)
        tono = np.clip(0.42 * centro + 0.08, 0, 1)
        color = degradado(ROSADOS[self.cfg.rosado], tono)
        color = color * np.clip(0.84 + 0.62 * luz, 0, 1.25)[..., None]
        bloque = lambda m: m.reshape(filas, py, cols, px, -1).sum(axis=(1, 3))
        cubre = bloque(tinta)[..., 0] / (px * py)
        color = bloque(color * tinta[..., None]) / np.maximum(bloque(tinta), 1e-3)
        color = color * np.minimum(1.0, 0.12 + 1.1 * cubre)[..., None]
        return np.clip(color, 0, 255), cubre

    # --- Cuadros -------------------------------------------------------------
    def bouquet(self, giro: float, inclinacion=None, zoom=1.0, reloj=None) -> Cuadro:
        """Bouquet completo. Con `reloj` agrega los petalos de fondo."""
        color, material = self.escena.dibujar(giro, inclinacion, zoom)
        letra = self.letras.elegir(color, material)
        q = Cuadro(color, letra, np.where(letra >= 0, self.cfg.luz.relleno_celda, 0.0))
        if reloj is not None:
            self._fondo(q, reloj, self.lluvia.ajuste.luz)
        return q

    def cuadro(self, t: float) -> Cuadro:
        if t < self.t_vacio:
            base = self.bouquet(self.giro(t))
            if t < self.t_pleno:
                avance = (t - self.t_nace) / self.guion.construir
                self._construir(base, self.ventana.frente(avance) if self.ventana else avance)
            elif t > self.t_suelta:
                self._soltar(base, (t - self.t_suelta) / self.guion.deconstruir)
        else:
            base = Cuadro(np.zeros((*self.forma, 3)), np.full(self.forma, -1), np.zeros(self.forma))
        if t > self.t_suelta:
            self._escribir(base, t)
        a = self.lluvia.ajuste
        nivel = a.luz + (a.luz_frase - a.luz) * suavizar(self.t_vacio, self.t_frase, t)
        self._fondo(base, t, nivel * suavizar(0.3, 4.0, t))
        if t > self.t_apaga:
            base.color = base.color * (1 - suavizar(self.t_apaga, self.t_apaga + self.guion.apagar * 0.9, t))
        return base

    def _fondo(self, q: Cuadro, t: float, nivel: float) -> None:
        """Petalos solo en celdas libres: nunca tapan flores, letras ni frase."""
        color, material = self.lluvia.dibujar(t)
        letra = self.letras.elegir(color, material)
        libre = (q.letra < 0) & (letra >= 0)
        q.color = np.where(libre[..., None], color * nivel, q.color)
        q.letra = np.where(libre, letra, q.letra)
        q.fondo = np.where(libre, self.cfg.luz.relleno_celda, q.fondo)

    def _construir(self, q: Cuadro, avance: float) -> None:
        """Primero llega la letra sola, luego se llena la celda."""
        edad = np.clip((avance - self.nace) / 0.08, 0, 1)
        if avance <= 0:
            edad = np.zeros(self.forma)
        r, c, dc, dr = self.sube
        falta = (self.nace[r, c] - avance) / 0.16
        activa = (falta > 0) & (falta < 1) & (q.letra[r, c] >= 0) & (avance > 0)
        r, c, dc, dr, falta = r[activa], c[activa], dc[activa], dr[activa], falta[activa]
        lejos = falta**1.6
        brillo = (0.85 * (1 - falta) ** 1.3)[:, None]
        q.vuelo = Vuelo(r + dr * lejos, c + dc * lejos, q.letra[r, c], q.color[r, c] * brillo)
        q.fondo = q.fondo * suavizar(0.25, 1.0, edad)
        q.color = q.color * (suavizar(0.0, 0.25, edad) * (1.0 + 0.35 * np.sin(np.pi * edad)))[..., None]
        q.color = np.minimum(q.color, 255.0)
        q.letra = np.where(edad > 0, q.letra, -1)

    def _soltar(self, q: Cuadro, avance: float) -> None:
        """Se vacia el relleno, queda la letra y despues se va."""
        edad = np.clip((avance * 1.06 - self.suelta) / 0.08, 0, 1)
        q.fondo = q.fondo * (1 - suavizar(0.0, 0.6, edad))
        q.color = q.color * (1 - suavizar(0.55, 1.0, edad))[..., None]
        q.letra = np.where(edad < 1, q.letra, -1)

    def _escribir(self, q: Cuadro, t: float) -> None:
        """Letras en transito y frase ya asentada."""
        en_aire = (t >= self.sale) & (t < self.llega)
        if en_aire.any():
            x = (t - self.sale[en_aire]) / (self.llega - self.sale)[en_aire]
            p = (x * x * (3 - 2 * x))[:, None]
            o, d, v = self.o[en_aire], self.d[en_aire], self.deriva[en_aire]
            c1, c2 = o + v, d + v * 0.8
            pos = (1 - p) ** 3 * o + 3 * p * (1 - p) ** 2 * c1 + 3 * p**2 * (1 - p) * c2 + p**3 * d
            mece = np.sin(1.1 * t + self.fase[en_aire]) * np.sin(np.pi * x)
            letra = np.where(x < 0.5, self.viaje_letra[0][en_aire], self.viaje_letra[1][en_aire])
            tinte = suavizar(0.15, 0.7, x)[:, None]
            color = self.viaje_color[0][en_aire] * (1 - tinte) + self.viaje_color[1][en_aire] * tinte
            color = color * (1 - 0.25 * np.sin(np.pi * x))[:, None]
            q.vuelo = Vuelo(pos[:, 0], pos[:, 1] + 1.6 * mece, letra, color)
        d = tuple(self.d.T)
        edad = np.zeros(self.forma)
        edad[d] = np.clip((t - self.llega) / 0.9, 0, 1) * (t >= self.llega)
        asentada = np.zeros(self.forma, bool)
        asentada[d] = t >= self.llega
        # Destello lento que recorre la frase.
        filas, cols = np.indices(self.forma)
        onda = np.sin((cols / self.forma[1] + 0.5 * filas / self.forma[0]) * 5.0 - 0.9 * t)
        vida = 1.0 + 0.10 * onda
        q.color = np.where(asentada[..., None], np.minimum(self.frase_color * vida[..., None], 255), q.color)
        q.letra = np.where(asentada, self.frase_letra, q.letra)
        q.fondo = np.where(asentada, RELLENO_FRASE * edad, q.fondo)
