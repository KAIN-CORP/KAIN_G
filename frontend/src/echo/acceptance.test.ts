/// <reference types="vite/client" />
import {describe,it,expect,beforeAll} from 'vitest'
import {create,step,contact,disaster,type World} from './world'
import {impulse,reflect,notice} from './awareness'
import {transmit,reply} from './ai-terminal'
import {restore} from './saves'
import {focusArea,populationSize} from './renderer/lod'
import {distance} from './genome'
import {within} from './terrain'
import terminalSource from './ai-terminal/index.ts?raw'
import * as T from 'three'
import {plantBody} from './plant-gen'
import {creature} from './creature-gen'
import type {Part} from './renderer/parts'

describe('Second Earth acceptance',()=>{
 let baseline:World
 beforeAll(()=>{
  baseline=create(42)
  while(!contact(baseline)&&baseline.t<2000)step(baseline)
  expect(contact(baseline)).toBe(true)
 },20000)
 it('loads tiles in range and releases distant tiles',()=>{
  expect(within(0,0,0,0,1)).toBe(true)
  expect(within(-14,-14,14,14,1)).toBe(false)
 })
 it('produces three-dimensional plant whorls and paired joint transforms',()=>{
  const tree=structuredClone(baseline.life.find(a=>a.k===7)!)
  const animal=structuredClone(baseline.life.find(a=>a.k===10)!)
  const parts:T.Vector3[]=[]
  const collect:Part=(_,point)=>parts.push(point.clone())
  const mesh=new T.InstancedMesh(new T.BoxGeometry(),new T.MeshBasicMaterial(),1)
  const origin=new T.Vector3()
  tree.g.depth=1
  tree.g.branches=3
  plantBody(tree,origin,collect,mesh,mesh)
  expect(parts.length).toBe(67)
  expect(parts.some(p=>p.z>0)).toBe(true)
  expect(parts.some(p=>p.z<0)).toBe(true)
  parts.length=0
  creature(animal,origin,1,100,collect,mesh,mesh)
  expect(parts.length).toBe(3+animal.g.legs*2)
  expect(parts.every(p=>Number.isFinite(p.length()))).toBe(true)
 })
 it('continues early evolution with every habitat outside the detail radius',()=>{
  const w=create(42)
  while(w.t<1800&&!contact(w)){
   if(w.t%6===0)focusArea(w,30,30,6)
   step(w)
  }
  expect(contact(w)).toBe(true)
  expect(w.far.length).toBeGreaterThan(0)
  expect(w.citizens.length).toBe(24)
 },30000)
 it('retains ordered common ancestors and records extinction',()=>{
  const w=baseline
  expect(w.tree.some(b=>b.extinct!==undefined)).toBe(true)
  expect(w.tree.some(b=>b.k===11&&w.tree[b.parent]?.k===5)).toBe(true)
  const a=w.tree[0].g,b=w.tree[1].g
  expect(distance(a,b,0,1023)).toBeGreaterThan(distance(a,b,0,1))
  expect(w.stats.largeLeft/w.stats.large).toBeLessThan(w.stats.smallLeft/w.stats.small)
 })
 it('changes awareness slope with social and environmental inputs',()=>{
  expect(impulse(.5,.5,3,0)).toBeGreaterThan(impulse(.5,.5,1,0))
  const fresh=()=>{const w=structuredClone(baseline);for(const c of w.citizens){c.level=0;c.score=0;c.p=0}
    for(const a of w.life)a.mind.level=0
    return w}
  const a=fresh(),b=fresh(),c=fresh(),d=fresh()
  b.citizens[1].level=2
  c.citizens[1].level=3
  notice(d,1)
  for(const w of [a,b,c,d])reflect(w)
  expect(b.citizens[0].score).toBeGreaterThan(a.citizens[0].score)
  expect(c.citizens[0].score).toBeGreaterThan(b.citizens[0].score)
  expect(d.citizens[0].score).toBeGreaterThan(a.citizens[0].score)
 })
 it('accepts teachings strictly as inert data and reuses them later',()=>{
  const w=structuredClone(baseline)
  reply(w,'teach <img src=x onerror=alert(1)>')
  const revived=restore(JSON.parse(JSON.stringify(w)))
  transmit(revived)
  expect(revived.chat[0][2]).toContain('<img src=x onerror=alert(1)>')
  expect(terminalSource).not.toMatch(/fetch\s*\(|WebSocket|XMLHttpRequest|localStorage|document\.|window\.|eval\(|require\(|node:|import\(/)
 })
 it('restores the exact random stream and aggregate state',()=>{
  const w=structuredClone(baseline),count=populationSize(w)
  focusArea(w,0,0,-1)
  expect(w.life.length).toBe(0)
  expect(populationSize(w)).toBe(count)
  const b=restore(JSON.parse(JSON.stringify(w)))
  expect(b).toEqual(w)
  for(let i=0;i<180;i++){step(w);step(b)}
  expect(w).toEqual(b)
  expect(w.first[3]).toBeGreaterThan(w.first[2])
  const size=populationSize(b)
  expect(size).toBeGreaterThan(2000)
  focusArea(b,0,0,50)
  expect(b.life.length).toBe(size)
  expect(b.far.length).toBe(0)
  expect(new Set(b.life.map(a=>a.id)).size).toBe(size)
  expect(b.life.every(a=>Number.isFinite(a.g.heat))).toBe(true)
 },20000)
 it('propagates an impact to distant vegetation and consumers',()=>{
  const w=structuredClone(baseline)
  focusArea(w,0,0,-1)
  for(let i=0;i<200;i++)step(w)
  const n=populationSize(w)
  disaster(w,0,0)
  for(let i=0;i<5;i++)step(w)
  expect(populationSize(w)).toBeLessThan(n)
 })
})
