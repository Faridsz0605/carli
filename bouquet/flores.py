"""Rosas, lirios, botones, hojas y lazo como nubes densas de puntos 3D."""

from __future__ import annotations

import math

import numpy as np

from .config import CINTA, ESTAMBRE, HOJA, LIRIO, ROSA, ROSADOS, TALLO, TULIPAN, Config
from .geometria import (TAU, bezier, degradado, longitud, marco, mezclar, normales, normalizar,
                        petalo, remuestrear, rgb, suavizar, tubo)

ANGULO_AUREO = math.radians(137.508)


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


def _colocar(radio, alto, giro, base, orientacion, escala):
    malla = np.stack(np.broadcast_arrays(radio * np.cos(giro), alto, radio * np.sin(giro)), axis=-1)
    return base + malla * escala @ orientacion


def rosa(nube: Nube, cfg: Config, base, eje, rng, escala=1.0, petalos=27) -> None:
    """Rosa de jardin: petalos en espiral aurea, cerrados al centro y volcados afuera."""
    paleta = ROSADOS[cfg.rosado]
    orientacion = marco(eje, rng.uniform(0, TAU))
    nodos = (0.0, 0.35, 0.72, 1.0)
    for i in range(petalos):
        f = i / (petalos - 1)
        capa = (0.0, 0.3, 0.65, 1.0)
        angulos = (np.interp(f, capa, (30, 50, 74, 92)),
                   np.interp(f, capa, (-2, 8, 26, 52)),
                   np.interp(f, capa, (-10, 8, 34, 72)) + rng.uniform(-9, 9),
                   np.interp(f, capa, (-30, 36, 100, 150)) + rng.uniform(-14, 14))
        largo = np.interp(f, capa, (0.56, 0.66, 0.80, 0.92)) * rng.uniform(0.95, 1.05)
        ancho = np.interp(f, capa, (0.20, 0.33, 0.46, 0.56))
        s, u = nube.rejilla(largo * escala, 2 * ancho * escala)
        # Punta redondeada con un leve pico central.
        borde = s * (1 - 0.26 * np.abs(u) ** 3.2 + 0.03 * np.exp(-((u / 0.16) ** 2)))
        silueta = ancho * np.sin(np.pi * np.clip(0.10 + 0.52 * s, 0, 1)) ** 0.8
        radio, alto, giro = petalo(borde, u, nodos, angulos, largo, silueta, 0.02 + 0.05 * f, 2.3)
        onda = rng.uniform(0, TAU)
        radio = radio + 0.020 * f * np.sin(4.2 * u + onda) * s**4 + 0.03 * f * np.abs(u) ** 4 * s
        giro = giro + i * ANGULO_AUREO + rng.uniform(-0.12, 0.12)
        malla = _colocar(radio, alto - 0.10 * f, giro, base, orientacion, escala)

        # Centro intenso, filo claro, vetas suaves.
        filo = np.maximum(suavizar(0.74, 1.0, s), 0.8 * suavizar(0.78, 1.0, np.abs(u)) * s)
        veta = (0.5 + 0.5 * np.cos(u * 19 + 0.6 * np.sin(4 * s + onda))) ** 3
        tono = 0.86 - 0.52 * f**0.8 + 0.42 * (1 - s) - 0.40 * filo + 0.05 * veta * s
        color = degradado(paleta, np.clip(tono, 0, 1))
        sombra = (0.30 + 0.70 * suavizar(0.30, 0.94, s)) * (1 - 0.10 * veta * (1 - filo))
        nube.agregar(malla, normales(malla), color, ROSA, sombra)

    # Sepalos verdes bajo la flor.
    for k in range(5):
        s, u = nube.rejilla(0.5 * escala, 0.2 * escala)
        radio, alto, giro = petalo(s * np.ones_like(u), u, (0, 0.5, 1), (85, 100, 140), 0.5,
                                   0.10 * np.sin(np.pi * (0.2 + 0.8 * s)), 0.05)
        malla = _colocar(radio, alto - 0.13, giro + TAU * k / 5, base, orientacion, escala)
        nube.agregar(malla, normales(malla), rgb(cfg.colores.tallo) * 0.8, HOJA)


def lirio(nube: Nube, cfg: Config, base, eje, rng, escala=1.0) -> None:
    """Lirio oriental: seis tepalos recurvados, garganta verde y seis estambres."""
    c = cfg.colores
    orientacion = marco(eje, rng.uniform(0, TAU))
    nodos = (0.0, 0.22, 0.58, 1.0)
    for k in range(6):
        interno = k % 2 == 0
        angulos = np.array((8, 26, 60, 128 if interno else 140)) + rng.uniform(-6, 6, 4)
        largo = 1.38 * rng.uniform(0.96, 1.04)
        ancho = 0.42 if interno else 0.29
        s, u = nube.rejilla(largo * escala, 2 * ancho * escala)
        silueta = ancho * (0.22 * (1 - s) ** 2 + np.sin(np.pi * s**0.86) ** 0.80 * (1 - 0.25 * s))
        radio, alto, giro = petalo(s * np.ones_like(u), u, nodos, angulos, largo, silueta,
                                   0.085 if interno else 0.10)
        fase = rng.uniform(0, TAU)
        # Nervadura hundida, canal en V y borde ondulado.
        cresta = np.sin(np.pi * s) * (0.095 * u**2 - 0.034 * np.exp(-((u / 0.13) ** 2)))
        onda = 0.032 * np.sin(15 * s + fase + 1.2 * np.sign(u)) * np.abs(u) ** 3 * np.sin(np.pi * s)
        malla = _colocar(radio, alto + cresta + onda, giro + TAU * k / 6, base, orientacion, escala)

        vena = (0.5 + 0.5 * np.cos(u * 17)) ** 4 * np.sin(np.pi * s)
        color = mezclar(rgb(c.lirio), rgb(c.lirio_sombra), 0.55 * vena)
        surco = np.exp(-((u / 0.10) ** 2)) * suavizar(0.92, 0.35, s)
        color = mezclar(color, rgb(c.lirio_garganta), 0.42 * surco)
        color = mezclar(color, rgb(c.lirio_garganta), 0.85 * suavizar(0.26, 0.02, s) * np.ones_like(u))
        sombra = (0.52 + 0.48 * suavizar(0.0, 0.55, s)) * (1 - 0.20 * np.exp(-((u / 0.09) ** 2))) * (1.0 if interno else 0.93) * np.ones_like(u)
        nube.agregar(malla, normales(malla), color, LIRIO, sombra)

    bola = normalizar(rng.normal(0, 1, (max(60, int(0.10 / nube.paso**2)), 3)))
    for k in range(7):
        pistilo = k == 6
        a = TAU * (k + 0.5) / 6 + rng.uniform(-0.12, 0.12)
        fuera = np.array([math.cos(a), 0.0, math.sin(a)]) * (0.05 if pistilo else 1.0)
        alto = 1.06 if pistilo else rng.uniform(0.84, 0.94)
        curva = bezier([(0, 0, 0), fuera * 0.05 + (0, alto * 0.4, 0),
                        fuera * 0.18 + (0, alto * 0.75, 0), fuera * 0.36 + (0, alto, 0)], 30)
        pos, nrm = tubo(curva * escala, 0.024 if pistilo else 0.014, nube.paso)
        nube.agregar(base + pos @ orientacion, nrm @ orientacion, rgb(c.filamento), ESTAMBRE)
        if pistilo:
            semiejes, tinte = np.array([0.055, 0.035, 0.055]), rgb(c.boton_verde) * 1.1
            cruz = np.eye(3)
        else:
            semiejes, tinte = np.array([0.036, 0.036, 0.120]), rgb(c.antera)
            tangente = np.array([-math.sin(a), 0.25, math.cos(a)])
            cruz = marco(normalizar(tangente), 0.0)[[0, 2, 1]]
        antera = (curva[-1] + bola * semiejes @ cruz) * escala
        nube.agregar(base + antera @ orientacion, bola @ cruz @ orientacion, tinte, ESTAMBRE)


def tulipan(nube: Nube, cfg: Config, base, eje, rng, escala=1.0) -> None:
    """Tulipan segun la referencia: copa de seis petalos con perfil polinomico."""
    c = cfg.colores
    orientacion = marco(eje, rng.uniform(0, TAU))
    alto, soltura, hondo = 1.24, rng.uniform(0.45, 0.95), rng.uniform(0.10, 0.45)
    nudos = np.array((0.0, 0.14, 0.42, 0.75, 1.0))
    cerrado = np.array((0.04, 0.25, 0.35, 0.27, 0.08))
    abierto = np.array((0.04, 0.29, 0.43, 0.41, 0.35))
    perfil = np.polyfit(nudos, cerrado + soltura * (abierto - cerrado), 4)
    s, u = nube.rejilla(alto * 1.15 * escala, 1.10 * escala)
    contorno = np.sin(np.pi * (0.15 + 0.62 * s)) ** 0.65 * np.maximum(1 - s**6, 0) ** 0.55
    for k in range(6):
        externo, onda = k % 2 == 0, rng.uniform(0, TAU)
        giro = TAU * k / 6 + rng.uniform(-0.10, 0.10) + math.radians(62) * contorno * u
        r = np.polyval(perfil, s) * 1.16 * ((1.07 if externo else 0.90) + 0.06 * u - 0.07 * u**2)
        r = r + 0.020 * np.exp(-((u / 0.10) ** 2)) * np.sin(np.pi * s)
        r = r + (0.012 * np.sin(5 * u + onda) * np.abs(u) + 0.05 * soltura * (1 - u**2)) * s**5
        y = alto * rng.uniform(0.94, 1.05) * s * (1.0 if externo else 1.04) - 0.035 * soltura * s**6
        malla = _colocar(r, y, giro, base, orientacion, escala)

        # Filo palido, cuerpo rosado, corazon hondo, base crema.
        limite = 0.70 + 0.07 * np.sin(17 * s + onda) - 0.30 * suavizar(0.55, 1.0, s)
        cuerpo = 1 - suavizar(-0.22, 0.20, np.abs(u) - limite)
        color = mezclar(rgb(c.tulipan_filo), rgb(c.tulipan),
                        cuerpo * (0.55 + 0.45 * (1 - suavizar(0.6, 1.0, s))))
        corazon = np.exp(-((u / (0.48 - 0.22 * s)) ** 2)) * (1 - suavizar(0.40, 0.98, s))
        color = mezclar(color, rgb(c.tulipan_hondo), np.clip(0.72 * corazon + 0.45 * hondo * cuerpo, 0, 1))
        veta = (0.5 + 0.5 * np.cos(u * 14 * (1 - 0.2 * s) + 0.5 * np.sin(5 * s + onda))) ** 3
        color = mezclar(color, rgb(c.tulipan_hondo), 0.30 * veta * cuerpo)
        color = mezclar(color, rgb(c.tulipan_base), 0.85 * (1 - suavizar(0.02, 0.22, s)) * np.ones_like(u))
        sombra = np.ones((s.size, u.size))
        if not externo:
            sombra = 0.92 - 0.34 * suavizar(0.35, 0.95, np.abs(u)) * (1 - suavizar(0.70, 0.98, s))
        for _ in range(3 if externo else 0):  # gotas de rocio
            ds, du = (s - rng.uniform(0.25, 0.85)) * alto, (u - rng.uniform(-0.7, 0.7)) * 0.42
            gota = rng.uniform(0.026, 0.040)
            sombra = sombra * (1 - 0.30 * np.exp(-((ds + 0.9 * gota) ** 2 + du**2) / gota**2))
            color = mezclar(color, rgb((255, 255, 255)), 0.92 * np.exp(-(ds**2 + du**2) / (0.75 * gota) ** 2))
        nube.agregar(malla, normales(malla), color, TULIPAN, sombra)

    for k in range(7):
        pistilo = k == 6
        a = TAU * k / 6
        fuera = np.array([math.cos(a), 0.0, math.sin(a)]) * (0.0 if pistilo else 0.13)
        alza = 0.46 if pistilo else 0.50
        linea = np.array([fuera * 0.4, fuera + (0, alza / 2, 0), fuera * 1.15 + (0, alza, 0)]) * escala
        pos, nrm = tubo(linea, (0.05, 0.05, 0.07) if pistilo else (0.014, 0.018, 0.036), nube.paso)
        nube.agregar(base + pos @ orientacion, nrm @ orientacion,
                     rgb(c.filamento if pistilo else c.antera), ESTAMBRE)


def boton_lirio(nube: Nube, cfg: Config, base, eje, rng, escala=1.0) -> None:
    c = cfg.colores
    s = np.linspace(0, 1, max(8, int(1.05 * escala / nube.paso)))[:, None]
    a = np.linspace(0, TAU, max(10, int(1.35 * escala / nube.paso)), endpoint=False)[None]
    costilla = np.abs(np.cos(1.5 * a)) ** 0.7
    r = 0.150 * np.sin(np.pi * (0.10 + 0.88 * s**1.15)) ** 0.62 * (0.84 + 0.16 * costilla)
    malla = _colocar(r, 0.95 * s, a, base, marco(eje, rng.uniform(0, TAU)), escala)
    color = mezclar(rgb(c.boton_verde), rgb(c.boton), suavizar(0.0, 0.5, s) * (0.55 + 0.45 * costilla))
    nube.agregar(malla, normales(malla), color, LIRIO)


def tallo(nube: Nube, cfg: Config, puntos, radio=0.055) -> None:
    pos, nrm = tubo(puntos, radio, nube.paso)
    tono = 0.82 + 0.18 * np.sin(np.linspace(0, 9, len(pos)))[:, None, None]
    nube.agregar(pos, nrm, rgb(cfg.colores.tallo) * tono, TALLO)


def hoja(nube: Nube, cfg: Config, curva, ancho: float, rng, lanza=True) -> None:
    """Hoja sobre una curva: lanceolada (lirio) u ovalada (rosa)."""
    c = cfg.colores
    n = max(8, int(1.12 * longitud(curva) / nube.paso))
    eje = remuestrear(curva, n)
    t = np.linspace(0, 1, n)[:, None]
    v = np.linspace(-1, 1, max(5, int(2.3 * ancho / nube.paso)))[None]
    tangente = normalizar(np.gradient(eje, axis=0))
    fuera = normalizar(eje[-1] * (1, 0, 1) + 1e-6)
    lado = normalizar(np.cross(tangente, fuera * 0.6 + (0, 0.8, 0)))
    haz = np.cross(lado, tangente)
    perfil = np.sin(np.pi * t ** (0.75 if lanza else 0.62)) ** (0.85 if lanza else 0.7)
    malla = (eje[:, None] + lado[:, None] * (ancho * perfil * v)[..., None]
             + haz[:, None] * (0.45 * ancho * np.abs(v) ** 1.5 * perfil)[..., None])
    vena = np.cos(v * 15) if lanza else np.cos(26 * t - 9 * np.abs(v))
    tono = 0.35 + 0.40 * t + 0.13 * vena - 0.28 * np.exp(-((v / 0.12) ** 2)) + rng.uniform(-0.10, 0.10)
    color = mezclar(rgb(c.hoja_oscura), rgb(c.hoja_clara), np.clip(tono, 0, 1))
    nube.agregar(malla, normales(malla), color, HOJA)


def lazo(nube: Nube, cfg: Config, centro, radio: float) -> None:
    """Banda alrededor del nudo y mono frontal con dos colas."""
    c = cfg.colores
    oscuro, claro = rgb(c.cinta_oscura), rgb(c.cinta_clara)
    a = np.linspace(0, TAU, int(1.15 * TAU * radio / nube.paso), endpoint=False)[None]
    h = np.linspace(-1, 1, max(8, int(0.6 / nube.paso)))[:, None]
    r = radio * (1 + 0.03 * np.cos(3 * np.pi * h) - 0.05 * (1 - h**2))
    banda = np.stack(np.broadcast_arrays(r * np.sin(a), 0.24 * h, r * np.cos(a)), axis=-1)
    tono = 0.62 + 0.28 * np.cos(3 * np.pi * h + 0.8 * np.sin(2 * a))
    nube.agregar(centro + banda, normales(banda), mezclar(oscuro, claro, tono), CINTA)

    frente = np.asarray(centro) + (0.0, 0.0, radio + 0.04)
    for lado in (-1, 1):
        arco = bezier([(0, 0, 0), (lado * 1.02, 0.86, 0.10), (lado * 1.34, -0.62, 0.42), (0, 0, 0.12)], 90)
        cola = bezier([(0, 0, 0.04), (lado * 0.26, -0.40, 0.34), (lado * 0.18, -0.95, 0.44),
                       (lado * 0.52, -1.55, 0.34)], 70)
        for curva, ancho in ((arco, 0.145), (cola, 0.115)):
            n = int(1.25 * longitud(curva) / nube.paso)
            eje, t = remuestrear(curva, n), np.linspace(0, 1, n)
            plano = normalizar(np.cross(np.gradient(eje, axis=0), [0.0, 0.0, 1.0]))
            traves = normalizar(0.75 * plano + [0.0, 0.0, 0.6])
            v = np.linspace(-1, 1, max(7, int(2.6 * ancho / nube.paso)))
            w = ancho * (0.35 + 0.65 * suavizar(0, 0.2, t))
            if curva is arco:
                w = w * (0.35 + 0.65 * suavizar(1.0, 0.8, t))
            pliegue = 0.02 * np.cos(v * 5)[None] * np.ones((n, 1))
            malla = frente + eje[:, None] + traves[:, None] * (w[:, None] * v)[..., None]
            malla = malla + np.array([0, 0, 1.0]) * pliegue[..., None]
            tono = np.clip(0.60 + 0.30 * np.sin(8 * t + lado)[:, None] + 0.2 * np.abs(v) ** 4, 0, 1)
            nube.agregar(malla, normales(malla), mezclar(oscuro, claro, tono), CINTA)
    bola = normalizar(np.random.default_rng(3).normal(0, 1, (int(0.7 / nube.paso**2) + 200, 3)))
    nube.agregar(frente + (0, 0, 0.09) + bola * (0.13, 0.13, 0.10), bola, claro * 0.95, CINTA)
