// Frase final: relieve y degradado de las rosas, celda por celda.
import { suavizar } from "./util.js";

function desenfocar(a, w, h, r, eje) {
  const s = new Float32Array(a.length), n = 2 * r + 1;
  const [largo, otros, paso, salto] = eje ? [w, h, 1, w] : [h, w, w, 1];
  for (let j = 0; j < otros; j++) {
    const i0 = j * salto;
    let suma = 0;
    for (let k = -r; k <= r; k++) suma += a[i0 + Math.min(Math.max(k, 0), largo - 1) * paso];
    for (let k = 0; k < largo; k++) {
      s[i0 + k * paso] = suma / n;
      suma += a[i0 + Math.min(k + r + 1, largo - 1) * paso] - a[i0 + Math.max(k - r, 0) * paso];
    }
  }
  return s;
}

export function dibujarFrase(cols, filas, razon, lineas, paleta) {
  const px = 6, py = Math.max(1, Math.round(px * razon)), w = cols * px, h = filas * py;
  // Pantalla ancha: dos renglones largos en vez de cuatro.
  if (w > 1.15 * h && lineas.length === 4) lineas = [`${lineas[0]} ${lineas[1]}`, `${lineas[2]} ${lineas[3]}`];
  const lienzo = Object.assign(document.createElement("canvas"), { width: w, height: h });
  const c = lienzo.getContext("2d", { willReadFrequently: true });
  c.font = "100px Courgette";
  const ancho = Math.max(...lineas.map((x) => c.measureText(x).width));
  const tam = Math.floor(Math.min((84 * w) / ancho, (0.8 * h) / (1.3 * lineas.length)));
  c.font = `${tam}px Courgette`;
  Object.assign(c, { fillStyle: "#fff", textAlign: "center", textBaseline: "middle" });
  lineas.forEach((x, i) => c.fillText(x, w / 2, h / 2 + (i - (lineas.length - 1) / 2) * tam * 1.3));
  const datos = c.getImageData(0, 0, w, h).data;
  const tinta = new Float32Array(w * h);
  for (let i = 0; i < tinta.length; i++) tinta[i] = datos[i * 4 + 3] / 255;
  const r = Math.max(2, Math.round(tam * 0.022));
  let alzado = tinta;
  for (const eje of [0, 1, 0, 1]) alzado = desenfocar(alzado, w, h, r, eje);

  const salida = new Uint8Array(cols * filas * 4);
  for (let f = 0; f < filas; f++) for (let k = 0; k < cols; k++) {
    let peso = 0; const suma = [0, 0, 0];
    for (let y = f * py; y < (f + 1) * py; y++) for (let x = k * px; x < (k + 1) * px; x++) {
      const i = y * w + x, t = tinta[i];
      if (!t) continue;
      const gx = (alzado[x < w - 1 ? i + 1 : i] - alzado[x ? i - 1 : i]) * r * 1.1;
      const gy = (alzado[y < h - 1 ? i + w : i] - alzado[y ? i - w : i]) * r * 1.1;
      const luz = (gx * 0.55 + gy * 0.62 + 0.56) / Math.hypot(gx, gy, 1);
      const tono = (0.42 * suavizar(0.45, 0.98, alzado[i]) + 0.08) * 3, a = Math.floor(tono);
      const fuerza = Math.min(Math.max(0.84 + 0.62 * luz, 0), 1.25) * t;
      for (let q = 0; q < 3; q++) suma[q] += (paleta[a][q] + (paleta[a + 1][q] - paleta[a][q]) * (tono - a)) * fuerza;
      peso += t;
    }
    const cubre = peso / (px * py);
    if (cubre <= 0.36) continue;
    const j = (f * cols + k) * 4, m = Math.min(1, 0.12 + 1.1 * cubre) / peso;
    for (let q = 0; q < 3; q++) salida[j + q] = Math.min(255, suma[q] * m);
    salida[j + 3] = 255;
  }
  return salida;
}
