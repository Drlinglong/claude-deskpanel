import { AbsoluteFill, Img, staticFile } from 'remotion';
import { H3Clip } from './common';

const SLOT = { x: 257, w: 864, feather: 150, side: 'right' } as const;
const ART_MASK = `linear-gradient(90deg,
  #00000008 257px, #00000038 300px, #00000094 350px, #000000cc 385px,
  #000000eb 410px, black 450px, black 865px, #000000eb 890px,
  #000000b3 920px, #00000066 950px, #00000024 980px, #00000008 1000px, transparent 1015px)`;

export const Frontier = ({ clip = '' }: { clip?: string }) => (
  <AbsoluteFill style={{ background: 'linear-gradient(#10131f, #0d101c 428px)', overflow: 'hidden' }}>
    <AbsoluteFill style={{ maskImage: ART_MASK, WebkitMaskImage: ART_MASK }}>
      <Img src={staticFile('bg-frontier.png')} style={{ position: 'absolute', left: SLOT.x, top: 0 }} />
      {clip ? (
        <H3Clip src={clip} {...SLOT} />
      ) : (
        <Img src={staticFile('key-frontier.png')} style={{
          position: 'absolute', left: SLOT.x, top: 0, width: SLOT.w, height: 480,
          maskImage: `linear-gradient(270deg, transparent, black ${SLOT.feather}px)`,
        }} />
      )}
    </AbsoluteFill>
  </AbsoluteFill>
);
