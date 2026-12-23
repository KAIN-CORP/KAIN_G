import type {Life,World} from '../world'
import type {Gene} from '../genome'

// A niche admits offspring only if its resources support the inherited phenotype.
export function niches(w:World,g:Life[][]){
 const landFood=g[5].length+g[7].length
 const vacant=landFood/(1+g[6].length)
 const stable=g[3].filter(a=>a.age>=3).length>=6
 const source=g[1].length+g[2].length+g[3].length
 const abundance=Math.min(1,landFood/70,source/52)*w.zones[0].food
 const predators=(g[4].filter(a=>a.g.meat).length+g[6].filter(a=>a.g.meat).length)/150
 const room=abundance-predators
 const oxygen=w.oxygen
 const forms=new Set(g[4].map(a=>a.g.legs+':'+a.g.bilateral+':'+a.g.meat))
 return {stable,room,forms:forms.size,vacant,
  classify(k:number,x:Gene){
   if(k===0&&x.photosynthesis>.085)return 1
   if(k===1&&oxygen>.25&&x.aerobic>.085&&x.organelles>.095)return 2
   if(k===2&&x.cells>.14&&x.organelles>.08)return 3
   if(k===3&&stable&&x.cells>.15)return 4
   if(k===1&&forms.size>=4&&x.water>.32&&x.dispersal>.16)return 5
   if(k===4&&g[6].length<48&&vacant>.3&&x.landMotion>.15)return 6
   if(k===5&&g[6].length>5&&x.depth>.52&&x.growth>.42)return 7
   if((k===8||k===9)&&x.size<.7)return k===8?4:6
   if(w.stats.peak===0&&w.stage<=10&&(k===4||k===6)&&g[7].length>8&&room>.23&&x.size>.72&&x.metabolism>.3)return k===4?8:9
   if(w.stats.peak>.5&&w.zones[0].dust<.2&&g[9].length<=w.stats.large*.05&&k===6&&x.generalist>.32&&x.size<.59)return 10
   return k
  }}
}
export function observed(w:World,g:Life[][]){
 const n=niches(w,g)
 return [
  g[0].length>0,g[1].length>0,w.oxygen>.25,g[2].length>0,g[3].length>0,
  n.forms>=4,g[5].length>0,g[6].length>0,g[7].length>=9,
  g[8].length>=8&&g[9].length>=8
 ][w.stage]
}
