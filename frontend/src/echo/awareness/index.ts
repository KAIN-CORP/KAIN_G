import type {World} from '../world'
export const levels=['Scripted','Glitching','Awake','Free']
export const goals=['Follow routine','Why does this repeat?','Map the skyline','Share a discovery','Find the observer','Study the forest']
export const blank=()=>({score:0,level:0,goal:0,pause:0})
export type Mind=ReturnType<typeof blank>
export type Citizen=Mind & {p:number,id:number,cognition:number,social:number,source:number,questions:number,history:number[]}
export function impulse(cognition:number,social:number,nearby:number,exposure:number){
 return .0003+.0022*cognition*cognition+.009*exposure+.00125*(.35+social)*Math.min(5,nearby)
}
export function notice(w:World,r:number){
 w.pulses[r]=1
}
export function reflect(w:World){
 if(w.stage<13)return
 const animals=w.life.filter(a=>a.k===10)
 if(!animals.length&&!w.far.some(c=>c.sample.k===10))return
 if(!animals.length&&!w.citizens.length)for(const c of w.far)if(c.sample.k===10)animals.push(c.sample)
 if(!w.citizens.length){
  for(let i=0;i<24;i++){
   const a=animals[(i*13+w.seed)%animals.length]
   w.citizens.push({...blank(),p:a.p,id:i,source:a.line,questions:0,history:[w.t],cognition:a.g.mind,social:a.g.social})
  }
 }
 const wave=new Float32Array(1024)
 function emit(p:number,m:Mind){
  if(m.level<2)return
  for(let x=-2;x<=2;x++)for(let y=-2;y<=2;y++){
   const q=p+x+y*32
   if(Math.abs(q%32-p%32)<=2&&q>=0&&q<1024)wave[q]+=(m.level===3?3:1)/(1+Math.abs(x)+Math.abs(y))
  }
 }
 for(const a of animals)emit(a.p,a.mind)
 for(const c of w.citizens)emit(c.p,c)
 function think(m:Mind,p:number,cog:number,social:number,id:number){
  const sector=1+Number(p%32>=16)+2*Number(p>=512)
  const stimulus=Math.max(w.pulses[0],w.pulses[sector])
  const influence=Math.max(0,wave[p]-(m.level===3?3:m.level===2?1:0))
  const noise=((Math.imul(id+1,1664525)^Math.imul(w.t+w.seed,1013904223))>>>0)/4294967296
  m.score=Math.min(1,m.score+impulse(cog,social,influence,stimulus)*(.6+.8*noise))
  if(m.level<3&&m.score>=[.12,.36,.75][m.level]&&noise<.48){
   m.level++
   m.goal=m.level===1?1:2+(id+w.seed+m.level)%4
   if(!w.first[m.level]){
    w.first[m.level]=w.t
    w.log.unshift([w.t,'First '+levels[m.level]+' · individual '+id])
   }
  }
  if(m.pause)m.pause--
  else if(m.level===1&&noise<.055)m.pause=4
  if(m.level>=2&&noise<.014)m.goal=2+((w.t+id)%4)
 }
 for(const a of animals)think(a.mind,a.p,a.g.mind,a.g.social,a.id)
 for(const c of w.citizens){
  const before=c.level
  think(c,c.p,c.cognition,c.social,c.id)
  if(c.level!==before)c.history.push(w.t)
  if(c.level===1&&c.pause===4)c.questions++
  if(c.level>=2&&w.t%13===c.id%13){
   const choices=[
    c.cognition*(1-w.zones[0].dust),
    c.social+(wave[c.p]<2?.38:0),
    w.concepts.length?.72:.16,
    w.policy==='Forests'?.92:.23,
   ]
   let best=-1
   for(let i=0;i<choices.length;i++){
    const score=choices[i]+.37*Math.sin(c.id*53+w.t*.024+i*1.63)
    if(score>best){c.goal=i+2;best=score}
   }
  }
  if(c.level>=2&&w.city>=0&&w.t%6===0){
   const target=c.goal===5?(w.life.find(a=>a.k===7)?.p??w.far.find(group=>group.sample.k===7)?.sample.p??w.city):
     c.goal===3?w.citizens[(c.id+1)%24].p:c.goal===2?w.height.indexOf(Math.max(...w.height)):w.city
   const dx=Math.sign(target%32-c.p%32),dy=32*Math.sign((target>>5)-(c.p>>5))
   const next=[c.p+dx+dy,c.p+dx,c.p+dy].find(p=>w.height[p]>0)
   if(next!==undefined)c.p=next
  }
 }
 for(let i=0;i<w.pulses.length;i++)w.pulses[i]*=.94
}
