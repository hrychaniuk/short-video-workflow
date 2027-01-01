import {useId} from 'react';
import {AbsoluteFill, Easing, Freeze, Img, interpolate, OffthreadVideo, Sequence, staticFile, useCurrentFrame} from 'remotion';
import type {Shot,Timeline} from '../schema';
import {reverseFrame} from './playback';

export const Texture = ({style}:{style:Timeline['style']}) => style.texture ?
  <AbsoluteFill style={{backgroundImage:'url('+staticFile(style.texture)+')'}}/> : null;

type Cue = Shot['captions'][number];
const EASE = {easing:Easing.out(Easing.cubic),extrapolateLeft:'clamp',extrapolateRight:'clamp'} as const;

// Draw one look of the theme at the box computed in Python. Only the type and its frame move.
const LookCaption = ({cue,look,timeline,opening}:{cue:Cue;look:NonNullable<Cue['look']>;timeline:Timeline;opening:boolean})=>{
  const frame = useCurrentFrame();
  const id = useId().replace(/[^a-zA-Z0-9]/g,'');
  const scale = timeline.width/timeline.style.typography.canvas[0];
  const beat = timeline.fps/30;
  const [left,top,width,height] = look.box.map(v=>v*scale);
  const card = look.frame;
  const rough = (card?.rough_px ?? 0)*scale;
  const shift = (card?.shadow_px ?? 0)*scale;
  const radius = (card?.radius_px ?? 0)*scale;
  const enter = opening ? 1 : interpolate(frame,[0,5*beat],[0,1],EASE);
  const leave = interpolate(frame,[cue.frames-4*beat,cue.frames-1],[1,0],EASE);
  const fill = {position:'absolute',inset:0,borderRadius:radius} as const;
  return <div style={{position:'absolute',left,top,width,height,opacity:enter*leave,
    transform:'rotate('+look.tilt+'deg) scale('+(1.08-enter*0.08)+')'}}>
    {card && <svg width="0" height="0" style={{position:'absolute'}}>
      <filter id={'edge'+id} x="-5%" y="-10%" width="110%" height="120%">
        <feTurbulence type="fractalNoise" baseFrequency={0.035/scale} numOctaves="3" seed="7"/>
        <feDisplacementMap in="SourceGraphic" scale={rough*2} xChannelSelector="R" yChannelSelector="G"/>
      </filter>
      <filter id={'grain'+id} x="0" y="0" width="100%" height="100%">
        <feTurbulence type="fractalNoise" baseFrequency={0.55/scale} numOctaves="2" seed="11"/>
        <feColorMatrix values="0 0 0 0 0.16  0 0 0 0 0.11  0 0 0 0 0.07  0 0 0 -9 4.3"/>
        <feComposite in2="SourceGraphic" operator="in"/>
      </filter>
    </svg>}
    {card && <div style={{position:'absolute',inset:0,filter:rough?'url(#edge'+id+')':undefined}}>
      {card.shadow && <div style={{...fill,transform:'translate('+shift+'px,'+shift+'px)',background:card.shadow}}/>}
      <div style={{...fill,background:card.fill}}/>
      {card.grain>0 && <div style={{...fill,background:'#000',filter:'url(#grain'+id+')',opacity:card.grain}}/>}
      {card.border && <div style={{...fill,inset:card.inset_px*scale,border:card.border_px*scale+'px solid '+card.border,
        borderRadius:Math.max(0,radius-card.inset_px*scale)}}/>}
    </div>}
    <div style={{position:'absolute',inset:0,display:'flex',flexDirection:'column',justifyContent:'center',
      padding:card?'0 '+card.pad_px[0]*scale+'px':0,textAlign:look.align,whiteSpace:'pre'}}>
      {look.rows.map((row,i)=>{
        const seen = opening ? 1 : interpolate(frame,[(2+i*3)*beat,(8+i*3)*beat],[0,1],EASE);
        const size = row.size*scale;
        return <div key={i} style={{height:row.height*scale,lineHeight:row.height*scale+'px',fontSize:size,
          fontFamily:row.family,fontWeight:row.weight,color:row.strong?look.accent:look.color,opacity:seen,
          transform:'translateY('+(1-seen)*size*0.25+'px)',paintOrder:'stroke fill',strokeLinejoin:'round',
          WebkitTextStroke:look.outline?size*0.12+'px '+look.outline:undefined,
          textShadow:look.outline?'0 0 '+size*0.35+'px '+look.outline:undefined}}>{row.text}</div>;
      })}
    </div>
  </div>;
};
export const Caption = ({cue,timeline,opening}:{cue:Cue;timeline:Timeline;opening:boolean})=>{
  if (cue.look) return <LookCaption cue={cue} look={cue.look} timeline={timeline} opening={opening}/>;
  const t = timeline.style.typography;
  const scale = timeline.width/t.canvas[0];
  const [left,top,width,height] = t.box_px.map(v=>v*scale);
  return <div style={{position:'absolute',left,top,width,height,display:'grid',placeItems:'center',
    background:t.background, color:t.foreground, whiteSpace:'pre',textAlign:'center'}}>
    {cue.lines.join('\n')}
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
