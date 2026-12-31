import React, {useEffect,useState} from 'react';
import {AbsoluteFill,Composition,Sequence,staticFile,useCurrentFrame,useDelayRender,registerRoot} from 'remotion';
import {Audio} from '@remotion/media';
import {timelineSchema,type SceneProps,type Timeline,type Shot} from './schema';
import {ClipPlayer,StillMotion,Texture,Caption} from './components/Media';
import {Label,Arrow,LineChart,Counter,LayerRig} from './components/Graphics';
import {Compare} from './components/Compare';

type Scenes = Record<string,React.ComponentType<SceneProps>>;
function Font({timeline}:{timeline:Timeline}) {
  const {delayRender,continueRender,cancelRender} = useDelayRender();
  const [handle] = useState(()=>delayRender('Load episode font'));
  const t = timeline.style.typography;
  useEffect(()=>{
    const face = new FontFace(t.family,'url('+staticFile(t.file)+')',{weight:String(t.weight)});
    face.load().then(font=>{document.fonts.add(font);continueRender(handle)}).catch(cancelRender);
  },[t,handle,cancelRender,continueRender]);
  return null;
}

function Graphic({timeline,shot,scene,props,scenes,frames}:{
  timeline:Timeline;shot:Shot;scene:string;props:SceneProps['props'];scenes:Scenes;frames:number;
}){
  const progress = useCurrentFrame()/Math.max(1,frames-1);
  const Component = scenes[scene];
  if (!Component) throw Error('Unknown scene '+scene);
  const {safe,width,height}=timeline;
  return <div style={{position:'absolute',top:safe.top*height,width:width*(1-safe.right),
    height:height*(1-safe.top-safe.bottom)}}>
    <Component timeline={timeline} shot={shot} props={props} progress={progress}/>
  </div>;
}

function Segment({timeline,shot,scenes}:{timeline:Timeline;shot:Shot;scenes:Scenes}){
  const frame = useCurrentFrame();
  const progress = frame/Math.max(1,shot.frames-1);
  const enter = Math.min(1, frame/Math.max(1,Math.min(shot.frames/3,timeline.fps/3)));
  const shared={timeline,shot,scenes};
  const t=timeline.style.typography;
  return <AbsoluteFill style={{overflow:'hidden'}}>
    <AbsoluteFill style={{opacity:shot.transition==='fade'?enter:1,transformOrigin:'left',
      transform:shot.transition==='page-flip'?'perspective('+timeline.width+'px) rotateY('+((1-enter)*90)+'deg)':undefined}}>
      {shot.kind==='graphic'? <Graphic {...shared} scene={shot.scene!} props={shot.props} frames={shot.frames}/> :
       shot.kind==='still'? <StillMotion timeline={timeline} shot={shot} progress={progress}/> :
       <ClipPlayer shot={shot} audio={timeline.clipAudio}/>}
    </AbsoluteFill>
    {shot.placeholder && <div style={{position:'absolute',top:timeline.safe.top*timeline.height,
      right:timeline.safe.right*timeline.width,background:t.foreground,color:t.background}}>{shot.placeholder}</div>}
    {shot.overlays.map((o,i)=><Sequence key={i} from={o.start} durationInFrames={o.frames}>
      <Graphic {...shared} scene={o.scene} props={o.props} frames={o.frames}/>
    </Sequence>)}
    {shot.captions.map(c=><Sequence key={c.start} from={c.start} durationInFrames={c.frames}>
      <Caption lines={c.lines} timeline={timeline}/>
    </Sequence>)}
  </AbsoluteFill>;
}

export const registerEpisode=(input:unknown, custom:Scenes)=>{
  const scenes:Scenes={Label,Arrow,LineChart,Counter,LayerRig,Compare,...custom};
  const Episode = (timeline:Timeline)=>{
    const t=timeline.style.typography;
    return <AbsoluteFill style={{background:t.background,color:t.foreground,fontFamily:t.family,
        fontWeight:t.weight,fontSize:t.size_px*timeline.width/t.canvas[0]}}>
      <Font timeline={timeline}/>
      <Texture style={timeline.style}/>
      {timeline.shots.map(shot=><Sequence key={shot.id} name={shot.id} from={shot.start} durationInFrames={shot.frames}>
        <Segment timeline={timeline} shot={shot} scenes={scenes}/>
      </Sequence>)}
      {timeline.audio.map(a=><Sequence key={a.src} from={a.start} durationInFrames={a.frames}>
        <Audio src={staticFile(a.src)} loop={a.under!==undefined} volume={f=>
          a.under!==undefined && timeline.audio.some(v=>v.voice && f+a.start>=v.start && f+a.start<v.start+v.frames)
          ? a.under : a.volume}/>
      </Sequence>)}
    </AbsoluteFill>;
  };
  registerRoot(()=> <Composition id="Episode" component={Episode} defaultProps={timelineSchema.parse(input)}
    calculateMetadata={({props})=>{
      const t=timelineSchema.parse(props);
      return {props:t,width:t.width,height:t.height,fps:t.fps,durationInFrames:t.frames};
    }}/>);
};
