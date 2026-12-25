# carli

Bouquet 3D de lirios blancos, rosas durazno y tulipanes, formado por palabras.

## Uso

```bash
python3 -m venv .venv && source .venv/bin/activate   # Windows: .venv\Scripts\activate
pip install -r requirements.txt

python flowers_4_carli.py          # interactivo en la terminal
python flowers_4_carli.py video    # genera bouquet.mp4 (requiere ffmpeg)
python flowers_4_carli.py imagen   # genera bouquet.png
```

El video final esta en `video/bouquet.mp4`.

## Version web

`docs/` es un sitio estatico: mismo bouquet, dibujado en el navegador con WebGL2.
Publicar: Settings, Pages, Deploy from a branch, carpeta `/docs`.

```bash
python flowers_4_carli.py web                  # actualiza docs/ tras cambiar flores, colores o frase
python -m http.server 8000 --directory docs    # probar en http://localhost:8000
```

Botones: `repetir` cuenta la historia, `explorar` deja mover el bouquet, `código` abre el archivo.
`?t=50` en la direccion empieza en ese segundo. Sin WebGL2 se muestra `docs/bouquet.mp4`,
que no se actualiza solo.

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
| `flowers_4_carli.py` | geometria y posicion de cada flor; es el codigo que se ve en el video |
| `bouquet/config.py` | colores, palabras, tiempos, frase, petalos |
| `bouquet/nube.py` | acumulador de puntos 3D |
| `bouquet/geometria.py` | curvas, petalos, normales |
| `bouquet/escena.py` | proyeccion, profundidad, luz |
| `bouquet/secuencia.py` | construccion, deconstruccion, frase, petalos de fondo |
| `bouquet/ventana.py` | ventana de codigo del video |
| `bouquet/web.py`, `docs/` | datos y visor para GitHub Pages |
| `bouquet/lienzo.py`, `video.py`, `terminal.py` | salidas |

Decisiones del proyecto: [PROYECTO.md](PROYECTO.md).

## Creditos

Tecnica basada en [Lale Buketi](https://halilcolak.com/kaynak-kodlar/lale-buketi) de Halil Çolak.
Tipografias Courgette y JetBrains Mono, licencia OFL (`bouquet/fuentes/`, `docs/fuentes/`).
