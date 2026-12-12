import { Composition } from 'remotion';
import { Corp } from './Corp';
import { Frontier } from './Frontier';
import { NightDesk } from './NightDesk';
import { Space } from './Space';
import { Strip } from './Strip';
import { LOOP } from './layout';

// 1920x480 landscape, 24 fps to match MiniMax H3 and the TURZX stock videos.
// Each scene has a clean render (goes to TURZX) and a Preview with sample data on top.
const SCENES = [['Dusk', Strip], ['Corp', Corp], ['Space', Space]] as const;

export const Root = () => (
  <>
    {SCENES.map(([id, C]) => (
      <>
        <Composition key={id} id={id} component={C} width={1920} height={480} fps={24} durationInFrames={LOOP} defaultProps={{ mock: false }} />
        <Composition key={id + 'P'} id={`${id}Preview`} component={C} width={1920} height={480} fps={24} durationInFrames={LOOP} defaultProps={{ mock: true }} />
      </>
    ))}
    <Composition id="Frontier" component={Frontier} width={1920} height={480} fps={24} durationInFrames={LOOP} defaultProps={{ clip: 'h3/frontier-s1011-graded.mp4' }} />
    <Composition id="NightDesk" component={NightDesk} width={1920} height={480} fps={24} durationInFrames={LOOP} defaultProps={{ clip: 'h3/nightdesk-s1011-graded.mp4' }} />
    {/* action clips: played once by the panel daemon, then back to the idle loop */}
    {['wave3', 'point', 'think', 'hair', 'yawn'].map((name) => (
      <Composition key={name} id={`Corp${name[0].toUpperCase()}${name.slice(1).replace('3', '')}`} component={Corp}
        width={1920} height={480} fps={24} durationInFrames={123}
        defaultProps={{ mock: false, clip: `h3/corp-${name}-graded.mp4` }} />
    ))}
  </>
);
