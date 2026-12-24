// What every pass of the current picture needs to know. Filled once per frame before anything is drawn.
import * as THREE from 'three';

export const FRAME = {
  index: 0,                              // counts pictures; restarts are allowed
  jitter: new THREE.Vector2(),           // subpixel shift of this picture, in pixels of the render size (0,0 = off)
  size: new THREE.Vector2(1, 1),         // render size W x H
  viewProj: new THREE.Matrix4(),         // without the jitter
  prevViewProj: new THREE.Matrix4(),     // of the picture before, without the jitter
  still: 0,                              // seconds since the camera or a setting last changed
  mipBias: 0,                            // added to the texture level when the picture is drawn smaller than the screen
  movers: 0,                             // 1 = somebody who walks or swims is in this picture or was in the one before (walkers.js, taa.js)
  photo: false,                          // photo mode: time stands still and pictures are averaged
};
export const FRAME_UNIFORMS = {          // shared by reference: put these objects into a material's uniforms
  uFrame: { value: 0 }, uJitter: { value: FRAME.jitter }, uRenderSize: { value: FRAME.size },
  uViewProj: { value: FRAME.viewProj }, uPrevViewProj: { value: FRAME.prevViewProj }, uMipBias: { value: 0 },
};

// A request that fails for a moment (a busy server, a phone between two cells) is asked again, twice, before the page gives up.
export async function fetchAgain(url, tries = 3) {
  let r = null, err = null;
  for (let i = 0; i < tries; i++) {
    try { r = await fetch(url); if (r.ok || r.status < 500) return r; } catch (e) { err = e; r = null; }
    if (i < tries - 1) await new Promise(f => setTimeout(f, 300 << i));
  }
  if (r) return r;
  throw err || new Error(url);
}
