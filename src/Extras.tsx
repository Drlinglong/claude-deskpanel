import { HORIZON_Y, MINI_DIALS, BOOK, PANEL } from './layout';
import { HALO } from './Mock';

// Extra layers for scene 1. Every motion completes a whole number of cycles per loop (t: 0..1).
const CREAM = '#F4EBDD';
const GOLD = '#E8C48A';
const CLAY = '#D97757';
const TAU = Math.PI * 2;
const rand = (i: number) => {
  const x = Math.sin(i * 91.7 + 17.3) * 43758.5453;
  return x - Math.floor(x);
};

// Mirror a layer into the lake below the horizon, faded and rippled.
export const Reflection = ({ children, t }: { children: React.ReactNode; t: number }) => (
  <div style={{
    position: 'absolute', inset: 0, overflow: 'hidden',
    clipPath: `inset(${HORIZON_Y}px 0 0 0)`,
    WebkitMaskImage: `linear-gradient(180deg, transparent ${HORIZON_Y}px, rgba(0,0,0,0.9) ${HORIZON_Y + 6}px, rgba(0,0,0,0.25) 480px)`,
    maskImage: `linear-gradient(180deg, transparent ${HORIZON_Y}px, rgba(0,0,0,0.9) ${HORIZON_Y + 6}px, rgba(0,0,0,0.25) 480px)`,
  }}>
    <svg width={0} height={0} style={{ position: 'absolute' }}>
      <filter id="ripple">
        <feTurbulence type="fractalNoise" baseFrequency="0.004 0.09" numOctaves={2} seed={3} result="n">
          <animate attributeName="seed" dur="1s" values="3" />
        </feTurbulence>
        <feOffset in="n" dx={0} dy={Math.sin(t * TAU) * 6} result="m" />
        <feDisplacementMap in="SourceGraphic" in2="m" scale={10} xChannelSelector="R" yChannelSelector="G" />
      </filter>
    </svg>
    <div style={{ position: 'absolute', inset: 0, transform: `matrix(1,0,0,-1,0,${2 * HORIZON_Y})`, filter: 'url(#ripple)' }}>
      {children}
    </div>
  </div>
);

// Gold motes rising out of her book and drifting up-left into the sky.
export const Motes = ({ t }: { t: number }) => (
  <svg width={1920} height={480} style={{ position: 'absolute', inset: 0 }}>
    <defs>
      <radialGradient id="mote">
        <stop offset="0" stopColor="#FFF4DA" />
        <stop offset="0.35" stopColor={GOLD} stopOpacity={0.8} />
        <stop offset="1" stopColor={CLAY} stopOpacity={0} />
      </radialGradient>
    </defs>
    {Array.from({ length: 46 }, (_, i) => {
      const p = (t * (i % 3 === 0 ? 2 : 1) + rand(i)) % 1; // life phase, 1-2 trips per loop
      const reach = 500 + rand(i + 5) * 900;
      const x = BOOK.x - p * reach + Math.sin(TAU * (p * 2 + rand(i + 9))) * 18;
      const y = BOOK.y - p * (140 + rand(i + 2) * 180) - Math.sin(p * Math.PI) * 30;
      const a = Math.sin(p * Math.PI) * (0.5 + rand(i + 4) * 0.5);
      const r = 0.8 + rand(i + 6) * 1.6;
      const sparkle = i % 7 === 0;
      const len = 7 + rand(i + 11) * 9;
      return (
        <g key={i} opacity={a} transform={`translate(${x} ${y})`}>
          <circle r={r * 4} fill="url(#mote)" opacity={0.6} />
          <circle r={r} fill="#FFF8E8" />
          {sparkle && (
            <g stroke="#FFF4DA" strokeWidth={0.8} strokeLinecap="round">
              <line x1={-len} y1={0} x2={len} y2={0} />
              <line x1={0} y1={-len} x2={0} y2={len} />
            </g>
          )}
        </g>
      );
    })}
  </svg>
);

// Large four-point starbursts that swell and fade, like glints on glass.
export const Glints = ({ t }: { t: number }) => (
  <svg width={1920} height={480} style={{ position: 'absolute', inset: 0 }}>
    {[[205, 70], [668, 128], [1180, 52], [930, 300], [420, 300]].map(([x, y], i) => {
      const s = Math.max(0, Math.sin(TAU * (t * (i % 2 ? 2 : 1) + i * 0.21)));
      const len = 10 + s * 26;
      return (
        <g key={i} transform={`translate(${x} ${y})`} opacity={0.2 + 0.8 * s} stroke="#FFF4DA" strokeLinecap="round">
          <line x1={-len} y1={0} x2={len} y2={0} strokeWidth={0.9} />
          <line x1={0} y1={-len * 0.8} x2={0} y2={len * 0.8} strokeWidth={0.9} />
          <circle r={1.8} fill="#FFFFFF" stroke="none" />
        </g>
      );
    })}
  </svg>
);

// A few faint constellations with tiny catalogue labels.
const CONSTELLATIONS = [
  { name: 'LYRA', pts: [[470, 44], [505, 70], [492, 108], [530, 118], [548, 84]] },
  { name: 'CYGNUS', pts: [[980, 30], [1010, 72], [1046, 104], [1010, 72], [968, 92], [1010, 72], [1050, 52]] },
  { name: 'AQUILA', pts: [[120, 120], [150, 104], [182, 96], [150, 104], [142, 140]] },
];
export const Constellations = ({ t }: { t: number }) => (
  <svg width={1920} height={480} style={{ position: 'absolute', inset: 0 }}>
    {CONSTELLATIONS.map((c, k) => {
      const glow = 0.35 + 0.25 * Math.sin(TAU * (t + k / 3));
      return (
        <g key={c.name} opacity={glow}>
          <polyline points={c.pts.map((p) => p.join(',')).join(' ')} fill="none" stroke={CREAM} strokeWidth={0.7} strokeDasharray="3 4" />
          {c.pts.map(([x, y], n) => <circle key={n} cx={x} cy={y} r={1.8} fill={CREAM} />)}
        </g>
      );
    })}
  </svg>
);

// Thin cloud wisps drifting along the horizon (wrap around once per loop).
export const Wisps = ({ t }: { t: number }) => (
  <svg width={1920} height={480} style={{ position: 'absolute', inset: 0 }}>
    <defs>
      <filter id="soft"><feGaussianBlur stdDeviation="6" /></filter>
    </defs>
    {Array.from({ length: 7 }, (_, i) => {
      const w = 220 + rand(i + 1) * 320;
      const x = ((rand(i) + t) % 1) * (1920 + w) - w;
      const y = HORIZON_Y - 18 - rand(i + 3) * 70;
      return <ellipse key={i} cx={x + w / 2} cy={y} rx={w / 2} ry={4 + rand(i + 8) * 5}
        fill={i % 2 ? '#F2B58F' : '#B99AC8'} opacity={0.22} filter="url(#soft)" />;
    })}
  </svg>
);

// Bezels for the small dials and the dark plate under the stats row.
export const MiniBezels = ({ t }: { t: number }) => (
  <svg width={1920} height={480} style={{ position: 'absolute', inset: 0 }}>
    {MINI_DIALS.map((d, i) => (
      <g key={d.id} transform={`translate(${d.x} ${d.y})`}>
        <circle r={d.r + 6} fill="#0d1030" fillOpacity={0.35} stroke={GOLD} strokeOpacity={0.45} strokeWidth={0.8} />
        <circle r={d.r} fill="none" stroke={CREAM} strokeOpacity={0.14} strokeWidth={3} />
        <circle r={d.r + 10} fill="none" stroke={CREAM} strokeOpacity={0.4} strokeWidth={0.8}
          strokeDasharray="1 5" transform={`rotate(${(i ? -1 : 1) * t * 360})`} />
        <text y={d.r + 36} textAnchor="middle" fill={GOLD} fontSize={19} letterSpacing={3} fontFamily="Garamond3" {...HALO}>{d.label}</text>
      </g>
    ))}
    <g transform={`translate(${PANEL.x} ${PANEL.y})`}>
      <rect width={PANEL.w} height={PANEL.h} rx={10} fill="#0b0d2a" fillOpacity={0.62} />
      <rect width={PANEL.w} height={PANEL.h} rx={10} fill="none" stroke={GOLD} strokeOpacity={0.4} strokeWidth={1} />
      {Array.from({ length: 5 }, (_, k) => (
        <line key={k} x1={(k + 1) * PANEL.col + 12} y1={16} x2={(k + 1) * PANEL.col + 12} y2={PANEL.h - 16} stroke={GOLD} strokeOpacity={0.25} />
      ))}
    </g>
  </svg>
);
