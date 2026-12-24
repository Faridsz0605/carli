"""Bouquet interactivo en la terminal con color de 24 bits."""

from __future__ import annotations

import os
import re
import shutil
import sys
import time

import numpy as np

from flowers_4_carli import armar

from .config import Config, Guion
from .escena import Escena, Letras
from .secuencia import Cuadro, Secuencia

AYUDA = " flechas o raton: mover | +/-: zoom | espacio: pausa | h: historia completa | q: salir "
RAZON = 2.0  # alto / ancho de una celda de terminal
TECLA = re.compile(r"\x1b\[<(\d+);(\d+);(\d+)([Mm])|\x1b\[([ABCD])|\x1bO([ABCD])|(.)", re.S)


class Teclado:
    """Lectura sin bloqueo. En Unix tambien reporta arrastre y rueda del raton."""

    def __enter__(self):
        if os.name == "nt":
            import msvcrt
            self.nt = msvcrt
            os.system("")  # activa secuencias ANSI
        else:
            import termios
            import tty
            self.nt, self.fd = None, sys.stdin.fileno()
            self.previo = termios.tcgetattr(self.fd)
            tty.setcbreak(self.fd)
            sys.stdout.write("\x1b[?1002h\x1b[?1006h")
        sys.stdout.write("\x1b[?1049h\x1b[?25l\x1b[2J")
        return self

    def __exit__(self, *_):
        if not self.nt:
            import termios
            sys.stdout.write("\x1b[?1006l\x1b[?1002l")
            termios.tcsetattr(self.fd, termios.TCSADRAIN, self.previo)
        sys.stdout.write("\x1b[0m\x1b[?25h\x1b[?1049l")
        sys.stdout.flush()

    def leer(self) -> str:
        if self.nt:
            flechas = {"H": "\x1b[A", "P": "\x1b[B", "M": "\x1b[C", "K": "\x1b[D"}
            texto = ""
            while self.nt.kbhit():
                ch = self.nt.getwch()
                texto += flechas.get(self.nt.getwch(), "") if ch in "\x00\xe0" else ch
            return texto
        import select
        datos = b""
        while select.select([self.fd], [], [], 0)[0]:
            trozo = os.read(self.fd, 4096)
            if not trozo:
                return "q"
            datos += trozo
        return datos.decode(errors="ignore")


def a_ansi(q: Cuadro, alfabeto: list[str]) -> str:
    """Traduce un Cuadro a texto ANSI; repite codigos solo cuando cambia el color."""
    letra, color, fondo = q.letra.copy(), q.color, q.color * q.fondo[..., None]
    if q.vuelo is not None:
        r, c = np.rint(q.vuelo.fila).astype(int), np.rint(q.vuelo.col).astype(int)
        ok = (r >= 0) & (c >= 0) & (r < letra.shape[0]) & (c < letra.shape[1])
        ok[ok] = letra[r[ok], c[ok]] < 0
        color = color.copy()
        letra[r[ok], c[ok]], color[r[ok], c[ok]] = q.vuelo.letra[ok], q.vuelo.color[ok]
        fondo[r[ok], c[ok]] = 0
    vacio = letra < 0
    # Cuantizar a pasos de 4 reduce mucho el trafico sin cambio visible.
    frente = np.where(vacio[..., None], 0, color).astype(int) // 4 * 4
    atras = np.where(vacio[..., None], 0, fondo).astype(int) // 4 * 4
    lineas = []
    for fila in range(letra.shape[0]):
        partes, previo = [f"\x1b[{fila + 1};1H"], None
        for l, f, b in zip(letra[fila].tolist(), frente[fila].tolist(), atras[fila].tolist()):
            if (f, b) != previo:
                partes.append(f"\x1b[38;2;{f[0]};{f[1]};{f[2]};48;2;{b[0]};{b[1]};{b[2]}m")
                previo = (f, b)
            partes.append(alfabeto[l] if l >= 0 else " ")
        lineas.append("".join(partes))
    return "".join(lineas)


def _preparar(columnas: int, filas: int) -> Secuencia:
    cfg = Config()
    nube = armar(cfg, Escena.paso_nube(columnas, filas, RAZON, cfg.camara))
    return Secuencia(Escena(nube, cfg, columnas, filas, RAZON), Letras(), cfg, Guion())


def ejecutar(fps: int = 24) -> None:
    if not sys.stdout.isatty() or not sys.stdin.isatty():
        sys.exit("El modo terminal necesita una consola interactiva.")
    with Teclado() as teclado:
        try:
            _bucle(teclado, fps)
        except KeyboardInterrupt:
            pass


def _bucle(teclado: Teclado, fps: int) -> None:
    guion, tamano, sec = Guion(), None, None
    modo, t = "construir", 0.0
    giro, inclinacion, zoom, pausa = 0.0, Config().camara.inclinacion, 1.0, False
    raton, antes, reloj = None, time.perf_counter(), 0.0
    while True:
        actual = shutil.get_terminal_size()
        if actual != tamano:
            tamano = actual
            sec = _preparar(max(20, tamano.columns), max(10, tamano.lines - 1))
            antes = time.perf_counter()
            sys.stdout.write("\x1b[0m\x1b[2J")
        ahora = time.perf_counter()
        dt, antes = min(ahora - antes, 0.2), ahora

        for boton, x, y, final, f1, f2, tecla in TECLA.findall(teclado.leer()):
            flecha = f1 or f2
            if tecla in ("q", "Q", "\x03"):
                return
            if tecla in ("h", "H"):
                modo, t, pausa = "historia", 0.0, False
                continue
            if tecla == " ":
                pausa = not pausa
            elif tecla in ("+", "=") or boton == "64":
                zoom = min(zoom * 1.08, 4.0)
            elif tecla == "-" or boton == "65":
                zoom = max(zoom / 1.08, 0.4)
            elif flecha or boton == "32":
                if modo != "libre":
                    giro, modo = sec.giro(t), "libre"
                if flecha:
                    giro += {"C": 6, "D": -6}.get(flecha, 0)
                    inclinacion += {"A": -4, "B": 4}.get(flecha, 0)
                elif raton:
                    giro += (int(x) - raton[0]) * 1.6
                    inclinacion += (int(y) - raton[1]) * 2.4
                inclinacion = float(np.clip(inclinacion, -89, 89))
            if boton in ("0", "32"):
                raton = (int(x), int(y)) if final == "M" else None

        if not pausa:
            t, reloj = t + dt, reloj + dt
            giro -= 360.0 * dt / guion.vuelta if modo == "libre" else 0.0
        if modo == "construir" and t >= sec.t_pleno:
            modo, giro = "libre", sec.giro(t)
        if modo == "historia" and t >= guion.duracion:
            modo, t = "construir", 0.0

        q = sec.bouquet(giro, inclinacion, zoom, reloj) if modo == "libre" else sec.cuadro(t)
        pie = AYUDA[: tamano.columns - 1].ljust(tamano.columns - 1)
        # 2026: actualizacion sincronizada, evita cortes en terminales compatibles.
        sys.stdout.write("\x1b[?2026h" + a_ansi(q, sec.letras.alfabeto)
                         + f"\x1b[{tamano.lines};1H\x1b[0;38;2;110;90;86;48;2;0;0;0m{pie}\x1b[?2026l")
        sys.stdout.flush()
        time.sleep(max(0.0, 1 / fps - (time.perf_counter() - ahora)))
