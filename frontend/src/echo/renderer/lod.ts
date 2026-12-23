import {type World,type Life,land,plant,weather,region} from '../world'
import {bounds,traits,type Gene} from '../genome'
export type Cohort={sample:Life,count:number,spread:number,food:number,capacity:number}
const keys=[...traits,'size','mind','water','heat'] as const
export function populationSize(w:World,k=-1){
 let n=k<0?w.life.length:0
 if(k>=0)for(const a of w.life)if(a.k===k)n++
 for(const c of w.far)if(k<0||c.sample.k===k)n+=c.count
 return n
}
function noise(w:World){
 w.lodRandom=(Math.imul(w.lodRandom,1664525)+1013904223)>>>0
 return w.lodRandom/4294967296
}
export function focusArea(w:World,x:number,z:number,radius:number,tag=0){

 // A common chunk decision prevents agents oscillating across a cohort boundary.
 const close=(a:Life)=>a.id===tag||Math.hypot(((a.p%32>>3)*8+3.5)-15.5-x,((a.p>>8)*8+3.5)-15.5-z)<=radius
 const live:Life[]=[],far:Cohort[]=[],bins=new Map<string,Cohort>()
 const key=(a:Life)=>a.line+':'+(a.p%32>>3)+':'+(a.p>>8)
 for(const c of w.far){
  const a=c.sample
  if(!close(a)){far.push(c);bins.set(key(a),c);continue}
  for(let i=0;i<c.count;i++){
   const g={...a.g}
   for(const k of keys)g[k]=bounds(g[k]+(noise(w)-.5)*c.spread*3.46)
   const q=(a.p&~231)+Math.floor(noise(w)*8)+32*Math.floor(noise(w)*8)
   live.push({...a,id:i?++w.serial:a.id,g,mind:{...a.mind},p:(w.height[q]>0)===land(a.k)?q:a.p,energy:c.food})
  }
 }
 for(const a of w.life){
  if(close(a)){live.push(a);continue}
  const bin=key(a)
  let c=bins.get(bin)
  if(!c){
   c={sample:{...a,g:{...a.g},mind:{...a.mind}},count:1,spread:.015,food:a.energy,capacity:3}
   bins.set(bin,c);far.push(c);continue
  }
  const n=++c.count
  let variance=0
  for(const k of keys){
   const d=a.g[k]-c.sample.g[k]
   c.sample.g[k]+=d/n
   variance+=d*d
  }
  c.spread=Math.sqrt((c.spread**2+variance/(n*keys.length))*(n-1)/n)
  c.food+=(a.energy-c.food)/n
  c.sample.mind.score+=(a.mind.score-c.sample.mind.score)/n
  c.capacity=Math.min(42,c.capacity+3)
 }
 w.life=live;w.far=far
}
export function evolveFar(w:World){
 if(!w.far.length)return
 const lost:number[]=[]
 const totals=new Uint32Array(12)
 for(const c of w.far)totals[c.sample.k]+=c.count
 for(const a of w.life)totals[a.k]++
 const light=w.zones[0].dust
 if(w.stage===23&&!w.life.length)w.oxygen=bounds(w.oxygen+.00012*totals[1]*(1-light)-.0002)
 for(const c of w.far){
  const a=c.sample,g=a.g
  const env=weather(w,a.p)
  const fit=1-Math.abs(g.heat-env.heat)*.55-Math.abs(g.water-env.water)*.25
  const resource=env.food*fit*(1-env.dust*(plant(a.k)?.98:.7))
  c.food=Math.min(6,Math.max(0,c.food+.23*resource-.11-env.dust*g.size**3*(1+g.metabolism)))
  const k=traits[Math.floor(noise(w)*traits.length)]
  g[k]=bounds(g[k]+(noise(w)-.5)*.012)
  g.heat+=.001*(env.heat-g.heat)
  g.water+=.001*(env.water-g.water)
  const limit=plant(a.k)?530:a.k===10?410:305
  const capacity=c.capacity*resource*(a.k===11&&w.policy==='Farms'?1.5:1)
  if(c.food<.1||env.dust*g.size**3>.19)c.count-=Math.ceil(c.count*.18)
  else if(totals[a.k]>limit&&noise(w)<.1){c.count--;totals[a.k]--}
  else if(c.count<capacity&&totals[a.k]<limit&&noise(w)<.12){c.count++;totals[a.k]++}
  else if(c.count>Math.max(1,capacity+1)&&noise(w)<.12)c.count--
  a.energy=c.food
  if(w.stage<23){
   a.age++
   // Selection on the mean of a dispersed group under shifting niches.
   if(w.oxygen>.25&&a.k<4)g.aerobic=bounds(g.aerobic+.003)
   if(a.k===1&&w.oxygen>.25)g.organelles=bounds(g.organelles+.002)
   if(a.k===2)g.cells=bounds(g.cells+.003)
   if(a.k===4&&totals[5]>totals[6])g.landMotion=bounds(g.landMotion+.005)
   if(a.k===10)g.mind=bounds(g.mind+.002*g.social)
   if(w.stage===9&&(a.k===4||a.k===6)&&totals[7]>8){
    g.size=bounds(g.size+resource*.006)
    g.metabolism=bounds(g.metabolism+resource*.003)
   }
   if(env.dust*(.3+g.metabolism)*g.size**3>.1)c.count-=Math.ceil(c.count*.38)
  }
  if(a.k===10&&w.stage>=13){
   const m=a.mind
   m.score=bounds(m.score+.0004+g.mind*.001+w.pulses[region(a.p)]*.01)
   m.level=m.score>=.75?3:m.score>=.36?2:m.score>=.12?1:0
  }
  if(c.count<=0)lost.push(a.line)
 }
 if(lost.length){
  w.far=w.far.filter(c=>c.count>0)
  const active=new Set([...w.life.map(a=>a.line),...w.far.map(c=>c.sample.line)])
  for(const line of lost)if(!active.has(line))w.tree[line].extinct=w.t
 }
}
