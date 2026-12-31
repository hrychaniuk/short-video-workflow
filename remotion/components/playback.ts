export const reverseFrame = (span:{first:number;last:number;rate:number}, frame:number) =>
  Math.max(span.first, span.last - Math.floor(frame * span.rate));
