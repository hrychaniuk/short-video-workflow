import React, {useEffect,useState} from 'react';
import {AbsoluteFill,Composition,Freeze,Sequence,staticFile,useCurrentFrame,useDelayRender} from 'remotion';
import {Audio} from '@remotion/media';
import {timelineSchema,type SceneProps,type Timeline,type Shot} from './schema';
import {ClipPlayer,StillMotion,Texture,Caption} from './components/Media';
import {Label,Arrow,LineChart,Counter,LayerRig} from './components/Graphics';
import {Compare} from './components/Compare';

type Scenes = Record<string,React.ComponentType<SceneProps>>;
function Font({timeline}:{timeline:Timeline}) {
  const {delayRender,continueRender,cancelRender} = useDelayRender();
  const [handle] = useState(()=>delayRender('Load episode font'));
  const {typography,fonts} = timeline.style;
  useEffect(()=>{
    Promise.all([typography,...fonts].map(t=>
      new FontFace(t.family,'url('+staticFile(t.file)+')',{weight:String(t.weight)}).load()
        .then(font=>{document.fonts.add(font)})))
      .then(()=>continueRender(handle)).catch(cancelRender);
  },[typography,fonts,handle,cancelRender,continueRender]);
  return null;
}

function Graphic({timeline,shot,scene,props,scenes,frames}:{
  timeline:Timeline;shot:Shot;scene:string;props:SceneProps['props'];scenes:Scenes;frames:number;
}){
  const frame = useCurrentFrame();
  const Component = scenes[scene];
  if (!Component) throw Error('Unknown scene '+scene);
  const hold = Component===Compare || Component===Counter || Component===LineChart || Component===Arrow;
  const progress = Math.min(1, frame/Math.max(1,(frames-1)*(hold ? 0.6 : 1)));
  const {safe,width,height}=timeline;
  const t=timeline.style.typography;
  const top=safe.top*height;
  const safeBottom=height*(1-safe.bottom);
  // Reserve the caption area even between cues, in the same scale as Caption.
  const captionLimit=(t.box_px[1]-t.size_px/2)*width/t.canvas[0];
  const bottom=shot.captions.length ? Math.min(safeBottom,captionLimit) : safeBottom;
  return <div style={{position:'absolute',top,width:width*(1-safe.right),
    height:Math.max(0,bottom-top),overflow:shot.captions.length?'hidden':undefined}}>
    <Component timeline={timeline} shot={shot} props={props} progress={progress}/>
  </div>;
}

type SegmentProps = {timeline:Timeline;shot:Shot;scenes:Scenes};
function Segment({timeline,shot,scenes}:SegmentProps){
  const frame = useCurrentFrame();
  const progress = frame/Math.max(1,shot.frames-1);
  const shared={timeline,shot,scenes};
  const t=timeline.style.typography;
  return <AbsoluteFill style={{overflow:'hidden',background:t.background}}>
    <Texture style={timeline.style}/>
      {shot.kind==='graphic'? <Graphic {...shared} scene={shot.scene!} props={shot.props} frames={shot.frames}/> :
       shot.kind==='still'? <StillMotion timeline={timeline} shot={shot} progress={progress}/> :
       <ClipPlayer shot={shot} audio={timeline.clipAudio}/>}
    {shot.placeholder && <div style={{position:'absolute',top:timeline.safe.top*timeline.height,
      right:timeline.safe.right*timeline.width,background:t.foreground,color:t.background}}>{shot.placeholder}</div>}
    {shot.overlays.map((o,i)=><Sequence key={i} from={o.start} durationInFrames={o.frames}>
      <Graphic {...shared} scene={o.scene} props={o.props} frames={o.frames}/>
    </Sequence>)}
    {shot.captions.map(c=><Sequence key={c.start} from={c.start} durationInFrames={c.frames}>
      <Caption cue={c} timeline={timeline} opening={shot.start+c.start===0}/>
    </Sequence>)}
  </AbsoluteFill>;
}

function Transition({timeline,shot,scenes,previous}:SegmentProps & {previous?:Shot}){
  const frame = useCurrentFrame();
  const duration = Math.max(1, Math.min(shot.frames/3, timeline.fps/3));
  const progress = Math.min(1,frame/duration);
  const current = <Segment timeline={timeline} shot={shot} scenes={scenes}/>;
  if (!previous || shot.transition==='cut' || progress===1) return current;

  // Reuse only the outgoing picture. Its sound ends at the original cut.
  const last = <Freeze frame={previous.frames-1}>
    <Segment timeline={{...timeline,clipAudio:false}} shot={previous} scenes={scenes}/>
  </Freeze>;
  if (shot.transition==='fade') return <>
    {last}
    <AbsoluteFill style={{opacity:progress}}>{current}</AbsoluteFill>
  </>;
  return <>
    {current}
    <AbsoluteFill style={{transformOrigin:'left center',
      transform:'perspective('+timeline.width+'px) rotateY('+(progress*90)+'deg)'}}>
      {last}
    </AbsoluteFill>
  </>;
}

export const episodeRoot=(input:unknown, custom:Scenes)=>{
  const scenes:Scenes={Label,Arrow,LineChart,Counter,LayerRig,Compare,...custom};
  const Episode = (timeline:Timeline)=>{
    const t=timeline.style.typography;
    return <AbsoluteFill style={{background:t.background,color:t.foreground,fontFamily:t.family,
        fontWeight:t.weight,fontSize:t.size_px*timeline.width/t.canvas[0]}}>
      <Font timeline={timeline}/>
      {timeline.shots.map((shot,i)=><Sequence key={shot.id} name={shot.id} from={shot.start} durationInFrames={shot.frames}>
        <Transition timeline={timeline} shot={shot} previous={timeline.shots[i-1]} scenes={scenes}/>
      </Sequence>)}
      {timeline.audio.map(a=><Sequence key={a.src} from={a.start} durationInFrames={a.frames}>
        <Audio src={staticFile(a.src)} loop={a.under!==undefined} loopVolumeCurveBehavior="extend" volume={f=>
          a.under!==undefined && timeline.audio.some(v=>v.voice && f+a.start>=v.start && f+a.start<v.start+v.frames)
          ? a.under : a.volume}/>
      </Sequence>)}
    </AbsoluteFill>;
  };
  return ()=> <Composition id="Episode" component={Episode} defaultProps={timelineSchema.parse(input)}
    calculateMetadata={({props})=>{
      const t=timelineSchema.parse(props);
      return {props:t,width:t.width,height:t.height,fps:t.fps,durationInFrames:t.frames};
    }}/>;
};
