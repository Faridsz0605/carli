# carli

Bouquet 3D de lirios blancos, rosas durazno y tulipanes, formado por palabras.

## Uso

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python -m bouquet            # interactivo en la terminal
python -m bouquet video      # genera bouquet.mp4 (requiere ffmpeg)
python -m bouquet imagen     # genera bouquet.png
```

El video final esta en `video/bouquet.mp4`.

## Terminal

Requiere color de 24 bits: iTerm2, Kitty, WezTerm, Windows Terminal, VS Code.
Maximizar la ventana y reducir la letra: mas celdas, mas detalle.

| Control | Accion |
|---|---|
| Flechas, arrastrar con raton | mover en el espacio |
| `+` `-`, rueda | zoom |
| Espacio | pausar |
| `h` | historia completa, con frase final |
| `q` | salir |

En Windows el raton no esta disponible; usar flechas.

## Archivos

| Archivo | Contenido |
|---|---|
| `bouquet/config.py` | colores, palabras, tiempos, frase |
| `bouquet/armado.py` | posicion de cada flor, tallos, follaje |
| `bouquet/flores.py` | geometria de flores, hojas y lazo |
| `bouquet/geometria.py` | curvas, petalos, normales |
| `bouquet/escena.py` | proyeccion, profundidad, luz |
| `bouquet/secuencia.py` | construccion, deconstruccion, frase |
| `bouquet/lienzo.py`, `video.py`, `terminal.py` | salidas |

Decisiones del proyecto: [PROYECTO.md](PROYECTO.md).

## Creditos

Tecnica basada en [Lale Buketi](https://halilcolak.com/kaynak-kodlar/lale-buketi) de Halil Çolak.
Tipografia Courgette, licencia OFL (`bouquet/fuentes/`).
