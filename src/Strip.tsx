import { AbsoluteFill, Img, OffthreadVideo, staticFile, useCurrentFrame } from 'remotion';
import { FontFaces } from './Mock';
import { DuskFaces, DuskMock } from './DuskUI';
import { Constellations, Glints, Motes, Reflection, Wisps } from './Extras';
import { ARM, DIALS, H3, HORIZON_Y, LOOP, project, rotX, rotY, rotZ, V3 } from './layout';

// Every periodic motion uses a whole number of cycles per LOOP, so the last frame
// flows straight back into the first.
const CREAM = '#F4EBDD';
const GOLD = '#E8C48A';
const CLAY = '#D97757';
const TAU = Math.PI * 2;

// ---------- deterministic pseudo-random ----------
const rand = (i: number) => {
  const x = Math.sin(i * 127.1 + 311.7) * 43758.5453;
  return x - Math.floor(x);
};

const ring = (r: number, orient: (p: V3) => V3, n = 160) =>
  Array.from({ length: n + 1 }, (_, i) => {
    const a = (i / n) * TAU;
    return project(orient([r * Math.cos(a), 0, r * Math.sin(a)]));
  });

// Split a projected ring into a back half (behind, dimmer) and a front half.
const pathOf = (pts: [number, number, number][], front: boolean) => {
  let d = '';
  let pen = false;
  for (const [x, y, z] of pts) {
    const ok = front ? z <= 0 : z > 0;
    if (ok) { d += `${pen ? 'L' : 'M'}${x.toFixed(1)} ${y.toFixed(1)}`; pen = true; } else pen = false;
  }
  return d;
};

const Armillary = ({ t }: { t: number }) => {
  const spin = t * TAU; // one turn per loop
  const rings: { r: number; o: (p: V3) => V3; w: number; c: string; dash?: string }[] = [
    { r: ARM.r, o: (p) => p, w: 1.4, c: GOLD },
    { r: ARM.r * 0.86, o: (p) => rotZ(p, 0.05), w: 1, c: CREAM, dash: '1.5 9' },
    { r: ARM.r * 0.62, o: (p) => rotY(rotZ(p, -0.1), spin), w: 2, c: CLAY, dash: '160 50 24 50' },
    { r: ARM.r * 0.7, o: (p) => rotY(rotX(p, Math.PI / 2), spin * 0.5 + 0.9), w: 1, c: GOLD },
    { r: ARM.r * 0.5, o: (p) => rotY(rotX(p, Math.PI / 2 - 0.55), -spin + 1.4), w: 0.8, c: CREAM, dash: '1 6' },
  ];
  return (
    <svg width={1920} height={480} style={{ position: 'absolute', inset: 0 }}>
      <defs>
        <filter id="glow" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="2.2" result="b" />
          <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
      <g filter="url(#glow)" fill="none" strokeLinecap="round">
        {rings.map((g, i) => {
          const pts = ring(g.r, g.o);
          return (
            <g key={i}>
              <path d={pathOf(pts, false)} stroke={g.c} strokeOpacity={0.18} strokeWidth={g.w} strokeDasharray={g.dash} />
              <path d={pathOf(pts, true)} stroke={g.c} strokeOpacity={0.75} strokeWidth={g.w} strokeDasharray={g.dash} />
            </g>
          );
        })}
        <Solids t={t} />
      </g>
    </svg>
  );
};

// Wireframe octahedron and cube riding the outer orbit.
const OCTA: V3[] = [[1, 0, 0], [-1, 0, 0], [0, 1, 0], [0, -1, 0], [0, 0, 1], [0, 0, -1]];
const OCTA_E = [[0, 2], [0, 3], [0, 4], [0, 5], [1, 2], [1, 3], [1, 4], [1, 5], [2, 4], [4, 3], [3, 5], [5, 2]];
const CUBE: V3[] = [-1, 1].flatMap((x) => [-1, 1].flatMap((y) => [-1, 1].map((z) => [x, y, z] as V3)));
const CUBE_E = [[0, 1], [0, 2], [0, 4], [1, 3], [1, 5], [2, 3], [2, 6], [3, 7], [4, 5], [4, 6], [5, 7], [6, 7]];

const Solids = ({ t }: { t: number }) => {
  const items = [
    { v: OCTA, e: OCTA_E, size: 22, orbit: ARM.r, phase: 0.08, spin: 2, c: CREAM },
    { v: CUBE, e: CUBE_E, size: 13, orbit: ARM.r, phase: 0.55, spin: -1, c: GOLD },
    { v: OCTA, e: OCTA_E, size: 12, orbit: ARM.r * 0.62, phase: 0.4, spin: 3, c: CLAY },
  ];
  return (
    <>
      {items.map((s, k) => {
        const a = (t + s.phase) * TAU * (s.orbit < ARM.r ? 1 : -1);
        const c: V3 = [s.orbit * Math.cos(a), 0, s.orbit * Math.sin(a)];
        const lift = Math.sin(t * TAU * 2 + k) * 8;
        const pts = s.v.map((p) => {
          let q = rotY(rotX(p, 0.6 + k), t * TAU * s.spin);
          q = [q[0] * s.size + c[0], q[1] * s.size + c[1] - 40 + lift, q[2] * s.size + c[2]];
          return project(q);
        });
        const depth = project(c)[2];
        return (
          <g key={k} opacity={(depth > 0 ? 0.35 : 0.95) * Math.max(0, Math.min(1, (370 - project(c)[1]) / 50))}>
            {s.e.map(([i, j], n) => (
              <line key={n} x1={pts[i][0]} y1={pts[i][1]} x2={pts[j][0]} y2={pts[j][1]} stroke={s.c} strokeWidth={1.2} />
            ))}
          </g>
        );
      })}
    </>
  );
};

const Stars = ({ t }: { t: number }) => (
  <svg width={1920} height={480} style={{ position: 'absolute', inset: 0 }}>
    {Array.from({ length: 70 }, (_, i) => {
      const x = rand(i) * 1300, y = rand(i + 99) * (HORIZON_Y - 90);
      const tw = 0.35 + 0.65 * (0.5 + 0.5 * Math.sin(TAU * (t * (1 + (i % 3)) + rand(i + 7))));
      const r = 0.6 + rand(i + 3) * 1.1;
      return <circle key={i} cx={x} cy={y} r={r} fill={CREAM} opacity={tw * (1 - y / HORIZON_Y) * 0.9} />;
    })}
  </svg>
);

const Horizon = ({ t }: { t: number }) => {
  const x = -400 + ((t * 2) % 1) * 2300; // a glint slides along the horizon twice per loop
  return (
    <div style={{
      position: 'absolute', left: 0, width: 1440, top: HORIZON_Y - 2, height: 4,
      background: `radial-gradient(ellipse 260px 3px at ${x}px 50%, rgba(255,214,170,0.9), transparent)`,
    }} />
  );
};

export const Strip = ({ mock = false }: { mock?: boolean }) => {
  const frame = useCurrentFrame();
  const t = frame / LOOP;
  return (
    <AbsoluteFill style={{ background: '#1a1d45' }}>
      <Img src={staticFile('bg-v2.png')} style={{ position: 'absolute', inset: 0 }} />
      {H3.src && (
        <OffthreadVideo src={staticFile(H3.src)} muted style={{
          position: 'absolute', left: H3.x, top: 0, width: H3.w, height: 480,
          WebkitMaskImage: 'linear-gradient(90deg, transparent 0, black 180px)',
          maskImage: 'linear-gradient(90deg, transparent 0, black 180px)',
        }} />
      )}
      <Stars t={t} />
      <Constellations t={t} />
      <Wisps t={t} />
      <Horizon t={t} />
      <Reflection t={t}><Armillary t={t} /></Reflection>
      <Armillary t={t} />
      <Motes t={t} />
      <Glints t={t} />
      <DuskFaces t={t} />
      <FontFaces />
      {mock && <DuskMock />}
    </AbsoluteFill>
  );
};
