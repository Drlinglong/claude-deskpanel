import { OffthreadVideo, staticFile } from 'remotion';

// Shared pieces for every scene.
export const TAU = Math.PI * 2;
export const rand = (i: number) => {
  const x = Math.sin(i * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

// Legibility floor (measured from the stock 魅蓝CN theme at 1920x480): cap height >= 12-13 px,
// i.e. >= 18 px type; no Thin weights for small text; a dark halo or plate behind every label.
export const MIN_TEXT = 18;
export const halo = (color = '#0b0d2a', width = 5, opacity = 0.7) => ({
  stroke: color, strokeOpacity: opacity, strokeWidth: width, strokeLinejoin: 'round' as const,
  style: { paintOrder: 'stroke' as const },
});

export const arcPath = (r: number, from: number, to: number) => {
  const p = (a: number) => [r * Math.sin(a), -r * Math.cos(a)];
  const [x0, y0] = p(from), [x1, y1] = p(to);
  return `M${x0} ${y0} A${r} ${r} 0 ${to - from > Math.PI ? 1 : 0} 1 ${x1} ${y1}`;
};

// An H3 clip placed on the strip, feathered into the static background on one side.
export const H3Clip = ({ src, x, w, feather = 180, side = 'left' }:
  { src: string; x: number; w: number; feather?: number; side?: 'left' | 'right' }) => {
  const mask = side === 'left'
    ? `linear-gradient(90deg, transparent 0, black ${feather}px)`
    : `linear-gradient(270deg, transparent 0, black ${feather}px)`;
  return (
    <OffthreadVideo src={staticFile(src)} muted style={{
      position: 'absolute', left: x, top: 0, width: w, height: 480, WebkitMaskImage: mask, maskImage: mask,
    }} />
  );
};

export const Layer = ({ children }: { children: React.ReactNode }) => (
  <svg width={1920} height={480} style={{ position: 'absolute', inset: 0 }}>{children}</svg>
);
