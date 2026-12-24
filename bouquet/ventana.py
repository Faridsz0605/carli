"""Ventana de terminal que escribe flowers_4_carli.py mientras crecen las flores.

El texto sale del archivo real: si el codigo cambia, el video cambia con el.
"""

from __future__ import annotations

import ast
import io
import keyword
import math
import tokenize
from pathlib import Path

import numpy as np
from PIL import Image, ImageDraw

import flowers_4_carli as codigo

from .config import Guion
from .geometria import suavizar
from .lienzo import cargar_fuente

ARCHIVO = Path(codigo.__file__)
ORDEN = f"$ python {ARCHIVO.name}"
VISIBLES = 27

# Colores tomados del bouquet.
TEXTO = (222, 208, 202)
TINTES = dict(clave=(246, 112, 146), cadena=(255, 188, 164), numero=(226, 146, 84),
              nota=(120, 158, 96), nombre=(250, 246, 236), linea=(98, 80, 80), orden=(178, 208, 140))
FONDO, BARRA, BORDE = (13, 10, 12), (28, 21, 24), (92, 66, 66)

# Altura del bouquet (0 = tallos, 1 = cima) lista al terminar de escribir cada parte.
HITOS = {"tallo": 0.24, "lazo": 0.36, "hoja": 0.46, "tulipan": 0.62, "boton": 0.65,
         "lirio": 0.76, "rosa": 0.88, "armar": 0.93}


class Ventana:
    def __init__(self, ancho: int, alto: int, guion: Guion, fuente: str | None = None):
        k = ancho / 1080
        self.cw, self.ch = max(5, round(10 * k)), max(9, round(21 * k))
        self.fuente = cargar_fuente(max(8, round(16 * k)), fuente)
        self.margen, self.barra, self.pie = round(16 * k), round(40 * k), round(34 * k)
        self.w = ancho - 2 * round(44 * k)
        self.h = self.barra + VISIBLES * self.ch + self.pie + round(14 * k)
        self.x, self.y = round(44 * k), alto - self.h - round(46 * k)
        self.columnas = (self.w - 2 * self.margen) // self.cw
        self.tx, self.ty = self.x + self.margen, self.y + self.barra + round(7 * k)

        self.t_inicio = guion.negro_inicial
        self.t_pleno = self.t_inicio + guion.construir
        self.t_suelta = self.t_pleno + guion.contemplar
        self.t_vacio = self.t_suelta + guion.deconstruir
        self.construir, self.vuelta = guion.construir, guion.vuelta
        self._leer()
        self._ritmo()
        self._marco()
        self.azar = np.random.default_rng(5).random((VISIBLES, self.columnas))

    # --- Contenido -----------------------------------------------------------
    def _leer(self) -> None:
        fuente = ARCHIVO.read_text(encoding="utf-8")
        self.lineas = [ORDEN] + fuente.rstrip("\n").split("\n")
        tinta = [[TEXTO] * len(x) for x in self.lineas]
        tinta[0] = [TINTES["orden"]] * len(ORDEN)
        previo = ""
        for ficha in tokenize.generate_tokens(io.StringIO(fuente).readline):
            if ficha.type == tokenize.COMMENT:
                tinte = "nota"
            elif ficha.type == tokenize.STRING:
                tinte = "cadena"
            elif ficha.type == tokenize.NUMBER:
                tinte = "numero"
            elif ficha.type == tokenize.NAME and keyword.iskeyword(ficha.string):
                tinte = "clave"
            elif previo in ("def", "class") or ficha.string in codigo_flores():
                tinte = "nombre"
            else:
                tinte = None
            previo = ficha.string
            if tinte:
                (f0, c0), (f1, c1) = ficha.start, ficha.end
                for f in range(f0, f1 + 1):
                    hasta = c1 if f == f1 else len(self.lineas[f])
                    for c in range(c0 if f == f0 else 0, hasta):
                        tinta[f][c] = TINTES[tinte]
        self.tinta = tinta
        arbol = ast.parse(fuente).body
        self.tramos = [(n.name, n.lineno, n.end_lineno) for n in arbol if isinstance(n, ast.FunctionDef)]
        tabla = next(n for n in arbol if isinstance(n, ast.Assign) and n.targets[0].id == "FLORES")
        self.filas_flor = [n.lineno for n in tabla.value.elts]
        self.tabla = tabla.lineno, tabla.end_lineno
        # Tira de imagen por linea, con numero al margen.
        self.tiras = np.zeros((len(self.lineas), self.ch, self.columnas * self.cw, 3), np.uint8)
        for i, linea in enumerate(self.lineas):
            tira = Image.new("RGB", (self.columnas * self.cw, self.ch), FONDO)
            lapiz = ImageDraw.Draw(tira)
            if i:
                lapiz.text((0, 0), f"{i:3d}", font=self.fuente, fill=TINTES["linea"])
            for c, ch in enumerate(linea[: self.columnas - self.sangria(i)]):
                if ch != " ":
                    lapiz.text(((c + self.sangria(i)) * self.cw, 0), ch, font=self.fuente, fill=tinta[i][c])
            self.tiras[i] = np.asarray(tira)

    @staticmethod
    def sangria(linea: int) -> int:
        return 5 if linea else 0

    def _ritmo(self) -> None:
        """Peso de cada linea al escribir: la tabla de flores va mas despacio."""
        peso = np.array([45 + len(x.strip()) for x in self.lineas], float)
        a, b = self.tabla
        peso[a : b + 1] *= 1.8
        self.fin = np.cumsum(peso) / peso.sum()          # avance al terminar cada linea
        self.fin[0] = 0.0                                # la orden se teclea antes
        puntos = [(0.0, 0.0)]
        inicio = self.tramos[0][1] - 1
        puntos.append((self.fin[inicio], 0.0))
        for nombre, _, ultima in self.tramos:
            if nombre in HITOS:
                puntos.append((self.fin[ultima], HITOS[nombre]))
        puntos.append((self.fin[b], 1.0))
        puntos.append((1.0, 1.0))
        x = np.linspace(0, 1, 800)
        y = np.interp(x, *zip(*puntos))
        nucleo = np.hanning(61)
        self._x = x
        self._y = np.convolve(np.pad(y, 30, mode="edge"), nucleo / nucleo.sum(), mode="valid")

    def frente(self, avance: float) -> float:
        """Avance de la escritura -> avance de la construccion del bouquet."""
        if avance <= self.fin[self.tramos[0][1] - 1]:
            return 0.0
        h = float(np.interp(avance, self._x, self._y))
        return 0.8 * h + 0.2 * float(suavizar(0.0, 0.22, h))

    def _marco(self) -> None:
        esc = 4
        placa = Image.new("L", (self.w * esc, self.h * esc))
        radio = round(0.35 * self.barra) * esc
        caja = (0, 0, self.w * esc - 1, self.h * esc - 1)
        ImageDraw.Draw(placa).rounded_rectangle(caja, radio, fill=255)
        self.forma = np.asarray(placa.resize((self.w, self.h), Image.LANCZOS), np.float32)[..., None] / 255
        base = Image.new("RGB", (self.w * esc, self.h * esc), FONDO)
        lapiz = ImageDraw.Draw(base)
        lapiz.rectangle((0, 0, self.w * esc, self.barra * esc), fill=BARRA)
        lapiz.rounded_rectangle(caja, radio, outline=BORDE, width=esc + 2)
        for i, tono in enumerate(((206, 80, 96), (236, 160, 120), (120, 158, 96))):
            cx, cy, r = (22 + 24 * i) * self.barra / 40 * esc, self.barra / 2 * esc, self.barra * 0.16 * esc
            lapiz.ellipse((cx - r, cy - r, cx + r, cy + r), fill=tono)
        base = base.resize((self.w, self.h), Image.LANCZOS)
        ImageDraw.Draw(base).text((self.w / 2, self.barra / 2), ARCHIVO.name, font=self.fuente,
                                  fill=TEXTO, anchor="mm")
        self.base = np.asarray(base, np.float32)

    # --- Estado en el tiempo -------------------------------------------------
    def cursor(self, t: float) -> tuple[int, int]:
        """Linea y columna hasta donde va escrito el archivo."""
        if t < self.t_inicio:
            x = np.clip((t - 0.7) / max(self.t_inicio - 1.1, 0.1), 0, 1)
            return 0, round(x * len(ORDEN))
        avance = min((t - self.t_inicio) / self.construir, 1.0)
        i = int(np.searchsorted(self.fin, avance, side="left"))
        i = min(max(i, 1), len(self.lineas) - 1)
        parte = (avance - self.fin[i - 1]) / max(self.fin[i] - self.fin[i - 1], 1e-9)
        margen = len(self.lineas[i]) - len(self.lineas[i].lstrip())
        return i, margen + round(min(parte, 1) * (len(self.lineas[i]) - margen))

    def _desplazar(self, t: float) -> float:
        """Primera linea visible, con decimales para un avance suave."""
        avance = (t - self.t_inicio) / self.construir
        muestras = avance + np.linspace(-0.012, 0.012, 9)
        linea = np.interp(muestras, self.fin, np.arange(len(self.fin))).mean()
        ultima = len(self.lineas) - VISIBLES
        return float(np.clip(linea + 2.2 - VISIBLES, 0, ultima))

    def _salida(self) -> np.ndarray:
        """Momento en que cada caracter visible se desprende, de arriba hacia abajo."""
        fila = np.arange(VISIBLES)[:, None] / VISIBLES
        dura = self.t_vacio - self.t_suelta
        return self.t_suelta + dura * (0.12 + 0.62 * fila + 0.22 * self.azar)

    def letras_finales(self):
        """Caracteres en pantalla al soltar: x, y, letra, color, momento de salida."""
        primera, sale, datos = len(self.lineas) - VISIBLES, self._salida(), []
        for f in range(VISIBLES):
            i = primera + f
            for c, ch in enumerate(self.lineas[i]):
                col = c + self.sangria(i)
                if ch != " " and col < self.columnas:
                    datos.append((self.tx + col * self.cw, self.ty + f * self.ch, ch,
                                  self.tinta[i][c], sale[f, col]))
        x, y, letra, color, momento = zip(*datos)
        return np.array(x, float), np.array(y, float), letra, np.array(color, float), np.array(momento)

    def _funcion(self, linea: int) -> str:
        for nombre, a, b in self.tramos:
            if a <= linea <= b:
                return f"{nombre}()"
        return "FLORES" if self.tabla[0] <= linea <= self.tabla[1] else ""

    # --- Dibujo --------------------------------------------------------------
    def componer(self, imagen: np.ndarray, t: float, cuadro) -> None:
        opaco = suavizar(0.1, 0.7, t) * (1 - suavizar(self.t_vacio - 1.2, self.t_vacio + 0.6, t))
        if opaco <= 0:
            return
        placa = self.base.copy()
        i, c = self.cursor(t)
        arriba = self._desplazar(t)
        primera, resto = int(arriba), round((arriba % 1) * self.ch)
        rollo = np.full(((VISIBLES + 1) * self.ch, self.columnas * self.cw, 3), FONDO, np.float32)
        for f in range(VISIBLES + 1):
            n = primera + f
            if n > i or n >= len(self.lineas):
                break
            corte = (c + self.sangria(n)) * self.cw if n == i else None
            rollo[f * self.ch : (f + 1) * self.ch, :corte] = self.tiras[n][:, :corte]
        if t < self.t_suelta:
            self._resaltar(rollo, primera, i, t)
            self._cursor(rollo, i - primera, c + self.sangria(i), t)
        else:
            queda = np.clip((self._salida() - t) / 0.35, 0, 1)
            mascara = np.kron(queda, np.ones((self.ch, self.cw)))[..., None]
            zona = rollo[: VISIBLES * self.ch]
            zona[:] = FONDO + (zona - FONDO) * mascara
        y0, x0 = self.ty - self.y, self.tx - self.x
        placa[y0 : y0 + VISIBLES * self.ch, x0 : x0 + rollo.shape[1]] = rollo[resto : resto + VISIBLES * self.ch]
        self._estado(placa, t, i, cuadro)
        zona = imagen[self.y : self.y + self.h, self.x : self.x + self.w]
        zona += (placa - zona) * self.forma * opaco

    def _resaltar(self, rollo, primera: int, escrita: int, t: float) -> None:
        """Ilumina la fila de la flor que mira a la camara."""
        fuerza = suavizar(self.t_pleno - 0.5, self.t_pleno + 1.5, t) * (1 - suavizar(self.t_suelta - 1.5, self.t_suelta, t))
        if fuerza <= 0:
            return
        frente = -self.giro(t)
        for linea, (flor, polar, azimut, _) in zip(self.filas_flor, codigo.FLORES):
            lejos = abs((azimut - frente + 180) % 360 - 180)
            luz = fuerza * float(1 - suavizar(6, 30, lejos)) * (polar > 30)
            f = linea - primera
            if luz > 0 and 0 <= f <= VISIBLES and linea <= escrita:
                tono = {"lirio": (120, 116, 108), "tulipan": (150, 44, 76), "rosa": (150, 82, 66)}
                fila = rollo[f * self.ch : (f + 1) * self.ch, 4 * self.cw : 36 * self.cw]
                fila += np.array(tono.get(flor.__name__, (96, 116, 70)), np.float32) * 0.75 * luz
                np.minimum(fila, 255, out=fila)

    def _cursor(self, rollo, f: int, col: int, t: float) -> None:
        escribe = self.t_inicio <= t < self.t_pleno
        if 0 <= f <= VISIBLES and (escribe or math.sin(t * 2 * math.pi / 1.1) > 0):
            alto, ancho = f * self.ch, col * self.cw
            rollo[alto + 2 : alto + self.ch - 2, ancho : ancho + self.cw] = (255, 178, 158)

    def _estado(self, placa, t: float, linea: int, cuadro) -> None:
        """Pie con datos reales del cuadro."""
        if t < self.t_inicio:
            return
        apaga = 1 - suavizar(self.t_suelta, self.t_suelta + 1.5, t)
        if apaga <= 0:
            return
        letras = int((cuadro.letra >= 0).sum())
        if t < self.t_pleno:
            izquierda = f"{self._funcion(linea):<12}línea {linea}/{len(self.lineas) - 1}"
        else:
            izquierda = "girando     línea " + f"{linea}/{linea}"
        derecha = f"{letras:,} letras   giro {-self.giro(t) % 360:5.1f}°".replace(",", ".", 1)
        alto = self.pie
        franja = Image.new("RGB", (self.w - 2 * self.margen, alto - 4), FONDO)
        lapiz = ImageDraw.Draw(franja)
        tono = tuple(round(b + (a - b) * apaga) for a, b in zip((176, 136, 130), FONDO))
        lapiz.text((0, alto / 2 - 2), izquierda, font=self.fuente, fill=tono, anchor="lm")
        lapiz.text((franja.width, alto / 2 - 2), derecha, font=self.fuente, fill=tono, anchor="rm")
        y = self.h - alto
        placa[y : y + franja.height, self.margen : self.margen + franja.width] = np.asarray(franja, np.float32)

    giro = staticmethod(lambda t: 0.0)  # lo conecta Secuencia


def codigo_flores() -> set[str]:
    return {f[0].__name__ for f in codigo.FLORES} | {"tallo", "lazo", "hoja", "armar"}
