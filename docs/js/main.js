// Arranque, encuadre, reloj y controles.
import { Motor } from "./motor.js";
import { Ventana } from "./ventana.js";
import { limitar } from "./util.js";

const $ = (id) => document.getElementById(id);
const quieto = matchMedia("(prefers-reduced-motion: reduce)").matches;
const url = new URLSearchParams(location.search);
const vista = { libre: quieto, pausa: url.has("pausa"), t: Number(url.get("t")) || 0, reloj: 0, giro: 0, dx: 0, dy: 0, zoom: 1, toca: false };
let motor, ventana, escena, antes = 0;

async function descargar(ruta) {
  const r = await fetch(ruta);
  if (!r.ok) throw new Error(`${ruta}: ${r.status}`);
  return r;
}

async function nube() {
  const datos = await (await descargar("datos/nube.bin.gz")).arrayBuffer();
  const cabeza = new Uint8Array(datos, 0, 2);
  if (cabeza[0] !== 0x1f || cabeza[1] !== 0x8b) return datos; // el servidor ya lo descomprimio
  return new Response(new Blob([datos]).stream().pipeThrough(new DecompressionStream("gzip"))).arrayBuffer();
}

// Vertical: ventana abajo, como el video. Horizontal: ventana a la izquierda.
function encuadrar() {
  const w = innerWidth, h = innerHeight, dpr = Math.min(devicePixelRatio || 1, 3);
  const ancha = w > h * 1.05, m = Math.round(limitar(w * 0.035, 8, 44));
  const v = ancha
    ? { w: Math.round(Math.min(w * 0.42, 700)), h: Math.round(Math.min(h * 0.78, 760)), x: m }
    : { w: w - 2 * m, h: Math.round(h * 0.33), x: m };
  v.y = Math.round(ancha ? (h - v.h) / 2 : h - v.h - m);
  const zona = ancha ? { x: v.x + v.w, y: 0, w: w - v.x - v.w, h } : { x: 0, y: h * 0.03, w, h: v.y - h * 0.02 };
  // En vertical los tallos terminan justo detras del borde de la ventana.
  const { ancho_visible, alto_visible } = escena.camara;
  const unidad = Math.max(ancho_visible / zona.w, alto_visible / zona.h) * 0.95;
  if (!ancha) zona.y = Math.max(zona.y, v.y - 2.85 / unidad - zona.h / 2);
  const px = (c) => Object.fromEntries(Object.entries(c).map(([k, x]) => [k, x * dpr]));
  ventana.ubicar(v);
  motor.medir(Math.round(w * dpr), Math.round(h * dpr), px(zona), px(v), dpr);
}

function modo(libre) {
  if (libre) vista.giro = motor.giro(Math.min(vista.t, motor.vacio));
  Object.assign(vista, { libre, dx: 0, dy: 0, zoom: 1, t: libre ? vista.t : 0, pausa: false });
  $("explorar").setAttribute("aria-pressed", libre);
  $("aviso").className = "pista";
  $("aviso").textContent = "";
}

function cuadro(ahora) {
  requestAnimationFrame(cuadro);
  const dt = Math.min((ahora - antes) / 1000, 0.1);
  antes = ahora;
  const v = vista;
  if (!v.pausa) {
    v.reloj += quieto && v.libre ? 0 : dt;
    if (v.libre) v.giro -= quieto || v.toca ? 0 : (360 * dt) / escena.guion.vuelta;
    else v.t += dt;
  }
  // Durante la historia, el bouquet vuelve solo a su sitio al soltarlo.
  if (!v.libre && !v.toca) { const f = Math.exp(-dt * 1.4); v.dx *= f; v.dy *= f; }
  const giro = (v.libre ? v.giro : motor.giro(v.t)) + v.dx;
  const base = escena.camara.inclinacion;
  v.dy = limitar(v.dy, -89 - base, 89 - base);
  if (v.libre) ventana.explorar(giro);
  else if (v.t < motor.suelta) ventana.escribir(v.t, giro, motor.pleno, motor.suelta);
  else if (v.t < motor.vacio + 1) { ventana.escribir(motor.suelta, giro, motor.pleno, motor.suelta); ventana.soltar(v.t); }
  motor.dibujar({ t: v.libre ? null : v.t, reloj: v.reloj, giro, inclinacion: base + v.dy, zoom: v.zoom });
}

function controles() {
  const dedos = new Map();
  let abierto = 0;
  const separacion = () => { const [a, b] = [...dedos.values()]; return Math.hypot(a.x - b.x, a.y - b.y); };
  addEventListener("pointerdown", (e) => {
    if (e.target.closest("nav") || (vista.libre && e.target.closest(".rollo"))) return;
    dedos.set(e.pointerId, { x: e.clientX, y: e.clientY });
    vista.toca = true;
    if (dedos.size === 2) abierto = separacion() / vista.zoom;
  });
  addEventListener("pointermove", (e) => {
    const d = dedos.get(e.pointerId);
    if (!d) return;
    if (dedos.size === 1) { vista.dx += (e.clientX - d.x) * 0.4; vista.dy += (e.clientY - d.y) * 0.4; }
    d.x = e.clientX; d.y = e.clientY;
    if (dedos.size === 2 && vista.libre) vista.zoom = limitar(separacion() / abierto, 0.5, 4);
  });
  for (const fin of ["pointerup", "pointercancel"]) addEventListener(fin, (e) => { dedos.delete(e.pointerId); vista.toca = dedos.size > 0; });
  addEventListener("wheel", (e) => {
    if (vista.libre && !e.target.closest(".rollo")) vista.zoom = limitar(vista.zoom * Math.exp(-e.deltaY * 0.0012), 0.5, 4);
  }, { passive: true });
  addEventListener("keydown", (e) => {
    if (e.ctrlKey || e.metaKey || e.altKey || (e.key === " " && e.target.closest?.("button, a"))) return;
    const pasos = { ArrowLeft: [-6, 0], ArrowRight: [6, 0], ArrowUp: [0, -4], ArrowDown: [0, 4] };
    if (pasos[e.key]) { vista.dx += pasos[e.key][0]; vista.dy += pasos[e.key][1]; }
    else if (e.key === " ") vista.pausa = !vista.pausa;
    else if (vista.libre && "+=".includes(e.key)) vista.zoom = Math.min(vista.zoom * 1.08, 4);
    else if (vista.libre && e.key === "-") vista.zoom = Math.max(vista.zoom / 1.08, 0.5);
    else return;
    e.preventDefault();
  });
  $("repetir").onclick = () => modo(false);
  $("explorar").onclick = () => { modo(true); $("aviso").textContent = "arrastra para girar, acerca con dos dedos o la rueda"; setTimeout(() => ($("aviso").textContent = ""), 4000); };
  // Tras un clic el boton suelta el foco: espacio vuelve a pausar.
  $("controles").addEventListener("click", (e) => { if (e.detail) document.activeElement?.blur(); });
  let espera;
  addEventListener("resize", () => { clearTimeout(espera); espera = setTimeout(encuadrar, 150); });
}

// Sin WebGL2 o sin datos: se muestra el video.
function respaldo(error) {
  console.error(error);
  const p = Object.assign(document.createElement("p"), { className: "respaldo" });
  p.append(Object.assign(document.createElement("video"), { src: "bouquet.mp4", controls: true, playsInline: true, autoplay: true, muted: true }));
  document.body.classList.remove("listo");
  document.body.append(p);
  $("aviso").textContent = "";
}

try {
  const [datos, puntos] = await Promise.all([descargar("datos/escena.json").then((r) => r.json()), nube(),
    document.fonts.load('700 16px "JetBrains Mono"'), document.fonts.load("16px Courgette")]);
  escena = datos;
  ventana = new Ventana(escena.codigo, escena.guion);
  motor = new Motor($("lienzo"), escena, puntos, ventana);
  $("lienzo").addEventListener("webglcontextlost", (e) => e.preventDefault());
  $("lienzo").addEventListener("webglcontextrestored", () => location.reload());
  encuadrar();
  controles();
  if (quieto) modo(true);
  $("aviso").textContent = "";
  document.body.classList.add("listo");
  antes = performance.now();
  requestAnimationFrame(cuadro);
} catch (error) { respaldo(error); }
