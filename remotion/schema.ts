import {z} from 'zod';

const frame = z.number().int().nonnegative();
const count = z.number().int().positive();
const point = z.tuple([z.number(), z.number()]);
const props = z.record(z.string(), z.unknown());
const timing = {start: frame, frames: count};
const span = z.object({...timing, first: frame, last: frame, rate: z.number().positive(), reverse: z.boolean()});
const layer = z.object({id: z.string(), src: z.string(), anchor: point, pivot: point});
const look = z.object({
  box: z.tuple([z.number(),z.number(),z.number().positive(),z.number().positive()]),
  rows: z.array(z.object({text: z.string(), size: z.number().positive(), height: z.number().positive(),
    strong: z.boolean(), family: z.string(), weight: count})).min(1),
  color: z.string(), accent: z.string(), tilt: z.number().default(0),
  align: z.enum(['left','center']), outline: z.string().optional(),
  frame: z.object({fill: z.string(), radius_px: z.number().nonnegative(), pad_px: point, border: z.string().optional(),
    border_px: z.number().nonnegative().default(0), inset_px: z.number().nonnegative().default(0),
    shadow: z.string().optional(), shadow_px: z.number().nonnegative().default(0),
    rough_px: z.number().nonnegative().default(0), grain: z.number().min(0).max(1).default(0)}).optional(),
});
const shot = z.object({
  ...timing, id: z.string(), kind: z.enum(['still','graphic','clip']),
  src: z.string().optional(), placeholder: z.string().optional(), scene: z.string().optional(),
  props, layers: z.array(layer), motion: z.object({kind: z.enum(['zoom','push','pan','drift']),
    amount: z.number().nonnegative().optional(), direction: z.enum(['left','right']).optional()}),
  transition: z.enum(['cut','fade','page-flip']),
  captions: z.array(z.object({...timing, lines: z.array(z.string()), look: look.optional()})),
  overlays: z.array(z.object({...timing, scene: z.string(), props})), playback: z.array(span),
});
export const timelineSchema = z.object({
  fps: count, width: count, height: count, frames: count, target: z.enum(['draft','final']),
  safe: z.object({top: z.number(), bottom: z.number(), right: z.number()}),
  style: z.object({texture: z.string().optional(),
    fonts: z.array(z.object({family: z.string(), weight: count, file: z.string()})).default([]), typography: z.object({
    family: z.string(), file: z.string(), weight: count, size_px: count, foreground: z.string(),
    background: z.string(), canvas: point, box_px: z.tuple([frame, frame, count, count]),
  })}),
  shots: z.array(shot).nonempty(), clipAudio: z.boolean(),
  audio: z.array(z.object({...timing, src: z.string(), volume: z.number().nonnegative(),
    under: z.number().nonnegative().optional(), voice: z.boolean()})),
}).superRefine((data, ctx) => {
  let cursor = 0;
  for (const s of data.shots) {
    if (s.start !== cursor || (s.kind === 'graphic' ? !s.scene : !s.src) ||
        (data.target === 'final' && s.placeholder) ||
        (s.kind === 'clip' && s.playback.reduce((n,p) => n+p.frames,0) !== s.frames)) {
      ctx.addIssue({code: 'custom', message: 'Invalid shot ' + s.id});
    }
    cursor += s.frames;
  }
  if (cursor !== data.frames) ctx.addIssue({code:'custom', message:'Duration mismatch'});
});
export type Timeline = z.infer<typeof timelineSchema>;
export type Shot = Timeline['shots'][number];
export type SceneProps = {timeline: Timeline; shot: Shot; props: Record<string,unknown>; progress: number};
