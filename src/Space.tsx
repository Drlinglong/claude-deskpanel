import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { H3Clip, Layer, TAU, arcPath, rand } from './common';
import { FontFaces } from './Mock';
import { LOOP } from './layout';

// Scene 3: "Observation deck". The data is projected onto the window glass as thin holographic
// line work. No cards: legibility comes from soft dark pools in the nebula behind each cluster,
// because TURZX draws its values as flat text with no outline or shadow.
const TEAL = '#86F2E6';
const IVORY = '#FFF6E8';
const GOLD = '#EAD09A';
const H3 = { src: 'h3/space-s1-graded.mp4', x: 0, w: 864 };
const PLANET = { x: 1622, y: 246, r: 132 };
const GR = 58;
const GAUGES = [
  { id: 'cpu', label: 'CPU', x: 1000, y: 250 },
  { id: 'gpu', label: 'GPU', x: 1206, y: 250 },
];
const TIME = { x: 1104, y: 98 };
const START = -Math.PI * 0.75;
const SPAN = Math.PI * 1.5;
// RAM and VRAM arcs ride the targeting ring, upper-left quarter of the planet.
const RING = [
  { id: 'ram', label: 'RAM', r: PLANET.r + 58 },
  { id: 'vram', label: 'VRAM', r: PLANET.r + 80 },
];
const RA0 = Math.PI * 1.04, RSPAN = Math.PI * 0.42; // lower-left quarter, from 6 o'clock toward 9
const LEGEND = { x: 1388, y: 372, dy: 32 };

const Hud = ({ t }: { t: number }) => {
  const spin = t * 360;
  return (
    <Layer>
      <defs>
        <radialGradient id="dark">
          <stop offset="0" stopColor="#040a12" stopOpacity={0.8} />
          <stop offset="0.6" stopColor="#040a12" stopOpacity={0.4} />
          <stop offset="1" stopColor="#040a12" stopOpacity={0} />
        </radialGradient>
        <filter id="holo" x="-20%" y="-20%" width="140%" height="140%">
          <feGaussianBlur stdDeviation="1.8" result="b" />
          <feMerge><feMergeNode in="b" /><feMergeNode in="SourceGraphic" /></feMerge>
        </filter>
      </defs>
      {/* soft dark pools behind the clusters */}
      <ellipse cx={1103} cy={210} rx={300} ry={200} fill="url(#dark)" />
      <ellipse cx={LEGEND.x - 40} cy={LEGEND.y + 8} rx={150} ry={70} fill="url(#dark)" opacity={0.8} />

      <g filter="url(#holo)" fill="none" strokeLinecap="round">
        {/* hairline under the clock */}
        <line x1={TIME.x - 150} y1={TIME.y + 18} x2={TIME.x + 150} y2={TIME.y + 18} stroke={TEAL} strokeOpacity={0.5} />
        <circle cx={TIME.x - 150} cy={TIME.y + 18} r={2.5} fill={TEAL} />
        <circle cx={TIME.x + 150} cy={TIME.y + 18} r={2.5} fill={TEAL} />
        {GAUGES.map((g, i) => (
          <g key={g.id} transform={`translate(${g.x} ${g.y})`}>
            <path d={arcPath(GR, START, START + SPAN)} stroke={TEAL} strokeOpacity={0.2} strokeWidth={6} />
            <g transform={`rotate(${(i ? -1 : 1) * spin})`}>
              {Array.from({ length: 48 }, (_, k) => (
                <line key={k} x1={0} y1={-(GR + 10)} x2={0} y2={-(GR + (k % 4 ? 13 : 18))}
                  stroke={k % 4 ? TEAL : GOLD} strokeOpacity={k % 4 ? 0.35 : 0.85} strokeWidth={1.1} transform={`rotate(${k * 7.5})`} />
              ))}
            </g>
          </g>
        ))}
        {/* targeting ring around the planet */}
        <g transform={`translate(${PLANET.x} ${PLANET.y})`}>
          <circle r={PLANET.r + 26} stroke={TEAL} strokeOpacity={0.4} strokeWidth={1} />
          <g transform={`rotate(${spin})`}>
            {Array.from({ length: 72 }, (_, k) => (
              <line key={k} x1={0} y1={-(PLANET.r + 32)} x2={0} y2={-(PLANET.r + (k % 6 ? 36 : 43))}
                stroke={GOLD} strokeOpacity={k % 6 ? 0.3 : 0.75} transform={`rotate(${k * 5})`} />
            ))}
          </g>
          {RING.map((r) => <path key={r.id} d={arcPath(r.r, RA0, RA0 + RSPAN)} stroke={TEAL} strokeOpacity={0.2} strokeWidth={6} />)}
          {[0, 1, 2, 3].map((q) => (
            <path key={q} d={`M${-PLANET.r - 4} ${-PLANET.r + 24} V${-PLANET.r - 4} H${-PLANET.r + 24}`}
              stroke={IVORY} strokeOpacity={0.6} strokeWidth={1.3} transform={`rotate(${q * 90})`} />
          ))}
        </g>
      </g>
      {/* baked labels */}
      {GAUGES.map((g) => (
        <text key={g.id} x={g.x} y={g.y + GR + 4} textAnchor="middle" fill={GOLD} fontSize={18} fontFamily="HelvMd" letterSpacing={4}>{g.label}</text>
      ))}
      {RING.map((r, i) => (
        <g key={r.id}>
          <rect x={LEGEND.x - 112} y={LEGEND.y + i * LEGEND.dy - 12} width={14} height={4} rx={2} fill={i ? TEAL : GOLD} />
          <text x={LEGEND.x - 90} y={LEGEND.y + i * LEGEND.dy - 3} fill={GOLD} fontSize={18} fontFamily="HelvMd" letterSpacing={2}>{r.label}</text>
        </g>
      ))}
      <text x={TIME.x - 150} y={TIME.y + 50} fill={GOLD} fontSize={20} fontFamily="HelvMd">↑</text>
      <text x={TIME.x + 10} y={TIME.y + 50} fill={GOLD} fontSize={20} fontFamily="HelvMd">↓</text>
    </Layer>
  );
};

// A soft reflection sweeping across the glass once per loop.
const Glint = ({ t }: { t: number }) => {
  const x = -600 + t * 3000;
  return (
    <div style={{
      position: 'absolute', inset: 0, pointerEvents: 'none', mixBlendMode: 'screen',
      background: `linear-gradient(115deg, transparent ${x}px, rgba(200,255,250,0.06) ${x + 80}px, rgba(255,255,255,0.1) ${x + 110}px, transparent ${x + 220}px)`,
    }} />
  );
};

// Slow drifting space dust in front of the window.
const Dust = ({ t }: { t: number }) => (
  <Layer>
    {Array.from({ length: 40 }, (_, i) => {
      const x = 880 + ((rand(i) + t) % 1) * 1040;
      const y = rand(i + 50) * 480 + Math.sin(TAU * (t + rand(i + 9))) * 6;
      return <circle key={i} cx={x} cy={y} r={0.6 + rand(i + 3)} fill={IVORY}
        opacity={0.2 + 0.5 * (0.5 + 0.5 * Math.sin(TAU * (t * 2 + rand(i + 4))))} />;
    })}
  </Layer>
);

// What TURZX will draw: plain flat text and arcs, previews only.
const SAMPLE = [
  { pct: 0.42, temp: '61°C', meta: '4.8 GHz · 88 W' },
  { pct: 0.67, temp: '58°C', meta: '2.6 GHz · 210 W' },
];
const Mock = () => (
  <Layer>
    {GAUGES.map((g, i) => {
      const s = SAMPLE[i];
      return (
        <g key={g.id} transform={`translate(${g.x} ${g.y})`}>
          <path d={arcPath(GR, START, START + SPAN * s.pct)} fill="none" stroke={TEAL} strokeWidth={6} strokeLinecap="round" />
          <text y={4} textAnchor="middle" fill={IVORY} fontSize={44} fontFamily="HelvLight">{Math.round(s.pct * 100)}</text>
          <text y={30} textAnchor="middle" fill={TEAL} fontSize={20} fontFamily="HelvMd">{s.temp}</text>
          <text y={GR + 48} textAnchor="middle" fill={IVORY} fontSize={20} fontFamily="HelvRoman">{s.meta}</text>
        </g>
      );
    })}
    <g transform={`translate(${PLANET.x} ${PLANET.y})`} fill="none" strokeLinecap="round" strokeWidth={6}>
      <path d={arcPath(RING[0].r, RA0, RA0 + RSPAN * 0.54)} stroke={GOLD} />
      <path d={arcPath(RING[1].r, RA0, RA0 + RSPAN * 0.31)} stroke={TEAL} />
    </g>
    {RING.map((r, i) => (
      <text key={r.id} x={LEGEND.x + 62} y={LEGEND.y + i * LEGEND.dy - 2} textAnchor="end" fill={IVORY} fontSize={22} fontFamily="HelvRoman">{['54%', '31%'][i]}</text>
    ))}
    <text x={TIME.x} y={TIME.y} textAnchor="middle" fill={IVORY} fontSize={60} fontFamily="HelvLight" letterSpacing={2}>14:55</text>
    <text x={TIME.x - 128} y={TIME.y + 50} fill={IVORY} fontSize={20} fontFamily="HelvRoman">12 KB/s</text>
    <text x={TIME.x + 32} y={TIME.y + 50} fill={IVORY} fontSize={20} fontFamily="HelvRoman">1.4 MB/s</text>
  </Layer>
);

export const Space = ({ mock = false }: { mock?: boolean }) => {
  const t = useCurrentFrame() / LOOP;
  return (
    <AbsoluteFill style={{ background: '#050912' }}>
      <FontFaces />
      <Img src={staticFile('bg-space.png')} style={{ position: 'absolute', inset: 0 }} />
      {H3.src && <H3Clip src={H3.src} x={H3.x} w={H3.w} side="right" />}
      <Dust t={t} />
      <Hud t={t} />
      {mock && <Mock />}
      <Glint t={t} />
    </AbsoluteFill>
  );
};
