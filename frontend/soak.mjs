import {buildSync} from 'esbuild'
import {setTimeout as wait} from 'node:timers/promises'
import {strict as assert} from 'node:assert'
const result=buildSync({stdin:{contents:"export * from './src/echo/world';export * from './src/echo/renderer/lod'",resolveDir:process.cwd()},bundle:true,format:'esm',write:false})
const {create,step,focusArea,populationSize}=await import('data:text/javascript;base64,'+Buffer.from(result.outputFiles[0].contents).toString('base64'))
const world=create(42)
while(world.stage<23&&world.t<2000)step(world)
assert.equal(world.stage,23)
const n=populationSize(world)
focusArea(world,0,0,-1)
assert.equal(n,populationSize(world))
const start=performance.now()
const seconds=Number(process.argv[2]||1800)
for(let sec=1;sec<=seconds;sec++){
 for(let i=0;i<400;i++)step(world)
 if(sec%60===0||sec===seconds||sec===1){
  const count=populationSize(world)
  const size=JSON.stringify(world).length
  console.log({sec,tick:world.t,count,size,awake:world.citizens.filter(a=>a.level===3).length,elapsed:(performance.now()-start)/1000})
  assert.ok(count>=2000&&populationSize(world,7)>0&&populationSize(world,10)>0)
  assert.ok(world.far.every(c=>Number.isFinite(c.food)&&Number.isFinite(c.sample.g.heat)))
 }
 await wait(Math.max(0,start+sec*1000-performance.now()))
}
focusArea(world,0,0,50)
assert.equal(world.far.length,0)
console.log('PASS',world.life.length,'expanded organisms')
