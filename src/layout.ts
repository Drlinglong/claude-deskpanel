// Shared geometry: the Remotion layer and the TURZX widget positions both read from here.
export const LOOP = 242; // H3 gives 243 frames (17k+5); the last equals the first, so the loop is 242
export const HORIZON_Y = 350;

// H3 clip placement on the 1920x480 strip (empty src = static keyframe only).
export const H3 = { src: 'h3/dusk2-s23-graded.mp4', x: 1056, w: 864 };

// The armillary: centre on screen, outer orbit radius, camera tilt (radians).
export const ARM = { cx: 610, cy: 170, r: 600, tilt: 0.5 };

export type V3 = [number, number, number];
export const rotX = ([x, y, z]: V3, a: number): V3 => [x, y * Math.cos(a) - z * Math.sin(a), y * Math.sin(a) + z * Math.cos(a)];
export const rotY = ([x, y, z]: V3, a: number): V3 => [x * Math.cos(a) + z * Math.sin(a), y, -x * Math.sin(a) + z * Math.cos(a)];
export const rotZ = ([x, y, z]: V3, a: number): V3 => [x * Math.cos(a) - y * Math.sin(a), x * Math.sin(a) + y * Math.cos(a), z];
export const project = (p: V3): [number, number, number] => {
  const q = rotX(p, ARM.tilt);
  const f = 1600 / (1600 + q[2]);
  return [ARM.cx + q[0] * f, ARM.cy + q[1] * f, q[2]];
};

// Data dials (bezels drawn here, live arcs and numbers drawn by TURZX on top).
export const DIALS = [
  { id: 'cpu', label: 'CPU', r: 56, x: 300, y: 178 },
  { id: 'gpu', label: 'GPU', r: 56, x: 800, y: 164 },
];

// Where TURZX text widgets go; the mock layer draws sample values here for previews only.
export const TEXTS = {
  time: { x: 1335, y: 118, size: 64 },
  date: { x: 1335, y: 156, size: 20 },
  net: { x: 1232, y: 192, gap: 118 },
};

// Small secondary dials (RAM, VRAM).
export const MINI_DIALS = [
  { id: 'ram', label: 'RAM', r: 34, x: 548, y: 232 },
  { id: 'vram', label: 'VRAM', r: 34, x: 1060, y: 214 },
];

// Stats plate on the lake: six columns of label + value (TURZX text widgets sit on it).
export const PANEL = { x: 40, y: 374, w: 1004, h: 92, col: 162 };

// Where her open book sits on the strip (motes rise from here).
export const BOOK = { x: 1420, y: 330 };
