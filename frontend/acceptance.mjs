import {buildSync} from 'esbuild'
import {strict as assert} from 'node:assert'
const result=buildSync({entryPoints:['src/echo/world.ts'],bundle:true,format:'esm',write:false})
const {create,step,stages}=await import('data:text/javascript;base64,'+Buffer.from(result.outputFiles[0].contents).toString('base64'))
const n=Number(process.argv[2]??100),times=[],founders=new Set(),failures=[]
for(let seed=0;seed<n;seed++){
 const w=create(seed)
 assert.equal(w.life.length,0)
 while(w.t<2500&&(w.stage<23||!w.first[3]))step(w)
 try{
  assert.equal(w.stage,23)
  assert.ok(w.first[1]<w.first[2]&&w.first[2]<w.first[3])
  assert.deepEqual(w.log.map(m=>m[1]).reverse().filter(s=>stages.includes(s)),stages)
  assert.ok(w.stats.large>0&&w.stats.small>0)
  assert.ok(w.stats.largeLeft/w.stats.large<w.stats.smallLeft/w.stats.small)
  assert.ok(w.stats.cleared>0&&w.stats.crops>0)
  assert.ok(w.tree.some(b=>b.k===11&&w.tree[b.parent]?.k===5))
  assert.ok(w.chat.length>0)
  assert.ok(w.tree.every((b,i)=>b.parent<i&&(!b.extinct||b.extinct>=b.born)))
  times.push(w.since)
  founders.add(w.log.find(m=>m[1].startsWith('First Free'))[1])
 }catch(err){failures.push(seed);console.log('Failed',seed,w.stage,w.first,err.message.slice(0,240))}
}
console.log({tested:n,failures,earliest:Math.min(...times),latest:Math.max(...times),differentFirstFree:founders.size})
assert.equal(failures.length,0)
