export const suavizar = (a, b, x) => { x = Math.min(Math.max((x - a) / (b - a), 0), 1); return x * x * (3 - 2 * x); };
export const limitar = (x, a, b) => Math.min(Math.max(x, a), b);

// Azar reproducible (mulberry32).
export function azar(semilla) {
  const f = () => {
    semilla = (semilla + 0x6d2b79f5) | 0;
    let t = Math.imul(semilla ^ (semilla >>> 15), 1 | semilla);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
  f.entre = (a, b) => a + (b - a) * f();
  f.normal = (m, d) => m + d * Math.sqrt(-2 * Math.log(1 - f())) * Math.cos(2 * Math.PI * f());
  f.mezclar = (v) => { for (let i = v.length - 1; i > 0; i--) { const j = Math.floor(f() * (i + 1)); [v[i], v[j]] = [v[j], v[i]]; } return v; };
  return f;
}
