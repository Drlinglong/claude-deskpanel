import { arcPath, Layer } from './common';
import { DIALS, MINI_DIALS, TEXTS } from './layout';

// Scene 1 data faces. Design rules:
// - TURZX draws live values as plain flat text (font, size, colour only: no outline, no shadow),
//   so legibility has to come from the picture: soft, feathered dusk-dark pools behind each
//   cluster, never hard boxes.
// - Data sits with the instrument it belongs to: a 270-degree dial, its label in the opening,
//   load and temperature inside, clock and power on one line beneath.
// - Floor: 18 px type (cap height ~13 px), measured from the stock 魅蓝CN theme.
const CREAM = '#F6EEE2';
const GOLD = '#EBC88E';
const WARM = '#F3B98F';
const START = -Math.PI * 0.75;
const SPAN = Math.PI * 1.5;

const Pool = ({ x, y, rx, ry, o = 0.5 }: { x: number; y: number; rx: number; ry: number; o?: number }) => (
  <ellipse cx={x} cy={y} rx={rx} ry={ry} fill="url(#pool)" opacity={o} />
);

export const DuskFaces = ({ t }: { t: number }) => (
  <Layer>
    <defs>
      <radialGradient id="pool">
        <stop offset="0" stopColor="#0c0e2c" stopOpacity={0.85} />
        <stop offset="0.55" stopColor="#0c0e2c" stopOpacity={0.45} />
        <stop offset="1" stopColor="#0c0e2c" stopOpacity={0} />
      </radialGradient>
      <filter id="lbl" x="-30%" y="-60%" width="160%" height="220%">
        <feGaussianBlur in="SourceAlpha" stdDeviation="2.5" />
        <feComponentTransfer><feFuncA type="linear" slope="0.8" /></feComponentTransfer>
        <feMerge><feMergeNode /><feMergeNode in="SourceGraphic" /></feMerge>
      </filter>
    </defs>
    {/* dusk-dark pools under each cluster */}
    {DIALS.map((d) => <Pool key={d.id} x={d.x} y={d.y + 22} rx={d.r + 120} ry={d.r + 78} />)}
    {MINI_DIALS.map((d) => <Pool key={d.id} x={d.x} y={d.y + 10} rx={d.r + 60} ry={d.r + 48} o={0.42} />)}
    <Pool x={TEXTS.time.x} y={TEXTS.time.y + 12} rx={250} ry={120} o={0.45} />

    {DIALS.map((d, i) => {
      const turn = (i ? -1 : 1) * t * 360;
      return (
        <g key={d.id} transform={`translate(${d.x} ${d.y})`}>
          {/* track: TURZX lays its live arc on top of this */}
          <path d={arcPath(d.r, START, START + SPAN)} fill="none" stroke={CREAM} strokeOpacity={0.16} strokeWidth={6} strokeLinecap="round" />
          {/* slowly turning minute ring, open at the bottom like the track */}
          <g transform={`rotate(${turn})`}>
            {Array.from({ length: 60 }, (_, k) => (
              <line key={k} x1={0} y1={-(d.r + 11)} x2={0} y2={-(d.r + (k % 5 ? 14 : 19))}
                stroke={k % 5 ? CREAM : GOLD} strokeOpacity={k % 5 ? 0.28 : 0.8} strokeWidth={1.1}
                transform={`rotate(${k * 6})`} />
            ))}
          </g>
          {/* label in the opening of the dial */}
          <text y={d.r + 12} textAnchor="middle" fill={GOLD} fontSize={18} fontFamily="HelvMd" letterSpacing={4} filter="url(#lbl)">{d.label}</text>
        </g>
      );
    })}
    {MINI_DIALS.map((d) => (
      <g key={d.id} transform={`translate(${d.x} ${d.y})`}>
        <path d={arcPath(d.r, START, START + SPAN)} fill="none" stroke={CREAM} strokeOpacity={0.16} strokeWidth={4} strokeLinecap="round" />
        <text y={d.r + 4} textAnchor="middle" fill={GOLD} fontSize={18} fontFamily="HelvMd" letterSpacing={3} filter="url(#lbl)">{d.label}</text>
      </g>
    ))}
    {/* network arrows next to the clock; TURZX fills in the speeds */}
    <text x={TEXTS.net.x} y={TEXTS.net.y} fill={GOLD} fontSize={20} fontFamily="HelvMd" filter="url(#lbl)">↑</text>
    <text x={TEXTS.net.x + TEXTS.net.gap} y={TEXTS.net.y} fill={GOLD} fontSize={20} fontFamily="HelvMd" filter="url(#lbl)">↓</text>
  </Layer>
);

// What TURZX will draw, as plain text with no effects, for previews only.
const SAMPLE = {
  cpu: { pct: 0.42, temp: '61°C', meta: '4.8 GHz  ·  88 W' },
  gpu: { pct: 0.67, temp: '58°C', meta: '2.6 GHz  ·  210 W' },
} as const;

export const DuskMock = () => (
  <Layer>
    <defs>
      <linearGradient id="fill" x1="0" y1="1" x2="1" y2="0">
        <stop offset="0" stopColor={GOLD} />
        <stop offset="1" stopColor="#E07A55" />
      </linearGradient>
    </defs>
    {DIALS.map((d) => {
      const s = SAMPLE[d.id as 'cpu' | 'gpu'];
      return (
        <g key={d.id} transform={`translate(${d.x} ${d.y})`}>
          <path d={arcPath(d.r, START, START + SPAN * s.pct)} fill="none" stroke="url(#fill)" strokeWidth={6} strokeLinecap="round" />
          <text y={4} textAnchor="middle" fill={CREAM} fontSize={46} fontFamily="HelvLight">{Math.round(s.pct * 100)}</text>
          <text y={30} textAnchor="middle" fill={WARM} fontSize={20} fontFamily="HelvMd">{s.temp}</text>
          <text y={d.r + 50} textAnchor="middle" fill={CREAM} fontSize={20} fontFamily="HelvRoman">{s.meta}</text>
        </g>
      );
    })}
    {MINI_DIALS.map((d, i) => {
      const pct = [0.54, 0.31][i];
      return (
        <g key={d.id} transform={`translate(${d.x} ${d.y})`}>
          <path d={arcPath(d.r, START, START + SPAN * pct)} fill="none" stroke="url(#fill)" strokeWidth={4} strokeLinecap="round" />
          <text y={8} textAnchor="middle" fill={CREAM} fontSize={24} fontFamily="HelvRoman">{Math.round(pct * 100)}</text>
        </g>
      );
    })}
    <text x={TEXTS.time.x} y={TEXTS.time.y} textAnchor="middle" fill={CREAM} fontSize={TEXTS.time.size} fontFamily="Garamond3" letterSpacing={2}>14:55</text>
    <text x={TEXTS.date.x} y={TEXTS.date.y} textAnchor="middle" fill={GOLD} fontSize={TEXTS.date.size} fontFamily="HelvMd" letterSpacing={4}>THURSDAY  11 DEC</text>
    <text x={TEXTS.net.x + 20} y={TEXTS.net.y} fill={CREAM} fontSize={20} fontFamily="HelvRoman">12 KB/s</text>
    <text x={TEXTS.net.x + TEXTS.net.gap + 20} y={TEXTS.net.y} fill={CREAM} fontSize={20} fontFamily="HelvRoman">1.4 MB/s</text>
  </Layer>
);
