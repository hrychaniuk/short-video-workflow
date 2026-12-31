import React from 'react';
import {Img, staticFile} from 'remotion';
import {z} from 'zod';
import type {SceneProps} from '../schema';

const point = z.tuple([z.number(),z.number()]);
const position = z.object({x:z.number(), y:z.number()});
export const Label = ({props}: SceneProps) => {
  const {x,y,text} = position.extend({text:z.string()}).parse(props);
  return <div style={{position:'absolute',left:x,top:y}}>{text}</div>;
};
export const Counter = (p: SceneProps) => {
  const {from,to} = z.object({from:z.number(),to:z.number()}).parse(p.props);
  return <Label {...p} props={{...p.props,text:String(Math.round(from+(to-from)*p.progress))}}/>;
};
export const Arrow = ({props,progress}: SceneProps) => {
  const {from:[x,y],to:[a,b]} = z.object({from:point,to:point}).parse(props);
  return <div style={{position:'absolute',left:x,top:y, width:Math.hypot(a-x,b-y)*progress,
    transformOrigin:'left', transform:'rotate('+Math.atan2(b-y,a-x)+'rad)',borderTop:'0.08em solid'}}>
    <div style={{position:'absolute',right:0,transform:'translateY(-55%) rotate(45deg)',
      borderTop:'0.08em solid',borderRight:'0.08em solid',width:'0.4em',height:'0.4em'}}/>
  </div>;
};
export const LineChart = ({props,progress}: SceneProps) => {
  const {points} = z.object({points:z.array(point).min(2)}).parse(props);
  return <svg width="100%" height="100%" style={{position:'absolute'}}>
    <polyline fill="none" stroke="currentColor" strokeWidth="0.08em" pathLength={1}
      strokeDasharray="1" strokeDashoffset={1-progress} points={points.map(p=>p.join(',')).join(' ')}/>
  </svg>;
};
export const LayerRig = ({shot,props,progress}: SceneProps) => {
  const transforms = z.record(z.string(),z.object({
    move:point.optional(), rotate:z.number().optional(),
  })).parse(props.transforms ?? {});
  return <>{shot.layers.map(({src,id,anchor:[x,y],pivot:[px,py]})=>{
    const {move:[dx,dy]=[0,0],rotate=0} = transforms[id] ?? {};
    return <Img key={id} src={staticFile(src)} style={{position:'absolute',
      left:x-px+dx*progress,top:y-py+dy*progress,transformOrigin:px+'px '+py+'px',
      transform:'rotate('+rotate*progress+'deg)'}}/>;
  })}</>;
};
