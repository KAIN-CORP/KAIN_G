export type Base={heat:number,water:number,size:number,mind:number,legs:number,branches:number,meat:boolean,bilateral:boolean}
export const bounds=(x:number)=>Math.max(0,Math.min(1,x))
export const defaults={
 metabolism:.24,social:.35,lifespan:.6,angle:.45,depth:.5,growth:.6,dispersal:.2,light:.55,
 scale:.58,density:.6,length:.5,landMotion:0,aerobic:0,organelles:0,cells:0,
 photosynthesis:0,generalist:.6,seek:.62,flee:.7,flock:.3
}
export type Gene=Base & typeof defaults
export const traits=Object.keys(defaults) as (keyof typeof defaults)[]
export function inherit(parent:Gene|undefined,base:Base,rng:()=>number,rate=.052):Gene{
 const g={...defaults,...parent,...base}
 for(const key of traits)g[key]=bounds(g[key]+(rng()-.5)*rate*2)
 return g
}
export function distance(a:Gene,b:Gene,p:number,q:number){
 let d=Math.abs(a.size-b.size)+Math.abs(a.mind-b.mind)+Math.abs(a.water-b.water)+Math.abs(a.heat-b.heat)
 for(const k of traits)d+=.18*Math.abs(a[k]-b[k])
 return (d+.035*Math.abs(a.legs-b.legs)+.16*Number(a.meat!==b.meat))*(1+Math.hypot(p%32-q%32,(p>>5)-(q>>5))/60)
}
