// Dibuja la escena en la GPU: puntos, sombra, celdas, guion y letras en vuelo.
import * as S from "./sombreadores.js";
import { destino, programa, textura, usar } from "./gl.js";
import { dibujarFrase } from "./frase.js";
import { azar, limitar, suavizar } from "./util.js";

const TAU = 2 * Math.PI, MUESTRAS = [2, 3], PETALO = 8, LADO = 12;

export class Motor {
  constructor(lienzo, escena, nube, ventana) {
    const gl = lienzo.getContext("webgl2", { alpha: true, antialias: false, depth: false, powerPreference: "high-performance" });
    if (!gl) throw new Error("WebGL2 no disponible");
    Object.assign(this, { gl, lienzo, escena, ventana, nube });
    const g = escena.guion;
    this.pleno = g.negro_inicial + g.construir;
    this.suelta = this.pleno + g.contemplar;
    this.vacio = this.suelta + g.deconstruir;
    this.frase = this.vacio + g.reunir;
    this.prog = {
      puntos: programa(gl, S.PUNTOS_V, S.COLOR_F), petalos: programa(gl, S.PETALOS_V, S.COLOR_F),
      desenfoque: programa(gl, S.PLENO, S.DESENFOQUE_F), celda: programa(gl, S.PLENO, S.CELDA_F),
      estado: programa(gl, S.PLENO, S.ESTADO_F), halo: programa(gl, S.PLENO, S.HALO_F),
      final: programa(gl, S.PLENO, S.FINAL_F), sube: programa(gl, S.SUBE_V, S.PIEZA_F), viaje: programa(gl, S.VIAJE_V, S.PIEZA_F),
    };
    this.nada = gl.createVertexArray();
    this.vaoPuntos = this._vao(nube, [[3, gl.SHORT, true, 0], [3, gl.BYTE, true, 6], [3, gl.UNSIGNED_BYTE, true, 9]], 12);
    this._alfabeto();
    this.propios = [];
    const d = escena.luz.direccion, n = Math.hypot(...d);
    this.luz = d.map((x) => x / n);
  }

  _vao(datos, atributos, paso, divisor = 0) {
    const gl = this.gl, vao = gl.createVertexArray(), b = gl.createBuffer();
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, b);
    gl.bufferData(gl.ARRAY_BUFFER, datos, gl.STATIC_DRAW);
    atributos.forEach(([n, tipo, norma, lugar], i) => {
      gl.enableVertexAttribArray(i);
      gl.vertexAttribPointer(i, n, tipo, norma, paso, lugar);
      gl.vertexAttribDivisor(i, divisor);
    });
    gl.bindVertexArray(null);
    return { vao, b, borrar: () => { gl.deleteBuffer(b); gl.deleteVertexArray(vao); } };
  }

  _alfabeto() {
    const { palabras, codigo } = this.escena;
    const usadas = new Set(Object.values(palabras).join("") + codigo.lineas.flat().map(([x]) => x).join(""));
    usadas.delete(" ");
    this.letras = ["", " ", ...usadas]; // 0 = celda vacia
    this.indice = new Map(this.letras.map((ch, i) => [ch, i]));
    const ancho = Math.max(...Object.values(palabras).map((p) => p.length));
    const tabla = new Uint8Array(ancho * 9 * 4);
    this.largo = new Int32Array(9).fill(1);
    this.textos = [];
    for (const [m, texto] of Object.entries(palabras)) {
      this.textos[m] = [...texto].map((ch) => this.indice.get(ch));
      this.largo[m] = this.textos[m].length;
      this.textos[m].forEach((k, i) => { tabla[(m * ancho + i) * 4] = k; });
    }
    this.palabras = textura(this.gl, ancho, 9, tabla);
  }

  letraDe(m, col, fila) { return this.textos[m][(col + 7 * fila) % this.largo[m]]; }

  // Angulo del bouquet: derecha a izquierda, con freno al deshacerse.
  giro(t) {
    const freno = this.vacio - this.suelta, x = limitar(t - this.suelta, 0, freno);
    return 10 - (360 * (Math.min(t, this.suelta) + x - (x * x) / (2 * freno))) / this.escena.guion.vuelta;
  }

  // zona y hueco en pixeles reales: { x, y, w, h }.
  medir(ancho, alto, zona, hueco, dpr) {
    const { gl, escena } = this, cam = escena.camara;
    this.propios.forEach((x) => (x.borrar ? x.borrar() : gl.deleteTexture(x)));
    this.lienzo.width = ancho; this.lienzo.height = alto;
    const unidad = Math.max(cam.ancho_visible / zona.w, cam.alto_visible / zona.h) * 0.95; // mundo por pixel
    // REVIEW: 175 celdas por bouquet, como el video. Menos = letras mas grandes.
    this.cw = limitar(Math.round(cam.ancho_visible / unidad / 175), 5, 12);
    this.ch = Math.round((this.cw / 0.6) * 0.98);
    Object.assign(this, { ancho, alto, hueco, dpr, cols: Math.ceil(ancho / this.cw), filas: Math.ceil(alto / this.ch) });
    this.razon = this.ch / this.cw; this.tam = unidad * this.cw;
    this.centro = [(zona.x + zona.w / 2) / this.cw, (zona.y + zona.h / 2) / this.ch];
    const { cols, filas } = this;
    this.g = destino(gl, cols * MUESTRAS[0], filas * MUESTRAS[1], { profundidad: true });
    this.b1 = destino(gl, this.g.w, this.g.h); this.b2 = destino(gl, this.g.w, this.g.h);
    this.flor = destino(gl, cols, filas); this.petalo = destino(gl, cols, filas);
    this.estado = destino(gl, cols, filas, { n: 2 });
    this.h1 = destino(gl, cols, filas); this.h2 = destino(gl, cols, filas, { filtro: gl.LINEAR });
    this.propios = [this.g, this.b1, this.b2, this.flor, this.petalo, this.estado, this.h1, this.h2];
    this._atlas(); this._lluvia(); this._rutas();
  }

  _atlas() {
    const { cw, ch, letras, gl } = this;
    const c = Object.assign(document.createElement("canvas"), { width: cw * letras.length, height: ch }).getContext("2d", { willReadFrequently: true });
    c.fillRect(0, 0, c.canvas.width, ch);
    c.fillStyle = "#fff"; c.font = `700 ${cw / 0.6}px "JetBrains Mono"`; c.textBaseline = "alphabetic";
    letras.forEach((x, i) => {
      c.save(); c.beginPath(); c.rect(i * cw, 0, cw, ch); c.clip();
      c.fillText(x, i * cw, ch * 0.5 + (cw / 0.6) * 0.36); c.restore();
    });
    this.atlas = textura(gl, c.canvas.width, ch, new Uint8Array(c.getImageData(0, 0, c.canvas.width, ch).data.buffer));
    this.propios.push(this.atlas);
  }

  _lluvia() {
    const { gl, cols, filas, tam, razon, centro, escena } = this, a = escena.petalos, r = azar(41);
    const w = cols * tam, h = filas * razon * tam;
    const n = Math.round(limitar((a.cantidad * w * h) / 55, 30, 140));
    this.altoLluvia = 1.25 * Math.max(h, escena.camara.alto_visible);
    this.baseY = (centro[1] / filas - 0.5) * h;
    const medioX = (cols / 2 - centro[0]) * tam, datos = new Float32Array(n * 12);
    for (let i = 0; i < n; i++) datos.set([
      medioX + 1.25 * w * (((i * 0.618 + r.entre(0, 0.25)) % 1) - 0.5), (this.altoLluvia * (i + r())) / n,
      r.entre(...a.fondo), r.entre(...a.tamano),
      r() * TAU, r() * TAU, r() * TAU, r.entre(...a.caida),
      r.entre(0.25, 0.6), r.entre(0.25, 0.6), r.entre(0.25, 0.6), r.entre(0.1, 0.34)], i * 12);
    const su = [], indices = [];
    for (let i = 0; i < LADO; i++) for (let j = 0; j < LADO; j++) {
      su.push(i / (LADO - 1), (2 * j) / (LADO - 1) - 1);
      if (i && j) { const k = i * LADO + j; indices.push(k, k - 1, k - LADO, k - 1, k - LADO - 1, k - LADO); }
    }
    const vao = gl.createVertexArray(), b = [0, 1, 2].map(() => gl.createBuffer());
    gl.bindVertexArray(vao);
    gl.bindBuffer(gl.ARRAY_BUFFER, b[0]); gl.bufferData(gl.ARRAY_BUFFER, new Float32Array(su), gl.STATIC_DRAW);
    gl.enableVertexAttribArray(0); gl.vertexAttribPointer(0, 2, gl.FLOAT, false, 0, 0);
    gl.bindBuffer(gl.ARRAY_BUFFER, b[1]); gl.bufferData(gl.ARRAY_BUFFER, datos, gl.STATIC_DRAW);
    for (let i = 1; i < 4; i++) { gl.enableVertexAttribArray(i); gl.vertexAttribPointer(i, 4, gl.FLOAT, false, 48, (i - 1) * 16); gl.vertexAttribDivisor(i, 1); }
    gl.bindBuffer(gl.ELEMENT_ARRAY_BUFFER, b[2]); gl.bufferData(gl.ELEMENT_ARRAY_BUFFER, new Uint16Array(indices), gl.STATIC_DRAW);
    gl.bindVertexArray(null);
    this.hojas = { vao, n, indices: indices.length, borrar: () => { b.forEach((x) => gl.deleteBuffer(x)); gl.deleteVertexArray(vao); } };
    this.propios.push(this.hojas);
  }

  // Letras que suben al construir y letras que viajan hasta la frase.
  _rutas() {
    const { gl, cols, filas, escena, ventana, dpr } = this, total = cols * filas, r = azar(23), g = escena.guion;
    this._bouquet(this.giro(this.vacio), escena.camara.inclinacion, 1);
    const flor = new Uint8Array(total * 4);
    gl.bindFramebuffer(gl.FRAMEBUFFER, this.flor.f);
    gl.readPixels(0, 0, cols, filas, gl.RGBA, gl.UNSIGNED_BYTE, flor);
    const origen = [];
    for (let i = 0; i < total; i++) if (flor[i * 4 + 3]) origen.push(i);
    const arriba = Math.floor(origen[0] / cols) - 1, abajo = Math.floor(origen.at(-1) / cols) + 1;
    this.rango = [arriba, abajo];

    const ruido = new Uint8Array(total * 4).map(() => Math.floor(r() * 256));
    this.azar = textura(gl, cols, filas, ruido);
    const sube = [];
    for (let i = 0; i < total; i++) if (r() < 0.3) sube.push(i % cols, Math.floor(i / cols), r.normal(0, 9), r.entre(7, 26));
    this.sube = this._vao(new Float32Array(sube), [[4, gl.FLOAT, false, 0]], 16);
    this.sube.n = sube.length / 4;

    const letrero = dibujarFrase(cols, filas, this.razon, g.frase, escena.rosas);
    this.letrero = textura(gl, cols, filas, letrero);
    const destinos = [];
    for (let i = 0; i < total; i++) if (letrero[i * 4 + 3]) destinos.push(i);
    const n = destinos.length;
    // Orden por columna: los caminos no se cruzan de extremo a extremo.
    const ordenar = (v) => v.map((i) => [i, (i % cols) + r.normal(0, cols * 0.1)]).sort((a, b) => a[1] - b[1]).map(([i]) => i);
    const salen = ordenar(Array.from({ length: n }, () => origen[Math.floor(r() * origen.length)]));
    const llegan = ordenar(destinos);
    const codigo = r.mezclar(ventana.letrasFinales(this.suelta, g.deconstruir).filter((d) => d.ch !== " "));
    const quien = new Map(r.mezclar([...Array(n).keys()]).slice(0, Math.min(codigo.length, Math.floor((n * 2) / 5))).map((k, i) => [k, codigo[i]]));

    const llega = new Uint8Array(total * 4), datos = new ArrayBuffer(n * 48);
    const f = new Float32Array(datos), c = new Uint8Array(datos);
    this.llegaIni = this.vacio + 0.35 * g.reunir; this.llegaDur = 0.63 * g.reunir;
    for (let k = 0; k < n; k++) {
      const o = salen[k], d = llegan[k], de = quien.get(k);
      let x = o % cols, y = Math.floor(o / cols), color = flor.subarray(o * 4, o * 4 + 3), letra = this.letraDe(flor[o * 4 + 3], x, y);
      const altura = limitar((abajo - y) / (abajo - arriba), 0, 1);
      let sale = this.suelta + (g.deconstruir * (0.8 * (1 - altura) + (0.14 * ruido[o * 4 + 1]) / 255)) / 0.94;
      if (de) {
        x = (de.x * dpr) / this.cw; y = (de.y * dpr) / this.ch;
        color = ventana.color(de.clase); letra = this.indice.get(de.ch); sale = de.sale;
      }
      const hi = Math.floor(r() * 256), lo = Math.floor(r() * 256), dx = d % cols, dy = Math.floor(d / cols);
      llega[d * 4] = hi; llega[d * 4 + 1] = lo;
      f.set([x, y, dx, dy, sale, this.llegaIni + (this.llegaDur * (hi + lo / 255)) / 255, r() * TAU,
        letra * 256 + this.letraDe(1, dx, dy), r.normal(0, 0.16) * cols, r.normal(-0.1, 0.1) * filas], k * 12);
      c.set(color, k * 48 + 40); c.set(letrero.subarray(d * 4, d * 4 + 3), k * 48 + 44);
    }
    this.llega = textura(gl, cols, filas, llega);
    this.viaje = this._vao(datos, [[4, gl.FLOAT, false, 0], [4, gl.FLOAT, false, 16], [2, gl.FLOAT, false, 32],
      [4, gl.UNSIGNED_BYTE, true, 40], [4, gl.UNSIGNED_BYTE, true, 44]], 48);
    this.viaje.n = n;
    this.propios.push(this.azar, this.sube, this.letrero, this.llega, this.viaje);
  }

  _camara(u, zoom) {
    const { gl, escena } = this;
    gl.uniform2f(u.uRejilla, this.cols, this.filas); gl.uniform2fv(u.uCentro, this.centro);
    gl.uniform1f(u.uTam, this.tam); gl.uniform1f(u.uRazon, this.razon);
    gl.uniform1f(u.uZoom, zoom); gl.uniform1f(u.uDist, escena.camara.distancia);
    gl.uniform3fv(u.uLuz, this.luz); gl.uniform1f(u.uTraspaso, escena.luz.translucidez);
    gl.uniform1fv(u.uAmbiente, escena.ambiente); gl.uniform1fv(u.uEspecular, escena.especular);
  }

  _limpiar() {
    const { gl } = this;
    gl.enable(gl.DEPTH_TEST); gl.clearColor(0, 0, 0, 0);
    gl.clear(gl.COLOR_BUFFER_BIT | gl.DEPTH_BUFFER_BIT);
  }

  _pleno(prog, d, texturas, datos = () => {}) {
    const { gl } = this;
    usar(gl, prog, d, texturas); datos(prog.u);
    gl.bindVertexArray(this.nada); gl.drawArrays(gl.TRIANGLES, 0, 3);
  }

  _celdas(d, sombra) {
    const { gl, g, b2, prog } = this, l = this.escena.luz;
    this._pleno(prog.celda, d, { uColor: g.colores[0], uZ: g.z, uMedio: b2.colores[0] }, (u) => {
      gl.uniform1i(u.uSombra, sombra); gl.uniform1f(u.uBrillo, l.brillo);
      gl.uniform1f(u.uOclusion, l.oclusion); gl.uniform1f(u.uContorno, l.contorno);
    });
  }

  _bouquet(giro, inclinacion, zoom) {
    const { gl, g, escena, prog } = this, { u } = prog.puntos;
    const a = (giro * Math.PI) / 180, b = (inclinacion * Math.PI) / 180;
    const cg = Math.cos(a), sg = Math.sin(a), ci = Math.cos(b), si = Math.sin(b);
    usar(gl, prog.puntos, g); this._limpiar(); this._camara(u, zoom);
    gl.uniformMatrix3fv(u.uRot, false, [cg, si * sg, -ci * sg, 0, ci, si, sg, -si * cg, ci * cg]);
    gl.uniform1f(u.uEscala, escena.escala); gl.uniform1f(u.uCentroY, escena.camara.centro_y);
    gl.uniform1f(u.uPunto, (1.25 * escena.paso * MUESTRAS[0]) / this.tam);
    gl.bindVertexArray(this.vaoPuntos.vao);
    for (const [m, desde, cuantos] of escena.rangos) { gl.uniform1i(u.uMaterial, m); gl.drawArrays(gl.POINTS, desde, cuantos); }
    gl.disable(gl.DEPTH_TEST);
    const radio = (tam, eje) => Math.max(1, Math.round(eje ? ((tam * zoom) / (this.tam * this.razon)) * MUESTRAS[1] : ((tam * zoom) / this.tam) * MUESTRAS[0]));
    for (const eje of [0, 1]) this._pleno(prog.desenfoque, eje ? this.b2 : this.b1, { uZ: g.z, uPrevio: eje ? this.b1.colores[0] : this.nulo() }, (v) => {
      gl.uniform1i(v.uSegundo, eje); gl.uniform2i(v.uEje, 1 - eje, eje); gl.uniform2f(v.uRadio, radio(0.16, eje), radio(0.06, eje));
    });
    this._celdas(this.flor, 1);
  }

  nulo() { return (this.vacia ??= textura(this.gl, 1, 1)); }

  _petalos(t) {
    const { gl, g, escena, prog, hojas } = this, { u } = prog.petalos;
    usar(gl, prog.petalos, g); this._limpiar(); this._camara(u, 1);
    gl.uniform1f(u.uT, t); gl.uniform1f(u.uAlto, this.altoLluvia); gl.uniform1f(u.uBaseY, this.baseY);
    gl.uniform3fv(u.uGamas, escena.gamas.flat(2).map((x) => x / 255));
    gl.bindVertexArray(hojas.vao);
    gl.drawElementsInstanced(gl.TRIANGLES, hojas.indices, gl.UNSIGNED_SHORT, 0, hojas.n);
    gl.disable(gl.DEPTH_TEST);
    this._celdas(this.petalo, 0);
  }

  // t: segundo del guion, o null para el modo libre. reloj: tiempo de los petalos.
  dibujar({ t, reloj, giro, inclinacion, zoom }) {
    const { gl, prog, escena, hueco } = this, g = escena.guion, libre = t === null;
    if (libre) t = this.pleno;
    const avance = libre ? 1 : t < g.negro_inicial ? 0 : t >= this.pleno ? 1 : this.ventana.frenteDe((t - g.negro_inicial) / g.construir);
    const hayFlor = avance > 0 && t < this.vacio;
    if (hayFlor) this._bouquet(giro, inclinacion, zoom);
    this._petalos(reloj);
    const p = escena.petalos;
    const nivel = libre ? p.luz : (p.luz + (p.luz_frase - p.luz) * suavizar(this.vacio, this.frase, t)) * suavizar(0.3, 4, t);
    const palabras = (u) => gl.uniform1iv(u.uLargo, this.largo);
    this._pleno(prog.estado, this.estado, { uFlor: this.flor.colores[0], uPetalo: this.petalo.colores[0], uAzar: this.azar,
      uFrase: this.letrero, uLlega: this.llega, uPalabras: this.palabras }, (u) => {
      palabras(u);
      gl.uniform1f(u.uT, t); gl.uniform1f(u.uAvance, avance); gl.uniform1i(u.uHayFlor, hayFlor);
      gl.uniform1f(u.uDeshace, limitar((t - this.suelta) / g.deconstruir, 0, 1));
      gl.uniform1f(u.uNivel, nivel); gl.uniform1f(u.uRelleno, escena.luz.relleno_celda);
      gl.uniform1f(u.uLlegaIni, this.llegaIni); gl.uniform1f(u.uLlegaDur, this.llegaDur); gl.uniform2fv(u.uFilas, this.rango);
    });
    for (const eje of [0, 1]) this._pleno(prog.halo, eje ? this.h2 : this.h1, { uOrigen: eje ? this.h1.colores[0] : this.estado.colores[0] },
      (u) => { gl.uniform2i(u.uEje, 1 - eje, eje); gl.uniform1i(u.uPrimero, !eje); });

    const opaca = libre ? 1 : suavizar(0.1, 0.7, t) * (1 - suavizar(this.vacio - 1.2, this.vacio + 0.6, t));
    const caja = [hueco.x, hueco.y, hueco.x + hueco.w, hueco.y + hueco.h];
    this._pleno(prog.final, null, { uEstado: this.estado.colores[0], uLetra: this.estado.colores[1], uHalo: this.h2.colores[0], uAtlas: this.atlas }, (u) => {
      gl.uniform2i(u.uCelda, this.cw, this.ch); gl.uniform2f(u.uPantalla, this.ancho, this.alto);
      gl.uniform4fv(u.uHueco, caja); gl.uniform1f(u.uVentana, opaca);
    });

    // Letras sueltas: se conserva el valor mas brillante.
    if (libre) return;
    const volar = (pr, texturas, malla, tapar, datos) => {
      usar(gl, pr, null, { ...texturas, uAtlas: this.atlas });
      gl.uniform2f(pr.u.uPantalla, this.ancho, this.alto); gl.uniform2f(pr.u.uCeldaPx, this.cw, this.ch);
      gl.uniform4fv(pr.u.uHueco, caja); gl.uniform1i(pr.u.uTapar, tapar); datos(pr.u);
      gl.enable(gl.BLEND); gl.blendEquation(gl.MAX);
      gl.bindVertexArray(malla.vao); gl.drawArrays(gl.POINTS, 0, malla.n);
      gl.disable(gl.BLEND);
    };
    if (avance > 0 && avance < 1) volar(prog.sube, { uFlor: this.flor.colores[0], uAzar: this.azar, uPalabras: this.palabras }, this.sube, 1, (u) => {
      palabras(u); gl.uniform1f(u.uAvance, avance); gl.uniform2fv(u.uFilas, this.rango);
    });
    if (t > this.suelta && t < this.frase) volar(prog.viaje, {}, this.viaje, 0, (u) => gl.uniform1f(u.uT, t));
  }
}
