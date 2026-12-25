// Utilidades minimas de WebGL2.

export function programa(gl, vertice, fragmento) {
  const crear = (tipo, fuente) => {
    const s = gl.createShader(tipo);
    gl.shaderSource(s, `#version 300 es\nprecision highp float;\nprecision highp int;\nprecision highp sampler2D;\n${fuente}`);
    gl.compileShader(s);
    if (!gl.getShaderParameter(s, gl.COMPILE_STATUS)) throw new Error(gl.getShaderInfoLog(s));
    return s;
  };
  const p = gl.createProgram();
  gl.attachShader(p, crear(gl.VERTEX_SHADER, vertice));
  gl.attachShader(p, crear(gl.FRAGMENT_SHADER, fragmento));
  gl.linkProgram(p);
  if (!gl.getProgramParameter(p, gl.LINK_STATUS)) throw new Error(gl.getProgramInfoLog(p));
  const u = {};
  for (let i = 0; i < gl.getProgramParameter(p, gl.ACTIVE_UNIFORMS); i++) {
    const nombre = gl.getActiveUniform(p, i).name.replace("[0]", "");
    u[nombre] = gl.getUniformLocation(p, nombre);
  }
  return { p, u };
}

export function textura(gl, w, h, datos = null, filtro = gl.NEAREST) {
  const t = gl.createTexture();
  gl.bindTexture(gl.TEXTURE_2D, t);
  gl.pixelStorei(gl.UNPACK_ALIGNMENT, 1);
  gl.texImage2D(gl.TEXTURE_2D, 0, gl.RGBA8, w, h, 0, gl.RGBA, gl.UNSIGNED_BYTE, datos);
  parametros(gl, filtro);
  return t;
}

function parametros(gl, filtro) {
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MIN_FILTER, filtro);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_MAG_FILTER, filtro);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_S, gl.CLAMP_TO_EDGE);
  gl.texParameteri(gl.TEXTURE_2D, gl.TEXTURE_WRAP_T, gl.CLAMP_TO_EDGE);
}

// Destino de dibujo con `n` colores y profundidad opcional, ambos legibles como textura.
export function destino(gl, w, h, { n = 1, profundidad = false, filtro = gl.NEAREST } = {}) {
  const f = gl.createFramebuffer();
  const colores = Array.from({ length: n }, () => textura(gl, w, h, null, filtro));
  gl.bindFramebuffer(gl.FRAMEBUFFER, f);
  colores.forEach((t, i) => gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.COLOR_ATTACHMENT0 + i, gl.TEXTURE_2D, t, 0));
  gl.drawBuffers(colores.map((_, i) => gl.COLOR_ATTACHMENT0 + i));
  let z = null;
  if (profundidad) {
    z = gl.createTexture();
    gl.bindTexture(gl.TEXTURE_2D, z);
    gl.texImage2D(gl.TEXTURE_2D, 0, gl.DEPTH_COMPONENT24, w, h, 0, gl.DEPTH_COMPONENT, gl.UNSIGNED_INT, null);
    parametros(gl, gl.NEAREST);
    gl.framebufferTexture2D(gl.FRAMEBUFFER, gl.DEPTH_ATTACHMENT, gl.TEXTURE_2D, z, 0);
  }
  return { f, w, h, colores, z, borrar: () => { colores.forEach((t) => gl.deleteTexture(t)); z && gl.deleteTexture(z); gl.deleteFramebuffer(f); } };
}

export function usar(gl, prog, d, texturas = {}) {
  gl.bindFramebuffer(gl.FRAMEBUFFER, d ? d.f : null);
  gl.viewport(0, 0, d ? d.w : gl.drawingBufferWidth, d ? d.h : gl.drawingBufferHeight);
  gl.useProgram(prog.p);
  Object.entries(texturas).forEach(([nombre, t], i) => {
    gl.activeTexture(gl.TEXTURE0 + i);
    gl.bindTexture(gl.TEXTURE_2D, t);
    gl.uniform1i(prog.u[nombre], i);
  });
}
