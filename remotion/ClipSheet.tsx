import {AbsoluteFill,Freeze,OffthreadVideo,staticFile} from 'remotion';

export const ClipSheet = ({src,frames}:{src:string;frames:number}) =>
  <AbsoluteFill style={{display:'grid',gridTemplateColumns:'repeat(3,1fr)',gridTemplateRows:'repeat(2,1fr)'}}>
    {Array.from({length:6},(_,i)=><Freeze key={i} frame={Math.round((frames-1)*i/5)}>
      <OffthreadVideo muted src={staticFile(src)} style={{width:'100%',height:'100%',objectFit:'contain'}}/>
    </Freeze>)}
  </AbsoluteFill>;
