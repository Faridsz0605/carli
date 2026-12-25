"""Entrada: python flowers_4_carli.py [terminal | imagen | video | web]"""

from __future__ import annotations

import argparse


def main() -> None:
    ap = argparse.ArgumentParser(prog="flowers_4_carli.py", description="Bouquet 3D hecho de letras.")
    sub = ap.add_subparsers(dest="modo")
    ver = sub.add_parser("terminal", help="interactivo en la consola (por defecto)")
    ver.add_argument("--fps", type=int, default=24)
    for nombre, salida in (("imagen", "bouquet.png"), ("video", "bouquet.mp4")):
        p = sub.add_parser(nombre, help=f"genera {salida}")
        p.add_argument("--salida", default=salida)
        p.add_argument("--ancho", type=int, default=1080)
        p.add_argument("--alto", type=int, default=1920)
        p.add_argument("--letra", type=int, default=10, help="tamano de letra en px")
        p.add_argument("--fuente", help="ruta a una fuente monoespaciada .ttf")
        if nombre == "imagen":
            p.add_argument("--segundo", type=float, default=30.0, help="instante del guion")
        else:
            p.add_argument("--fps", type=int, default=30)
            p.add_argument("--calidad", type=int, default=23, help="CRF: menor es mejor y mas pesado")
    sub.add_parser("web", help="actualiza los datos de docs/ para GitHub Pages")
    args = ap.parse_args()

    if args.modo == "imagen":
        from PIL import Image

        from .video import preparar
        lienzo, secuencia, ventana = preparar(args.ancho, args.alto, args.letra, args.fuente)
        Image.fromarray(lienzo.pintar(secuencia.cuadro(args.segundo), ventana=ventana, t=args.segundo)).save(args.salida)
        print(f"Guardado: {args.salida}")
    elif args.modo == "video":
        from .video import exportar
        exportar(args.salida, args.ancho, args.alto, args.letra, args.fps, args.calidad, args.fuente)
    elif args.modo == "web":
        from .web import exportar
        exportar()
    else:
        from .terminal import ejecutar
        ejecutar(getattr(args, "fps", 24))


if __name__ == "__main__":
    main()
