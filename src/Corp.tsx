import { AbsoluteFill, Img, staticFile, useCurrentFrame } from 'remotion';
import { H3Clip, Layer, TAU, rand } from './common';
import { FontFaces } from './Mock';
import { LOOP } from './layout';

// Scene 2: "Meeting you in the tower". A lobby wall screen beside her carries the data.
const CYAN = '#9FE7FF';
const WHITE = '#EAF6FF';
const CLAY = '#E8875F';
// The wall screen fills the lobby between her and the rain windows, down to the market tape.
// Keep in step with panel/scenes/corp.py, which writes the live values into it.
const SCREEN = { x: 836, y: 16, w: 800, h: 404 };
const COLS = [SCREEN.x + 34, SCREEN.x + 302, SCREEN.x + 566]; // CPU | GPU | TIME + NET
const ROW = { label: SCREEN.y + 92, bars: SCREEN.y + 206, split: SCREEN.y + 262 };
const H3 = { src: 'h3/corp-s1-graded.mp4', x: 0, w: 864 };
const WINDOW = { x: 1652, y: 0, w: 268, h: 470 };

const Screen = ({ t }: { t: number }) => {
  const scanY = SCREEN.y + ((t * 3) % 1) * SCREEN.h;
  return (
    <Layer>
      <defs>
        <linearGradient id="scr" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0" stopColor="#0c1928" />
          <stop offset="1" stopColor="#060d17" />
        </linearGradient>
        <linearGradient id="sheen" x1="0" y1="0" x2="1" y2="1">
          <stop offset="0" stopColor="#ffffff" stopOpacity={0.06} />
          <stop offset="0.3" stopColor="#ffffff" stopOpacity={0} />
        </linearGradient>
        <filter id="bloom" x="-20%" y="-30%" width="140%" height="160%"><feGaussianBlur stdDeviation="20" /></filter>
        <filter id="ao" x="-10%" y="-20%" width="120%" height="140%"><feGaussianBlur stdDeviation="12" /></filter>
        <clipPath id="scrClip"><rect x={SCREEN.x} y={SCREEN.y} width={SCREEN.w} height={SCREEN.h} rx={4} /></clipPath>
      </defs>
      <rect x={SCREEN.x - 4} y={SCREEN.y + 12} width={SCREEN.w + 8} height={SCREEN.h + 6} fill="#000" opacity={0.6} filter="url(#ao)" />
      <rect x={SCREEN.x} y={SCREEN.y} width={SCREEN.w} height={SCREEN.h} fill={CYAN} opacity={0.2} filter="url(#bloom)" />
      <rect x={SCREEN.x - 4} y={SCREEN.y - 4} width={SCREEN.w + 8} height={SCREEN.h + 8} rx={6} fill="#232c37" />
      <line x1={SCREEN.x} y1={SCREEN.y - 3.5} x2={SCREEN.x + SCREEN.w} y2={SCREEN.y - 3.5} stroke="#c8d6e4" strokeOpacity={0.6} />
      <rect x={SCREEN.x} y={SCREEN.y} width={SCREEN.w} height={SCREEN.h} rx={4} fill="url(#scr)" />
      <g clipPath="url(#scrClip)">
        
        {/* header text (screen name, date, weather) is written live by panel/scenes/corp.py */}
        <line x1={SCREEN.x + 24} y1={SCREEN.y + 54} x2={SCREEN.x + SCREEN.w - 24} y2={SCREEN.y + 54} stroke={CYAN} strokeOpacity={0.22} />
        {/* three columns */}
        {[COLS[1] - 30, COLS[2] - 30].map((x) => (
          <line key={x} x1={x} y1={SCREEN.y + 72} x2={x} y2={ROW.split - 18} stroke={CYAN} strokeOpacity={0.18} />
        ))}
        {[['CPU', COLS[0]], ['GPU', COLS[1]], ['TIME', COLS[2]]].map(([label, x]) => (
          <text key={label as string} x={x as number} y={ROW.label} fill={CYAN} fontSize={20} fontFamily="HelvMd" letterSpacing={5}>{label}</text>
        ))}
        {[COLS[0], COLS[1]].map((x, c) => (
          <g key={c}>
            {Array.from({ length: 26 }, (_, k) => {
              const h = 4 + 12 * (0.5 + 0.5 * Math.sin(TAU * (t * (2 + (k % 3)) + rand(k + c * 31))));
              return <rect key={k} x={x + k * 8.5} y={ROW.bars - h} width={5} height={h} fill={k < 10 + c * 6 ? CLAY : CYAN} opacity={0.5} />;
            })}
          </g>
        ))}
        {/* the agent band: Claude and Codex, one row each, written live */}
        <rect x={SCREEN.x} y={ROW.split} width={SCREEN.w} height={SCREEN.h - (ROW.split - SCREEN.y)} fill={CYAN} opacity={0.045} />
        <line x1={SCREEN.x} y1={ROW.split} x2={SCREEN.x + SCREEN.w} y2={ROW.split} stroke={CYAN} strokeOpacity={0.3} />
        <rect x={SCREEN.x} y={scanY} width={SCREEN.w} height={1.5} fill={CYAN} opacity={0.22} />
        <rect x={SCREEN.x} y={SCREEN.y} width={SCREEN.w} height={SCREEN.h} fill="url(#sheen)" />
      </g>
    </Layer>
  );
};

// Rain streaks on the tall windows at the right.
const Rain = ({ t }: { t: number }) => (
  <Layer>
    <clipPath id="win"><rect x={WINDOW.x} y={WINDOW.y} width={WINDOW.w} height={WINDOW.h} /></clipPath>
    <g clipPath="url(#win)" stroke="#CFE6FF" strokeLinecap="round">
      {Array.from({ length: 70 }, (_, i) => {
        const speed = 3 + (i % 3); // whole trips per loop
        const len = 14 + rand(i) * 26;
        const x = WINDOW.x + rand(i + 1) * WINDOW.w;
        const y = ((rand(i + 2) + t * speed) % 1) * (WINDOW.h + len) - len;
        return <line key={i} x1={x} y1={y} x2={x - 2} y2={y + len} strokeWidth={0.8 + rand(i + 3)} opacity={0.18 + rand(i + 4) * 0.3} />;
      })}
    </g>
  </Layer>
);

// `clip` swaps the idle loop for an action clip (same key frame at both ends), e.g. the wave.
export const Corp = ({ clip }: { mock?: boolean; clip?: string }) => {
  const t = useCurrentFrame() / LOOP;
  return (
    <AbsoluteFill style={{ background: '#05080f' }}>
      <FontFaces />
      <Img src={staticFile('bg-corp.png')} style={{ position: 'absolute', inset: 0 }} />
      <H3Clip src={clip ?? H3.src} x={H3.x} w={H3.w} side="right" />
      <Rain t={t} />
      <Screen t={t} />
    </AbsoluteFill>
  );
};
