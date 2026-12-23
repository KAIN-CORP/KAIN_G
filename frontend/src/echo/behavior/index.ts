import type {Life} from '../world'
export function utility(a:Life,cell:Life[],edible:(b:Life)=>boolean){
 const g=a.g
 let food=0,threat=0,kin=0
 for(const b of cell){
  if(edible(b))food++
  if(b.g.meat&&b.g.size>g.size&&b.k!==a.k)threat++
  if(b.k===a.k&&b!==a)kin++
 }
 const urge=g.mind>.35?Math.tanh(g.seek*food-g.flee*threat+g.flock*g.social*Math.min(kin,2)) : Number(food>0)-threat
 return urge-.08*cell.length
}
