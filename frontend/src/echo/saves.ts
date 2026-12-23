import {create,type World} from './world'
import {blank} from './awareness'
import {defaults} from './genome'

export function restore(raw:World):World {
 if(!raw||raw.height?.length!==1024||raw.zones?.length!==5||!Array.isArray(raw.life))throw Error('Invalid save')
 if(raw.far){
  for(const c of raw.citizens){
   c.history??=[0,...raw.first.slice(1,c.level+1)]
   c.questions??=0
   c.source??=Math.max(0,raw.tree.findIndex(b=>b.k===10))
  }
  return raw
 }
 const w=Object.assign(create(raw.seed),raw)
 for(const a of w.life){
  a.g=Object.assign({...defaults},a.g)
  a.mind=blank()
 }
 const origins=new Map(w.life.map(a=>[a.line,a.p]))
 for(const [i,b] of w.tree.entries()){
  b.g=Object.assign({...defaults},b.g)
  b.origin=origins.get(i)??0
 }
 for(const z of w.zones)z.dust=0
 if(w.stage>=11)w.stats.peak=1
 if(w.stage>=13){
  const members=w.life.filter(a=>a.k===10)
  if(members.length)for(let id=0;id<24;id++){
   const a=members[id%members.length]
   w.citizens.push({...blank(),id,source:a.line,p:a.p,cognition:a.g.mind,social:a.g.social,history:[w.t],questions:0})
  }
 }
 return w
}
export async function checkpoint(world?:World,slot="manual"){
 const db=await new Promise<IDBDatabase>((resolve,reject)=>{
  const open=indexedDB.open('second-earth-checkpoint',1)
  open.onupgradeneeded=()=>open.result.createObjectStore('snapshot')
  open.onsuccess=()=>resolve(open.result)
  open.onerror=()=>reject(open.error)
 })
 try{
  return await new Promise<World|undefined>((resolve,reject)=>{
   const tx=db.transaction('snapshot',world?'readwrite':'readonly')
   const store=tx.objectStore('snapshot')
   const req=world?store.put(world,slot):store.get(slot)
   tx.oncomplete=()=>resolve(world?undefined:req.result)
   tx.onabort=()=>reject(tx.error)
  })
 }finally{db.close()}
}
