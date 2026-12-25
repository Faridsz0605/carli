// Ventana de terminal: escribe el archivo real que genero las flores.
import { azar, limitar, suavizar } from "./util.js";

const $ = (id) => document.getElementById(id);
const TONOS = { lirio: "120 116 108", tulipan: "150 44 76", rosa: "150 82 66", boton: "96 116 70" };

export class Ventana {
  constructor(codigo, guion) {
    Object.assign(this, codigo, { guion, caja: $("ventana"), rollo: $("rollo"), hoja: $("codigo") });
    this.textos = this.lineas.map((t) => t.map(([x]) => x).join(""));
    this.colores = new Map();
    this.renglones = this.lineas.map((tramos, i) => {
      const fila = document.createElement("div"), b = document.createElement("b");
      fila.className = i ? "renglon" : "renglon orden";
      if (i) fila.dataset.n = i;
      for (const [texto, clase] of tramos) {
        const s = document.createElement("span");
        s.textContent = texto; if (clase) s.className = clase;
        b.append(s);
      }
      fila.append(b); this.hoja.append(fila);
      return fila;
    });
    this.cursor = Object.assign(document.createElement("i"), { className: "cursor" });
    this.hoja.append(this.cursor);
    for (const [fila, flor] of this.flores) {
      this.renglones[fila].classList.add("flor");
      this.renglones[fila].style.setProperty("--tono", TONOS[flor]);
    }
    this.vistas = 0;
  }

  ubicar({ x, y, w, h }) {
    Object.assign(this.caja.style, { left: `${x}px`, top: `${y}px`, width: `${w}px`, height: `${h}px` });
    const letra = limitar((w - 28) / (97 * 0.6), 7, 13);
    this.alto = Math.round(letra * 1.32);
    document.documentElement.style.setProperty("--letra", `${letra}px`);
    document.documentElement.style.setProperty("--renglon", `${this.alto}px`);
    this.ancho = letra * 0.6;
    const r = this.rollo.getBoundingClientRect();
    this.marco = { x: r.left + 12, y: r.top };
    this.visibles = Math.max(4, Math.floor(r.height / this.alto));
    this.restaurar();
  }

  // Posicion de escritura en funcion del tiempo, igual que en el video.
  posicion(t) {
    const g = this.guion;
    if (t < g.negro_inicial) return [0, Math.round(limitar((t - 0.7) / (g.negro_inicial - 1.1), 0, 1) * this.textos[0].length)];
    const a = Math.min((t - g.negro_inicial) / g.construir, 1);
    let i = 1; while (i < this.fin.length - 1 && this.fin[i] < a) i++;
    const largo = this.textos[i].length, margen = largo - this.textos[i].trimStart().length;
    return [i, margen + Math.round(Math.min((a - this.fin[i - 1]) / (this.fin[i] - this.fin[i - 1] || 1), 1) * (largo - margen))];
  }

  desplazamiento(t) {
    const a = (t - this.guion.negro_inicial) / this.guion.construir;
    let suma = 0;
    for (let k = -4; k <= 4; k++) {
      const x = limitar(a + k * 0.003, 0, 1);
      let i = 1; while (i < this.fin.length - 1 && this.fin[i] < x) i++;
      suma += i - 1 + limitar((x - this.fin[i - 1]) / (this.fin[i] - this.fin[i - 1] || 1), 0, 1);
    }
    return limitar(suma / 9 + 2.2 - this.visibles, 0, this.lineas.length - this.visibles);
  }

  frenteDe(a) { const x = limitar(a, 0, 1) * (this.frente.length - 1), i = Math.floor(x); return this.frente[i] + ((this.frente[i + 1] ?? 1) - this.frente[i]) * (x - i); }

  mostrar(hasta) {
    for (; this.vistas < hasta; this.vistas++) this.renglones[this.vistas].classList.add("visto");
    for (; this.vistas > hasta; this.vistas--) this.renglones[this.vistas - 1].classList.remove("visto");
  }

  escribir(t, giro, pleno, suelta) {
    this.restaurar();
    if (this.libre) { this.rollo.classList.remove("libre"); this.rollo.scrollTo(0, 0); this.libre = false; }
    const [i, c] = this.posicion(t);
    if (this.parcial !== undefined && this.parcial !== i) this.renglones[this.parcial].firstChild.style.width = "";
    this.mostrar(i + 1);
    this.renglones[i].firstChild.style.width = `${c}ch`; this.parcial = i;
    this.hoja.style.transform = `translateY(${-this.desplazamiento(t) * this.alto}px)`;
    const escribe = t < pleno;
    this.cursor.style.visibility = escribe || Math.sin((t * 2 * Math.PI) / 1.1) > 0 ? "visible" : "hidden";
    this.cursor.style.transform = `translate(${c + (i ? 5 : 0)}ch, ${i * this.alto}px)`;
    this.resaltar(giro, suavizar(pleno - 0.5, pleno + 1.5, t) * (1 - suavizar(suelta - 1.5, suelta, t)));
    const f = this.tramos.find(([, a, b]) => a <= i && i <= b);
    const nombre = !escribe ? "girando" : f ? `${f[0]}()` : i >= this.tabla[0] && i <= this.tabla[1] ? "FLORES" : "";
    this.pie(t < this.guion.negro_inicial ? "" : `${nombre.padEnd(12)}línea ${i}/${this.lineas.length - 1}`, giro);
  }

  pie(texto, giro) {
    $("pie-izq").textContent = texto;
    $("pie-der").textContent = texto && `giro ${(((-giro % 360) + 360) % 360).toFixed(1).padStart(5)}°`;
  }

  resaltar(giro, fuerza) {
    for (const [fila, , polar, azimut] of this.flores) {
      const lejos = Math.abs(((((azimut + giro + 180) % 360) + 360) % 360) - 180);
      const luz = polar > 30 ? fuerza * (1 - suavizar(6, 30, lejos)) : 0;
      this.renglones[fila].style.setProperty("--luz", (luz * 0.75).toFixed(2));
    }
  }

  explorar(giro) {
    this.restaurar();
    if (!this.libre) {
      if (this.parcial !== undefined) this.renglones[this.parcial].firstChild.style.width = "";
      this.mostrar(this.lineas.length);
      this.hoja.style.transform = ""; this.cursor.style.visibility = "hidden";
      this.rollo.classList.add("libre"); this.rollo.scrollTo(0, this.rollo.scrollHeight);
      this.libre = true;
    }
    this.resaltar(giro, 1);
    this.pie(`girando     ${this.lineas.length - 1} líneas`, giro);
  }

  // Caracteres en pantalla al terminar: posicion en px, letra, color y momento de salida.
  letrasFinales(suelta, dura) {
    const primera = this.lineas.length - this.visibles, r = azar(5), datos = [];
    for (let f = 0; f < this.visibles; f++) {
      let c = 0;
      for (const [texto, clase] of this.lineas[primera + f]) for (const ch of texto) {
        const sale = suelta + dura * (0.12 + (0.62 * f) / this.visibles + 0.22 * r());
        datos.push({ fila: primera + f, c, ch, clase, sale, x: this.marco.x + (c + 5) * this.ancho, y: this.marco.y + f * this.alto });
        c++;
      }
    }
    return (this.finales = datos);
  }

  color(clase) {
    if (!this.colores.has(clase)) {
      const s = document.createElement("span"); s.className = clase; this.hoja.append(s);
      this.colores.set(clase, getComputedStyle(s).color.match(/\d+/g).slice(0, 3).map(Number)); s.remove();
    }
    return this.colores.get(clase);
  }

  // Cada caracter se apaga cuando le toca salir.
  soltar(t) {
    if (!this.suelta) {
      this.suelta = new Map(); this.finales.forEach((d) => { d.nodo = null; });
      for (const d of this.finales) {
        let b = this.suelta.get(d.fila);
        if (!b) { b = document.createElement("b"); this.suelta.set(d.fila, b); }
        d.nodo = Object.assign(document.createElement("span"), { textContent: d.ch, className: d.clase }); b.append(d.nodo);
      }
      for (const [fila, b] of this.suelta) this.renglones[fila].firstChild.replaceWith(Object.assign(b, { original: this.renglones[fila].firstChild }));
      this.cursor.style.visibility = "hidden";
    }
    for (const d of this.finales) d.nodo.style.opacity = limitar((d.sale - t) / 0.35, 0, 1);
    for (const fila of this.suelta.keys()) if (this.finales.find((d) => d.fila === fila)?.sale < t) this.renglones[fila].removeAttribute("data-n");
    this.pie("", 0);
  }

  restaurar() {
    if (!this.suelta) return;
    for (const [fila, b] of this.suelta) { b.replaceWith(b.original); this.renglones[fila].dataset.n = fila; }
    this.suelta = null;
  }
}
