import { AbsoluteFill, Img, staticFile } from 'remotion';
import { H3Clip } from './common';

const SLOT = { x: 986, w: 864, feather: 36, side: 'right' } as const;
const ART_MASK = `linear-gradient(90deg, transparent 974px, transparent 986px,
  #0000000a 1000px, #00000024 1030px, #0000005c 1070px, #00000085 1100px,
  #000000c7 1140px, #000000f5 1180px, black 1210px)`;

export const NightDesk = ({ clip = '' }: { clip?: string }) => (
  <AbsoluteFill style={{ background: 'linear-gradient(#171216, #140f13 428px)', overflow: 'hidden' }}>
    <AbsoluteFill style={{ maskImage: ART_MASK, WebkitMaskImage: ART_MASK }}>
      <Img src={staticFile('bg-nightdesk.png')} style={{ position: 'absolute', left: SLOT.x, top: 0 }} />
      {clip ? (
        <H3Clip src={clip} {...SLOT} />
      ) : (
        <Img src={staticFile('key-nightdesk.png')} style={{
          position: 'absolute', left: SLOT.x, top: 0, width: SLOT.w, height: 480,
          maskImage: `linear-gradient(270deg, transparent, black ${SLOT.feather}px)`,
        }} />
      )}
    </AbsoluteFill>
  </AbsoluteFill>
);
