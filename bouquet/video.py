"""Genera el video cuadro a cuadro en paralelo y lo codifica con ffmpeg."""

from __future__ import annotations

import multiprocessing as mp
import os
import shutil
import subprocess
import sys
import time

from flowers_4_carli import armar

from .config import GUION_VIDEO, Config
from .escena import Escena
from .lienzo import Lienzo
from .secuencia import Secuencia
from .ventana import Ventana

EJE_Y = 0.335  # el bouquet sube para dejar lugar a la ventana de codigo

_taller: tuple | None = None


def preparar(ancho: int, alto: int, letra: int, fuente: str | None = None) -> tuple[Lienzo, Secuencia, Ventana]:
    cfg = Config()
    lienzo = Lienzo(ancho, alto, letra, fuente)
    medidas = lienzo.columnas, lienzo.filas, lienzo.razon
    nube = armar(cfg, Escena.paso_nube(*medidas, cfg.camara))
    ventana = Ventana(ancho, alto, GUION_VIDEO, fuente)
    escena = Escena(nube, cfg, *medidas, eje_y=EJE_Y)
    secuencia = Secuencia(escena, lienzo.letras, cfg, GUION_VIDEO, ventana, (lienzo.celda_w, lienzo.celda_h))
    return lienzo, secuencia, ventana


def _iniciar(*args) -> None:
    global _taller
    _taller = preparar(*args)


def _cuadro(t: float) -> bytes:
    lienzo, secuencia, ventana = _taller
    return lienzo.pintar(secuencia.cuadro(t), ventana=ventana, t=t).tobytes()


def exportar(salida: str, ancho=1080, alto=1920, letra=10, fps=30, calidad=20, fuente=None,
             procesos: int | None = None) -> None:
    if not shutil.which("ffmpeg"):
        sys.exit("Falta ffmpeg en el PATH.")
    total = round(GUION_VIDEO.duracion * fps)
    orden = ["ffmpeg", "-y", "-loglevel", "error", "-f", "rawvideo", "-pix_fmt", "rgb24",
             "-s", f"{ancho}x{alto}", "-r", str(fps), "-i", "-",
             "-vf", "scale=out_color_matrix=bt709:out_range=tv", "-c:v", "libx264", "-preset", "medium",
             "-crf", str(calidad), "-pix_fmt", "yuv420p", "-colorspace", "bt709",
             "-color_primaries", "bt709", "-color_trc", "bt709", "-movflags", "+faststart", salida]
    os.environ.setdefault("OMP_NUM_THREADS", "1")
    os.environ.setdefault("OPENBLAS_NUM_THREADS", "1")
    inicio = time.time()
    codificador = subprocess.Popen(orden, stdin=subprocess.PIPE)
    with mp.get_context("spawn").Pool(procesos or os.cpu_count(), _iniciar,
                                      (ancho, alto, letra, fuente)) as grupo:
        for i, cuadro in enumerate(grupo.imap(_cuadro, (k / fps for k in range(total)), chunksize=2), 1):
            codificador.stdin.write(cuadro)
            if i % fps == 0 or i == total:
                print(f"\r{i}/{total} cuadros  {time.time() - inicio:5.0f} s", end="", flush=True)
    codificador.stdin.close()
    if codificador.wait():
        sys.exit("\nffmpeg termino con error.")
    print(f"\nGuardado: {salida}")
