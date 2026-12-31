import {z} from 'zod';
import type {SceneProps} from '../schema';
const item = z.object({label:z.string(),value:z.number().nonnegative()});
export const Compare = ({props,progress}:SceneProps) => {
  const {left,right} = z.object({left:item,right:item}).parse(props);
  const max = Math.max(left.value,right.value) || 1;
  return <div style={{display:'flex', alignItems:'end',height:'100%',justifyContent:'space-evenly'}}>
    {[left,right].map(({label,value},i)=><div key={i} style={{display:'flex',flexDirection:'column',
      justifyContent:'end',height:'100%',textAlign:'center',maxWidth:'45%'}}>
      <span>{Math.round(value*progress)}</span>
      <div style={{background:'currentColor',height:(100*value/max*progress)+'%',flexShrink:1}}/>
      <span>{label}</span>
    </div>)}
  </div>;
};
