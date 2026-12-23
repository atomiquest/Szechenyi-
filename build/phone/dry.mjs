// A WebGL2 context that does nothing. three.js goes through a whole picture with it and counts what it would draw, in a few milliseconds and without
// a graphics card: draw calls and triangles of every pass, and which things they belong to (page.mjs --dry). Programs have no uniforms here, so the
// orders to the card are not all counted; pictures are black.
import fs from 'node:fs';
const K = JSON.parse(fs.readFileSync(new URL('../glnode/gl_const.json', import.meta.url)));
export function createDry(width = 64, height = 64) {
  let serial = 1; const canvas = { width, height, style: {}, addEventListener() {}, removeEventListener() {}, getContext: () => gl, setAttribute() {} };
  const PARAM = { [K.MAX_TEXTURE_SIZE]: 8192, [K.MAX_CUBE_MAP_TEXTURE_SIZE]: 8192, [K.MAX_3D_TEXTURE_SIZE]: 2048, [K.MAX_ARRAY_TEXTURE_LAYERS]: 2048, [K.MAX_RENDERBUFFER_SIZE]: 8192, [K.MAX_TEXTURE_IMAGE_UNITS]: 16, [K.MAX_VERTEX_TEXTURE_IMAGE_UNITS]: 16, [K.MAX_COMBINED_TEXTURE_IMAGE_UNITS]: 32,
    [K.MAX_VERTEX_UNIFORM_VECTORS]: 1024, [K.MAX_FRAGMENT_UNIFORM_VECTORS]: 1024, [K.MAX_VARYING_VECTORS]: 30, [K.MAX_VERTEX_ATTRIBS]: 16, [K.MAX_SAMPLES]: 4, [K.MAX_DRAW_BUFFERS]: 8, [K.MAX_COLOR_ATTACHMENTS]: 8, [K.MAX_UNIFORM_BUFFER_BINDINGS]: 24, [K.MAX_VIEWPORT_DIMS]: new Int32Array([8192, 8192]),
    [K.VERSION]: 'WebGL 2.0', [K.SHADING_LANGUAGE_VERSION]: 'WebGL GLSL ES 3.00', [K.VENDOR]: 'nobody', [K.RENDERER]: 'dry', 0x84FF: 16, 0x9245: 'nobody', 0x9246: 'dry' };
  const EXT = { EXT_color_buffer_float: {}, EXT_color_buffer_half_float: {}, OES_texture_float_linear: {}, EXT_float_blend: {}, WEBGL_debug_renderer_info: { UNMASKED_VENDOR_WEBGL: 0x9245, UNMASKED_RENDERER_WEBGL: 0x9246 }, EXT_texture_filter_anisotropic: { TEXTURE_MAX_ANISOTROPY_EXT: 0x84FE, MAX_TEXTURE_MAX_ANISOTROPY_EXT: 0x84FF } };
  const base = { ...K, canvas, drawingBufferWidth: width, drawingBufferHeight: height, drawingBufferColorSpace: 'srgb', isContextLost: () => false, getContextAttributes: () => ({ alpha: false, depth: true, stencil: false, antialias: false }), getSupportedExtensions: () => Object.keys(EXT),
    getParameter: p => p === K.SCISSOR_BOX || p === K.VIEWPORT ? new Int32Array([0, 0, width, height]) : PARAM[p] ?? null, getExtension: n => EXT[n] ?? null, getShaderPrecisionFormat: () => ({ rangeMin: 127, rangeMax: 127, precision: 23 }), getError: () => 0, checkFramebufferStatus: () => K.FRAMEBUFFER_COMPLETE,
    createShader: type => ({ id: serial++, type }), shaderSource: (s, src) => { s.src = src; }, getShaderSource: s => s.src, getShaderParameter: () => true, getShaderInfoLog: () => '', getProgramParameter: (p, k) => k === K.LINK_STATUS || k === K.VALIDATE_STATUS || k === 0x91B1, getProgramInfoLog: () => '',
    getActiveUniform: () => null, getActiveAttrib: () => null, getAttribLocation: () => -1, getUniformLocation: () => null, getUniformBlockIndex: () => 0xFFFFFFFF, isTexture: t => !!t, isBuffer: t => !!t, fenceSync: () => ({}), clientWaitSync: () => K.CONDITION_SATISFIED, getSyncParameter: () => K.SIGNALED, then: undefined };
  for (const k of ['Buffer', 'Texture', 'Framebuffer', 'Renderbuffer', 'VertexArray', 'Program', 'Sampler', 'Query', 'TransformFeedback']) base['create' + k] = () => ({ id: serial++ });
  const gl = new Proxy(base, { get: (t, k) => k in t ? t[k] : typeof k === 'string' ? (t[k] = () => {}) : undefined });
  return gl;
}
