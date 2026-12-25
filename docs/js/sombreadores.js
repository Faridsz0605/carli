// Sombreadores. Convencion: en toda textura de celdas la fila 0 es la de arriba.

const LUZ = `
uniform vec3 uLuz; uniform float uTraspaso;
uniform float uAmbiente[9]; uniform float uEspecular[9];
vec3 iluminar(vec3 base, vec3 n, vec3 pos, int m, float dist) {
  vec3 vista = normalize(vec3(0., 0., dist) - pos);
  if (dot(n, vista) < 0.) n = -n;
  float inc = dot(n, uLuz);
  float difusa = max((inc + .30) / 1.30, 0.);
  float reflejo = max(dot(n, normalize(uLuz + vista)), 0.);
  bool fina = m <= 3 || m == 6 || m == 8;
  float a = uAmbiente[m];
  float luz = a + (1.10 - a) * difusa + (fina ? uTraspaso * max(-inc, 0.) : 0.);
  return base * luz * vec3(1., .965, .93) + uEspecular[m] * pow(reflejo, 18.);
}
uniform vec2 uRejilla; uniform vec2 uCentro; uniform float uTam, uRazon, uZoom, uDist;
vec4 proyectar(vec3 v) {
  float prof = uDist - v.z, e = uZoom * uDist / (uTam * prof);
  vec2 celda = vec2(uCentro.x + e * v.x, uCentro.y - e * v.y / uRazon);
  return vec4(celda / uRejilla * 2. - 1., clamp((prof - 10.) / 14., 0., 1.) * 2. - 1., 1.);
}`;

export const PLENO = `
void main() { vec2 p = vec2((gl_VertexID << 1) & 2, gl_VertexID & 2); gl_Position = vec4(p * 2. - 1., 0., 1.); }`;

// --- Bouquet como puntos ---------------------------------------------------
export const PUNTOS_V = `
layout(location=0) in vec3 aPos; layout(location=1) in vec3 aNrm; layout(location=2) in vec3 aCol;
uniform mat3 uRot; uniform float uEscala, uCentroY, uPunto; uniform int uMaterial;
out vec4 vColor;
${LUZ}
void main() {
  vec3 v = uRot * (aPos * uEscala - vec3(0., uCentroY, 0.));
  gl_Position = proyectar(v);
  gl_PointSize = max(1., uPunto * uZoom * uDist / (uDist - v.z));
  vColor = vec4(iluminar(aCol, normalize(uRot * aNrm), v, uMaterial, uDist) * .6, float(uMaterial) / 255.);
}`;
export const COLOR_F = `in vec4 vColor; layout(location=0) out vec4 o; void main() { o = vec4(vColor.rgb, vColor.a); }`;

// --- Petalos de fondo: una malla repetida ----------------------------------
export const PETALOS_V = `
layout(location=0) in vec2 aSU;
layout(location=1) in vec4 aLugar;   // x, y, z, escala
layout(location=2) in vec4 aFase;    // tres fases y caida
layout(location=3) in vec4 aRitmo;   // tres ritmos y vaiven
uniform float uT, uAlto, uBaseY; uniform vec3 uGamas[9];
flat out int vMat; out vec4 vColor;
${LUZ}
vec3 forma(vec2 q) {
  float w = .72 * pow(sin(3.14159 * (.06 + .82 * q.x)), .7);
  return vec3(w * q.y, 2. * q.x - 1., .55 * w * q.y * q.y + .35 * q.x * q.x);
}
void main() {
  vec3 g = aFase.xyz + aRitmo.xyz * uT, c = cos(g), s = sin(g);
  mat3 r = mat3(c.x*c.y, s.x*c.y, -s.y,
                c.x*s.y*s.z - s.x*c.z, s.x*s.y*s.z + c.x*c.z, c.y*s.z,
                c.x*s.y*c.z + s.x*s.z, s.x*s.y*c.z - c.x*s.z, c.y*c.z);
  vec3 p = forma(aSU);
  vec3 n = cross(forma(aSU + vec2(.01, 0.)) - p, forma(aSU + vec2(0., .01)) - p);
  float y = mod(aLugar.y - aFase.w * uT, uAlto) - uAlto * .5 + uBaseY;
  vec3 v = r * p * aLugar.w + vec3(aLugar.x + aRitmo.w * sin(.45 * uT + aFase.x), y, aLugar.z);
  gl_Position = proyectar(v);
  int k = (gl_InstanceID % 3) * 3;
  float t = clamp(1. - aSU.x + .15 * cos(9. * aSU.y), 0., 1.) * 2.;
  vec3 base = t < 1. ? mix(uGamas[k], uGamas[k + 1], t) : mix(uGamas[k + 1], uGamas[k + 2], t - 1.);
  vColor = vec4(iluminar(base, normalize(r * n), v, 8, uDist) * .6, 8. / 255.);
}`;

// --- Profundidad desenfocada en dos radios, 16 bits por valor ---------------
export const DESENFOQUE_F = `
uniform sampler2D uZ, uPrevio; uniform bool uSegundo; uniform vec2 uRadio; uniform ivec2 uEje;
out vec4 o;
vec2 guardar(float v) { v = clamp(v, 0., 1.) * 255.; return vec2(floor(v) / 255., fract(v)); }
float leer(vec2 c) { return (c.x * 255. + c.y) / 255.; }
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), fin = textureSize(uZ, 0) - 1;
  vec2 suma = vec2(0.), cuenta = vec2(0.);
  int maximo = int(max(uRadio.x, uRadio.y));
  for (int i = -maximo; i <= maximo; i++) {
    ivec2 q = clamp(p + uEje * i, ivec2(0), fin);
    vec2 v;
    if (uSegundo) { vec4 c = texelFetch(uPrevio, q, 0); v = vec2(leer(c.rg), leer(c.ba)); }
    else v = vec2(min(texelFetch(uZ, q, 0).r, 10. / 14.));
    vec2 w = step(vec2(abs(i)), uRadio);
    suma += v * w; cuenta += w;
  }
  suma /= cuenta;
  o = vec4(guardar(suma.x), guardar(suma.y));
}`;

// --- Reduccion de 2x3 muestras a una celda ----------------------------------
export const CELDA_F = `
uniform sampler2D uColor, uZ, uMedio; uniform bool uSombra; uniform float uBrillo, uOclusion, uContorno;
layout(location=0) out vec4 o;
float leer(vec2 c) { return (c.x * 255. + c.y) / 255.; }
float prof(ivec2 p) {
  if (any(lessThan(p, ivec2(0))) || any(greaterThanEqual(p, textureSize(uZ, 0)))) return 99.;
  float d = texelFetch(uZ, p, 0).r; return d >= 1. ? 99. : 10. + 14. * d;
}
void main() {
  ivec2 base = ivec2(gl_FragCoord.xy) * ivec2(2, 3);
  vec3 suma = vec3(0.); int lleno = 0; int tipos[6];
  for (int i = 0; i < 6; i++) {
    ivec2 p = base + ivec2(i % 2, i / 2);
    vec4 c = texelFetch(uColor, p, 0);
    int m = int(c.a * 255. + .5);
    tipos[i] = m;
    if (m == 0) continue;
    float f = 1.;
    if (uSombra) {
      float z = prof(p), corto = min(z, 20.);
      vec4 b = texelFetch(uMedio, p, 0);
      f *= 1. - uOclusion * .6 * smoothstep(.01, .672, corto - (10. + 14. * leer(b.rg)));
      f *= 1. - uOclusion * .4 * smoothstep(.01, .252, corto - (10. + 14. * leer(b.ba)));
      float v = min(min(prof(p - ivec2(2, 0)), prof(p + ivec2(2, 0))), min(prof(p - ivec2(0, 3)), prof(p + ivec2(0, 3))));
      f *= 1. - uContorno * smoothstep(.05, .32, z - v);
    }
    suma += c.rgb / .6 * f; lleno++;
  }
  if (lleno < 2) { o = vec4(0.); return; }
  float cubre = float(lleno) / 6.;
  vec3 color = suma / float(lleno) * uBrillo * min(1., 1.35 * cubre);
  color /= max(max(color.r, max(color.g, color.b)), 1.);
  int gana = 0, votos = 0;
  for (int i = 0; i < 6; i++) {
    int n = 0;
    for (int j = 0; j < 6; j++) if (tipos[j] == tipos[i]) n++;
    if (tipos[i] > 0 && n > votos) { votos = n; gana = tipos[i]; }
  }
  o = vec4(color, float(gana) / 255.);
}`;

const LETRA = `
uniform sampler2D uPalabras; uniform int uLargo[9];
int letraDe(int m, ivec2 c) { return int(texelFetch(uPalabras, ivec2((c.x + 7 * c.y) % uLargo[m], m), 0).r * 255. + .5); }`;

// --- Estado de cada celda: guion completo ------------------------------------
export const ESTADO_F = `
uniform sampler2D uFlor, uPetalo, uAzar, uFrase, uLlega;
uniform float uT, uAvance, uDeshace, uNivel, uRelleno, uLlegaIni, uLlegaDur;
uniform vec2 uFilas; uniform bool uHayFlor;
layout(location=0) out vec4 oColor; layout(location=1) out vec4 oLetra;
${LETRA}
void main() {
  ivec2 c = ivec2(gl_FragCoord.xy);
  vec4 flor = uHayFlor ? texelFetch(uFlor, c, 0) : vec4(0.);
  vec4 azar = texelFetch(uAzar, c, 0);
  int m = int(flor.a * 255. + .5), letra = 0;
  vec3 color = flor.rgb; float fondo = uRelleno;
  float alto = clamp((uFilas.y - float(c.y)) / (uFilas.y - uFilas.x), 0., 1.);
  if (m > 0 && max(color.r, max(color.g, color.b)) > .02) letra = letraDe(m, c);
  if (letra > 0 && uAvance < 1.) {
    float edad = uAvance <= 0. ? 0. : clamp((uAvance - (.80 * alto + .12 * azar.r)) / .08, 0., 1.);
    fondo *= smoothstep(.25, 1., edad);
    color = min(color * smoothstep(0., .25, edad) * (1. + .35 * sin(3.14159 * edad)), 1.);
    if (edad <= 0.) letra = 0;
  }
  if (letra > 0 && uDeshace > 0.) {
    float edad = clamp((uDeshace * 1.06 - (.80 * (1. - alto) + .14 * azar.g)) / .08, 0., 1.);
    fondo *= 1. - smoothstep(0., .6, edad);
    color *= 1. - smoothstep(.55, 1., edad);
    if (edad >= 1.) letra = 0;
  }
  vec4 frase = texelFetch(uFrase, c, 0);
  if (frase.a > .5) {
    vec4 q = texelFetch(uLlega, c, 0);
    float llega = uLlegaIni + uLlegaDur * (q.r * 255. + q.g) / 255.;
    if (uT >= llega) {
      vec2 r = vec2(textureSize(uFrase, 0));
      float vida = 1. + .10 * sin((float(c.x) / r.x + .5 * float(c.y) / r.y) * 5. - .9 * uT);
      color = min(frase.rgb * vida, 1.); letra = letraDe(1, c); fondo = .72 * clamp((uT - llega) / .9, 0., 1.);
    }
  }
  if (letra == 0) {
    vec4 p = texelFetch(uPetalo, c, 0);
    if (p.a > 0. && uNivel > 0.) { color = p.rgb * uNivel; letra = letraDe(8, c); fondo = uRelleno; }
  }
  if (letra == 0) { color = vec3(0.); fondo = 0.; }
  oColor = vec4(color, fondo); oLetra = vec4(float(letra) / 255., 0., 0., 1.);
}`;

export const HALO_F = `
uniform sampler2D uOrigen; uniform ivec2 uEje; uniform bool uPrimero;
out vec4 o;
void main() {
  ivec2 p = ivec2(gl_FragCoord.xy), fin = textureSize(uOrigen, 0) - 1;
  vec3 s = vec3(0.); float w = 0.;
  for (int i = -10; i <= 10; i++) {
    float g = exp(-float(i * i) / 36.);
    vec4 c = texelFetch(uOrigen, clamp(p + uEje * i, ivec2(0), fin), 0);
    s += c.rgb * (uPrimero ? .35 + 1.16 * c.a : 1.) * g; w += g;
  }
  o = vec4(s / w, 1.);
}`;

// --- Pixeles finales ----------------------------------------------------------
export const FINAL_F = `
uniform sampler2D uEstado, uLetra, uHalo, uAtlas; uniform ivec2 uCelda; uniform vec2 uPantalla; uniform vec4 uHueco; uniform float uVentana;
out vec4 o;
void main() {
  vec2 px = vec2(gl_FragCoord.x, uPantalla.y - gl_FragCoord.y);
  bool dentro = px.x > uHueco.x && px.y > uHueco.y && px.x < uHueco.z && px.y < uHueco.w;
  ivec2 q = ivec2(px), c = q / uCelda, d = q - c * uCelda;
  vec4 e = texelFetch(uEstado, c, 0);
  int letra = int(texelFetch(uLetra, c, 0).r * 255. + .5);
  float tinta = letra > 0 ? texelFetch(uAtlas, ivec2(letra * uCelda.x + d.x, d.y), 0).r : 0.;
  vec3 halo = texture(uHalo, px / vec2(uCelda) / vec2(textureSize(uHalo, 0))).rgb;
  o = vec4(e.rgb * (e.a + (1. - e.a) * tinta) + .12 * halo, 1.) * (dentro ? 1. - uVentana : 1.);
}`;

// --- Letras en vuelo ------------------------------------------------------------
const PIEZA = `
uniform vec2 uPantalla, uCeldaPx; uniform vec4 uHueco; uniform bool uTapar;
flat out int vLetra; flat out vec3 vColor;
void colocar(vec2 celda, int letra, vec3 color) {
  vec2 px = floor(celda * uCeldaPx + .5) + uCeldaPx * .5;
  vLetra = letra; vColor = color;
  gl_PointSize = max(uCeldaPx.x, uCeldaPx.y);
  bool tapada = uTapar && px.x > uHueco.x && px.y > uHueco.y && px.x < uHueco.z && px.y < uHueco.w;
  gl_Position = letra == 0 || tapada ? vec4(9., 9., 0., 1.) : vec4(px.x / uPantalla.x * 2. - 1., 1. - px.y / uPantalla.y * 2., 0., 1.);
}`;
export const SUBE_V = `
layout(location=0) in vec4 aDato;  // columna, fila, desvio en columna y fila
uniform sampler2D uFlor, uAzar; uniform float uAvance; uniform vec2 uFilas;
${LETRA}${PIEZA}
void main() {
  ivec2 c = ivec2(aDato.xy);
  vec4 flor = texelFetch(uFlor, c, 0);
  int m = int(flor.a * 255. + .5);
  float alto = clamp((uFilas.y - aDato.y) / (uFilas.y - uFilas.x), 0., 1.);
  float falta = (.80 * alto + .12 * texelFetch(uAzar, c, 0).r - uAvance) / .16;
  bool viva = m > 0 && falta > 0. && falta < 1. && uAvance > 0.;
  colocar(aDato.xy + aDato.zw * pow(max(falta, 0.), 1.6), viva ? letraDe(m, c) : 0, flor.rgb * .85 * pow(max(1. - falta, 0.), 1.3));
}`;
export const VIAJE_V = `
layout(location=0) in vec4 aRuta;    // origen y destino (columna, fila)
layout(location=1) in vec4 aTiempo;  // sale, llega, fase, letras
layout(location=2) in vec2 aDeriva;
layout(location=3) in vec4 aColorO; layout(location=4) in vec4 aColorD;
uniform float uT;
${PIEZA}
void main() {
  float x = (uT - aTiempo.x) / (aTiempo.y - aTiempo.x);
  bool viva = x >= 0. && x < 1.;
  x = clamp(x, 0., 1.);
  float p = x * x * (3. - 2. * x), q = 1. - p;
  vec2 o = aRuta.xy, d = aRuta.zw;
  vec2 pos = q*q*q*o + 3.*p*q*q*(o + aDeriva) + 3.*p*p*q*(d + aDeriva * .8) + p*p*p*d;
  pos.x += 1.6 * sin(1.1 * uT + aTiempo.z) * sin(3.14159 * x);
  int par = int(aTiempo.w + .5), letra = x < .5 ? par / 256 : par % 256;
  colocar(pos, viva ? letra : 0, mix(aColorO.rgb, aColorD.rgb, smoothstep(.15, .7, x)) * (1. - .25 * sin(3.14159 * x)));
}`;
export const PIEZA_F = `
uniform sampler2D uAtlas; uniform vec2 uCeldaPx; flat in int vLetra; flat in vec3 vColor; out vec4 o;
void main() {
  float lado = max(uCeldaPx.x, uCeldaPx.y);
  vec2 d = floor(gl_PointCoord * lado - (lado - uCeldaPx) * .5);
  if (any(lessThan(d, vec2(0.))) || any(greaterThanEqual(d, uCeldaPx))) discard;
  float t = texelFetch(uAtlas, ivec2(float(vLetra) * uCeldaPx.x + d.x, d.y), 0).r;
  o = vec4(vColor * t, t);
}`;
