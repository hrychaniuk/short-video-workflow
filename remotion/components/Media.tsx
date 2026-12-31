import {AbsoluteFill, Freeze, Img, OffthreadVideo, Sequence, staticFile, useCurrentFrame} from 'remotion';
import type {Shot,Timeline} from '../schema';
import {reverseFrame} from './playback';

export const Texture = ({style}:{style:Timeline['style']}) => style.texture ?
  <AbsoluteFill style={{backgroundImage:'url('+staticFile(style.texture)+')'}}/> : null;

export const Caption = ({lines,timeline}:{lines:string[];timeline:Timeline})=>{
  const t = timeline.style.typography;
  const scale = timeline.width/t.canvas[0];
  const [left,top,width,height] = t.box_px.map(v=>v*scale);
  return <div style={{position:'absolute',left,top,width,height,display:'grid',placeItems:'center',
    background:t.background, color:t.foreground, whiteSpace:'pre',textAlign:'center'}}>
    {lines.join('\n')}
  </div>;
};
export const StillMotion = ({shot,progress,timeline}:{shot:Shot;progress:number;timeline:Timeline})=>{
  const {kind,amount=timeline.safe.right/2,direction} = shot.motion;
  const pan = kind==='pan'||kind==='drift';
  const dx = (direction==='left'?-1:1)*amount*(progress-0.5)*timeline.width;
  return <Img src={staticFile(shot.src!)} style={{width:'100%',height:'100%',objectFit:'cover',
    transform:pan?'translateX('+dx+'px) scale('+(1+amount)+')':'scale('+(1+amount*progress)+')'}}/>;
};
const Reverse = ({src,span}:{src:string;span:Shot['playback'][number]})=>{
  const frame = useCurrentFrame();
  return <Freeze frame={reverseFrame(span,frame)}>
    <OffthreadVideo src={src} muted style={{width:'100%',height:'100%',objectFit:'cover'}}/>
  </Freeze>;
};
export const ClipPlayer = ({shot,audio}:{shot:Shot;audio:boolean})=>{
  const src = staticFile(shot.src!);
  return <>{shot.playback.map(span=><Sequence key={span.start} from={span.start} durationInFrames={span.frames}>
    {span.reverse ? <Reverse span={span} src={src}/> :
      <OffthreadVideo src={src} trimBefore={span.first} playbackRate={span.rate} muted={!audio}
        style={{width:'100%',height:'100%',objectFit:'cover'}}/>}
  </Sequence>)}</>;
};
