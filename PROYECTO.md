# Proyecto: bouquet para Carla

Decisiones en formato pregunta y respuesta.

**Que es?**
Un bouquet 3D hecho de palabras. Gira en la terminal y tambien como video.

**De donde sale la tecnica?**
De [Lale Buketi](https://halilcolak.com/kaynak-kodlar/lale-buketi), de Halil Çolak: nube de puntos 3D,
celda de texto que conserva el punto mas cercano, luz, contorno por profundidad y palabras como textura.
El codigo es propio, salvo el tulipan, que adapta su perfil, colores y vetas de cerca.

**Que cambia frente a la referencia?**

| Tema | Referencia | Aqui |
|---|---|---|
| Vista | un angulo fijo, imagen | 360 grados, terminal y video |
| Flores | tulipanes | lirios blancos, rosas durazno, tulipanes |
| Armado | papel y lazo | tallos en espiral y lazo |
| Celda | un z-buffer por celda | 2x3 muestras por celda, evita parpadeo al girar |
| Fondo | rayos y polvo | negro puro con petalos que caen detras |

**Que rosado?**
Durazno intenso, variante D. Las variantes A, B y C siguen en `config.py`.

**Que cuenta el video?**
1. En una terminal se escribe `python flowers_4_carli.py`.
2. El codigo aparece y las flores crecen con el, de abajo hacia arriba.
3. El bouquet gira despacio, de derecha a izquierda.
4. Flores y codigo se deshacen de arriba hacia abajo.
5. Esas letras forman: te amo mi amor, mi Carla con c.
6. Vuelve al negro.

**El codigo de la ventana es real?**
Si. Se lee de `flowers_4_carli.py`, el archivo que genera las flores. Si cambia, el video cambia.
En el giro se ilumina la fila de la flor que mira a la camara. Pie de ventana: datos de cada cuadro.
La escritura es una representacion lenta: calcular el bouquet toma cerca de un segundo.

**Que palabras lleva cada parte?**

| Parte | Palabras |
|---|---|
| Rosas | Carla, amor, nosotros |
| Lirios | paz, un pájaro, confianza |
| Tulipanes | admiración, dedicación, Carla |
| Estambres | velitas |
| Tallos | entrelazar |
| Hojas | dormitar |
| Cinta | farid, Carla, nosotros |

**Es ASCII estricto?**
Casi. Se conservan las tildes (á, ó) para no escribir mal las palabras.

**Por que no Node?**
Python cubre todo: numpy calcula, Pillow dibuja letras, ffmpeg codifica. Node sumaria una dependencia sin aporte.

**Como funciona la version web?**
Python exporta los puntos que calcula `armar()` y el navegador los dibuja con la misma luz, celdas y guion.
No ejecuta Python: la ventana muestra el archivo que genero esos datos.
La historia termina en la frase y se queda ahi, sin volver al negro.
`noindex` pide a buscadores no listarla, pero cualquiera con el enlace puede verla.

**Que falta verificar?**
Buscar `REVIEW` en `bouquet/config.py`. La posicion de cada flor se ajusta en `FLORES`,
al final de `flowers_4_carli.py`. La pagina de referencia no declara licencia:
pedir permiso al autor antes de un uso comercial.
