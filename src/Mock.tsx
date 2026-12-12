import { staticFile } from 'remotion';
import { DIALS, MINI_DIALS, PANEL, TEXTS } from './layout';

// Preview-only stand-ins for what TURZX draws live: dial arcs, numbers, time and stats.
// Fonts are the ones TURZX ships, so the preview matches the device.
// Legibility floor (measured from the stock 魅蓝CN theme): cap height >= 12-13 px, i.e. >= 18 px
// type, no Thin weights for small text, and a dark halo or plate behind every label.
export const FontFaces = () => (
  <style>{`
    @font-face { font-family: 'Garamond3'; src: url('${staticFile('fonts/Garamond3LTStd.otf')}'); }
    @font-face { font-family: 'HelvLight'; src: url('${staticFile('fonts/HelveticaNeueLTPro-Lt.otf')}'); }
    @font-face { font-family: 'HelvRoman'; src: url('${staticFile('fonts/HelveticaNeueLTPro-Roman.otf')}'); }
    @font-face { font-family: 'HelvMd'; src: url('${staticFile('fonts/HelveticaNeueLTPro-Md.otf')}'); }
  `}</style>
);

export const HALO = {
  stroke: '#0b0d2a', strokeOpacity: 0.7, strokeWidth: 5, strokeLinejoin: 'round' as const,
  style: { paintOrder: 'stroke' as const },
};

const SAMPLE: Record<string, { pct: number; big: string; sub: string }> = {
  cpu: { pct: 0.42, big: '42', sub: '61°C' },
  gpu: { pct: 0.67, big: '67', sub: '58°C' },
};

const arc = (r: number, from: number, to: number) => {
  const p = (a: number) => [r * Math.sin(a), -r * Math.cos(a)];
  const [x0, y0] = p(from), [x1, y1] = p(to);
  return `M${x0} ${y0} A${r} ${r} 0 ${to - from > Math.PI ? 1 : 0} 1 ${x1} ${y1}`;
};

const STATS = [
  ['CPU FREQ', '4.8 GHz'], ['CPU POWER', '88 W'], ['GPU FREQ', '2.6 GHz'],
  ['GPU POWER', '210 W'], ['UPLOAD', '12 KB/s'], ['DOWNLOAD', '1.4 MB/s'],
];

export const Mock = () => (
  <svg width={1920} height={480} style={{ position: 'absolute', inset: 0 }}>
    <defs>
      <linearGradient id="fill" x1="0" y1="1" x2="1" y2="0">
        <stop offset="0" stopColor="#E8C48A" />
        <stop offset="1" stopColor="#D97757" />
      </linearGradient>
    </defs>
    {DIALS.map((d) => {
      const s = SAMPLE[d.id];
      const start = -Math.PI * 0.75, span = Math.PI * 1.5;
      return (
        <g key={d.id} transform={`translate(${d.x} ${d.y})`}>
          <path d={arc(d.r, start, start + span * s.pct)} fill="none" stroke="url(#fill)" strokeWidth={6} strokeLinecap="round" />
          <text y={10} textAnchor="middle" fill="#F4EBDD" fontSize={46} fontFamily="HelvLight" {...HALO}>{s.big}</text>
          <text y={36} textAnchor="middle" fill="#F2D3A8" fontSize={20} fontFamily="HelvMd" {...HALO}>{s.sub}</text>
        </g>
      );
    })}
    {MINI_DIALS.map((d, i) => {
      const pct = [0.54, 0.31][i];
      return (
        <g key={d.id} transform={`translate(${d.x} ${d.y})`}>
          <path d={arc(d.r, 0, Math.PI * 2 * pct)} fill="none" stroke="url(#fill)" strokeWidth={4} strokeLinecap="round" />
          <text y={8} textAnchor="middle" fill="#F4EBDD" fontSize={24} fontFamily="HelvRoman" {...HALO}>{Math.round(pct * 100)}</text>
        </g>
      );
    })}
    <text x={TEXTS.time.x} y={TEXTS.time.y} textAnchor="middle" fill="#F4EBDD" fontSize={TEXTS.time.size} fontFamily="Garamond3" letterSpacing={2} {...HALO}>14:55</text>
    <text x={TEXTS.date.x} y={TEXTS.date.y} textAnchor="middle" fill="#F2D3A8" fontSize={TEXTS.date.size} fontFamily="HelvMd" letterSpacing={3} {...HALO}>THU · 11 DEC</text>
    {STATS.map(([label, value], i) => {
      const x = PANEL.x + 28 + i * PANEL.col;
      return (
        <g key={label}>
          <text x={x} y={PANEL.y + 34} fill="#E8C48A" fontSize={18} fontFamily="HelvMd" letterSpacing={1}>{label}</text>
          <text x={x} y={PANEL.y + 70} fill="#F4EBDD" fontSize={26} fontFamily="HelvRoman">{value}</text>
        </g>
      );
    })}
  </svg>
);
