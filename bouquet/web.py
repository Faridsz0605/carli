"""Exporta los datos del bouquet para el visor web de docs/ (GitHub Pages)."""

from __future__ import annotations

import gzip
import json
import shutil
from dataclasses import asdict
from pathlib import Path

import numpy as np

import flowers_4_carli as codigo

from .config import CINTA, GUION_VIDEO, PALABRAS, ROSADOS, SEPARADOR, Config, Petalos
from .escena import AMBIENTE, ESPECULAR
from .ventana import TINTES, Ventana

PASO = 0.025  # REVIEW: separacion entre puntos. Menor = mas detalle y mas descarga.
ESCALA = 4.5  # las posiciones se guardan como enteros en [-ESCALA, ESCALA]


def exportar(carpeta: str = "docs") -> None:
    destino = Path(carpeta) / "datos"
    destino.mkdir(parents=True, exist_ok=True)
    cfg = Config()
    pos, nrm, color, material = codigo.armar(cfg, PASO)
    orden = np.argsort(material, kind="stable")
    punto = np.dtype([("p", "<i2", 3), ("n", "i1", 3), ("c", "u1", 3)])
    datos = np.zeros(len(pos), punto)
    datos["p"] = np.clip(np.rint(pos[orden] / ESCALA * 32767), -32767, 32767)
    datos["n"] = np.clip(np.rint(nrm[orden] * 127), -127, 127)
    datos["c"] = np.clip(np.rint(color[orden]), 0, 255)
    # mtime fijo: mismos datos, mismo archivo.
    (destino / "nube.bin.gz").write_bytes(gzip.compress(datos.tobytes(), 9, mtime=0))
    rangos = [[int(m), int((material < m).sum()), int((material == m).sum())]
              for m in range(1, CINTA + 1)]

    v = Ventana(1080, 1920, GUION_VIDEO)
    clases = {tinte: nombre for nombre, tinte in TINTES.items()}
    lineas = []
    for texto, tinta in zip(v.lineas, v.tinta):
        tramos: list[list[str]] = []
        for ch, tono in zip(texto, tinta):
            clase = clases.get(tono, "")
            if tramos and (tramos[-1][1] == clase or ch == " "):
                tramos[-1][0] += ch
            else:
                tramos.append([ch, clase])
        lineas.append(tramos)
    c = cfg.colores
    rosas = ROSADOS[cfg.rosado]
    escena = dict(
        paso=PASO, escala=ESCALA, puntos=len(datos), rangos=rangos,
        camara=asdict(cfg.camara), luz=asdict(cfg.luz),
        ambiente=np.round(AMBIENTE.astype(float), 3).tolist(),
        especular=np.round(ESPECULAR.astype(float), 3).tolist(),
        palabras={m: SEPARADOR.join(p) + SEPARADOR for m, p in PALABRAS.items()},
        guion=asdict(GUION_VIDEO), rosas=rosas, petalos=asdict(Petalos()),
        gamas=[rosas[:3], rosas[1:], (c.tulipan_filo, c.tulipan, c.tulipan_hondo)],
        codigo=dict(
            lineas=lineas, fin=np.round(v.fin, 6).tolist(), tramos=v.tramos, tabla=v.tabla,
            frente=[round(v.frente(x), 4) for x in np.linspace(0, 1, 801)],
            flores=[[fila, f[0].__name__, f[1], f[2]] for fila, f in zip(v.filas_flor, codigo.FLORES)],
        ),
    )
    (destino / "escena.json").write_text(
        json.dumps(escena, ensure_ascii=False, separators=(",", ":")), encoding="utf-8")
    shutil.copy(codigo.__file__, Path(carpeta) / "flowers_4_carli.py")
    peso = (destino / "nube.bin.gz").stat().st_size / 1e6
    print(f"{len(datos):,} puntos, {peso:.1f} MB en {destino}")
