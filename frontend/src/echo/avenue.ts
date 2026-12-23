import * as T from 'three'
import {OrbitControls} from 'three/examples/jsm/controls/OrbitControls.js'
import {RoundedBoxGeometry} from 'three/examples/jsm/geometries/RoundedBoxGeometry.js'
import {people, timeOfDay, warning} from './residents'
import type {World} from './world'

export function avenue(canvas:HTMLCanvasElement,w:World,choose:(i:number)=>void){
 const scene=new T.Scene(),camera=new T.PerspectiveCamera(60,1,.06,240)
 const sky=new T.Color()
 scene.background=sky
 const fog=new T.FogExp2(0xc5e1ed,.014)
 scene.fog=fog
 const sun=new T.DirectionalLight(0xffdfb1,2.2),ambient=new T.HemisphereLight(0xf1faff,0xffccab,1.55)
 sun.position.set(12,35,9)
 sun.castShadow=true
 sun.shadow.mapSize.set(1024,1024)
 sun.shadow.autoUpdate=false
 let shadowTime=-1
 Object.assign(sun.shadow.camera,{left:-25,right:25,bottom:-28,top:28,near:.1,far:85})
 sun.shadow.normalBias=.025
 scene.add(sun,ambient)
 const controls=new OrbitControls(camera,canvas)
 controls.enableDamping=true
 controls.minDistance=1.4;controls.maxDistance=30
 controls.maxPolarAngle=1.63
 controls.enablePan=false
 const obj=new T.Object3D(),color=new T.Color()
 const stone=new T.MeshStandardMaterial({roughness:.78})
 const glass=new T.MeshStandardMaterial({roughness:.26,metalness:.2})
 const lights=new T.MeshBasicMaterial()
 const cube=new T.BoxGeometry(),round=new T.SphereGeometry(1,12,9)
 function batch(geo:T.BufferGeometry,mat:T.Material,n:number){
  const mesh=new T.InstancedMesh(geo,mat,n)
  mesh.receiveShadow=true;mesh.castShadow=mat===stone
  mesh.frustumCulled=false;mesh.count=0
  scene.add(mesh)
  return mesh
 }
 const walls=batch(cube,stone,5000),panes=batch(cube,glass,8000),neon=batch(cube,lights,4000)
 const foliage=batch(new T.IcosahedronGeometry(1,1),stone,650)
 const body=batch(round,stone,1800),moving=batch(cube,stone,600),lamps=batch(cube,lights,200)
 const tires=batch(new T.CylinderGeometry(1,1,1,20),stone,130)
 const shells=batch(new RoundedBoxGeometry(1,1,1,2,.18),stone,60)
 const dark=0x1e2a37,ivory=0xf8eddb,teal=0x47f6d3,amber=0xffc154
 function put(m:T.InstancedMesh,x:number,y:number,z:number,a:number,b:number,c:number,tint:number,yaw=0,pitch=0,roll=0){
  obj.position.set(x,y,z);obj.scale.set(a,b,c)
  obj.rotation.set(pitch,yaw,roll,'YXZ');obj.updateMatrix()
  m.setMatrixAt(m.count,obj.matrix);m.setColorAt(m.count++,color.setHex(tint))
 }
 let seed=w.seed
 function random(){seed=(Math.imul(seed,1664525)+1013904223)>>>0;return seed/4294967296}
 const stores=['ORBIT   TRANSIT','GROVE   MARKET','CITY   LIBRARY','CLOVER   BAKERY','NORTH   CLINIC','LUNA   MUSIC']
 function sign(side:number,z:number,i:number){
  const c=document.createElement('canvas');c.width=768;c.height=96
  const ctx=c.getContext('2d')!
  ctx.fillStyle='#102434';ctx.fillRect(0,0,768,96)
  ctx.font='bold 48px Segoe UI';ctx.textAlign='center';ctx.fillStyle=i%2?'#ffd493':'#88ffeb'
  ctx.fillText(stores[i%6],384,64)
  const map=new T.CanvasTexture(c);map.colorSpace=T.SRGBColorSpace;map.anisotropy=4
  const board=new T.Mesh(new T.PlaneGeometry(7.6,.95),new T.MeshBasicMaterial({map}))
  board.position.set(side*9.86,3.5,z);board.rotation.y=-side*Math.PI/2;scene.add(board)
 }
 put(walls,0,-.16,0,200,.3,200,0x424955)
 for(let z=-86;z<86;z+=5)put(walls,0,.002,z,.1,.012,2,ivory)
 for(const side of [-1,1]){
  put(walls,side*7.35,.07,0,5.3,.16,190,0xa6a3a0)
  put(walls,side*4.73,.13,0,.18,.12,190,0xded7c9)
  put(walls,side*4.41,.005,0,.09,.01,190,amber)
  for(let z=-80;z<80;z+=2)put(walls,side*7.4,.153,z,5,.008,.022,0x697078)
  for(let j=-7;j<=7;j++){
   const z=j*12, floors=3+Math.floor(random()*10)
   const facade=[0xf1d8b8,0x8ca4ac,0xbc7256,0xbccad1,0xe0b891][Math.floor(random()*5)]
   put(walls,side*15.25,2+floors*1.55,z,10,4+floors*3.1,11.92,facade)
   put(walls,side*15.25,4+floors*3.1,z,10.6,.38,12,ivory)
   put(walls,side*14,5+floors*3.1,z,4,2,3,0x7b8588)
   for(let f=0;f<floors;f++){
    const y=5.55+f*3.1
    put(walls,side*10.16,y-1.46,z,.42,.19,11.95,ivory)
    for(let n=-2;n<=2;n++){
     const lit=random()<.15
     put(lit?neon:panes,side*10.19,y,z+n*2.27,.2,2.24,1.89,lit?0xffd39a:random()<.45?0x37617a:0x477c94)
     put(walls,side*10.04,y,z+n*2.27,.12,2.25,.062,dark)
    }
   }
   put(panes,side*10.08,1.6,z,.34,3,11.8,0x234358)
   for(let n=-3;n<=3;n++)put(walls,side*9.9,1.6,z+n*1.91,.19,3.2,.12,dark)
   put(walls,side*9.16,2.98,z,1.9,.13,9.6,j%2?0xce5944:0x167875)
   put(neon,side*8.23,2.93,z,.06,.06,9.6,j%2?amber:teal)
   sign(side,z,j+9+(side>0?2:0))
   if(Math.abs(j)>4)continue
   const x=side*5.46
   put(walls,x,.41,z-4,1.16,.5,1.35,0xddd1b9)
   put(walls,x,1.9,z-4,.19,3,.2,0x74513a)
   for(let a=0;a<9;a++)put(foliage,x+random()*1.6-.8,3.3+random()*1.52,z-4+random()*1.7-.85,1.04,1.12,1.12,a%2?0x52935a:0x337553)
   put(walls,x,2.2,z+2,.095,4.3,.095,dark)
   put(walls,x-side*.84,4.32,z+2,1.8,.11,.17,dark)
   put(neon,x-side*1.35,4.23,z+2,.85,.1,.19,0xffedbe)
   put(walls,x,.56,z,.59,.13,1.84,0xa65d36)
   for(const end of [-1,1])put(walls,x,.35,z+end*.68,.47,.42,.1,dark)
  }
 }
 for(const z of [-18,18])for(let x=-4;x<5;x++)put(walls,x,.01,z,.58,.01,3,ivory)
 for(let i=-4;i<=4;i++)for(const side of [-1,1])put(walls,i*10,8,side*94,9,15+random()*70,10,0x91afc1)
 const ray=new T.Raycaster(),start=new T.Vector2(),targets=people.map(()=>new T.Vector3())
 const who:number[]=[]
 function click(e:MouseEvent){
  if(start.distanceTo(new T.Vector2(e.clientX,e.clientY))>5)return
  const rect=canvas.getBoundingClientRect()
  ray.setFromCamera(new T.Vector2((e.clientX-rect.left)/rect.width*2-1,1-(e.clientY-rect.top)/rect.height*2),camera)
  const hit=ray.intersectObject(body)[0]
  if(hit)choose(who[hit.instanceId!])
 }
 let focus=-1,previous=0,started=0
 const walkers=people.map((_,i)=>({
  x:(i<12?-1:1)*(6.4+i%3*.93),z:((i%12*17+19)%42)-21,
  outbound:i%2===0,wait:0,angle:0
 }))
 function reset(){
  focus=-1
  controls.target.set(-5.75,1.94,-3)
  camera.position.set(-7.6,1.76,5.25)
  controls.update()
 }
 function citizen(i:number,t:number,dt:number,alert:boolean,hour:number){
  const side=i<12?-1:1,lane=i%3
  const speed=(.98+(i%5)*.09)*(alert?2:1)
  const a=walkers[i],home=(i%12-5.5)*4
  const shop=(((i%6-(side>0?2:0)+6)%6)-3)*12
  const work=i%6===1&&w.policy==='Forests'?8:shop
  const mind=w.citizens[i]
  const destination=mind?.level>=2?[0,0,-16,6,0,8][mind.goal]:hour<6||hour>=21?home:hour>=12&&hour<14?-3+lane*3:hour>=17?12-lane*4:work
  const curious=i===0&&!alert&&focus===-1&&w.chat.some(m=>m[1]==='Mira · Incoming')&&!w.chat.some(m=>m[1]==='Mira · Transit engineer')
  const dz=alert?0:curious?camera.position.z-3.35-a.z:(a.outbound?destination:home)-a.z
  let dx=side*(alert?9.25:6.4+lane*.93)-a.x
  const approaching=walkers.some((b,j)=>j!==i&&Math.abs(b.x-a.x)<.55&&(b.z-a.z)*Math.sign(dz)>0&&Math.abs(b.z-a.z)<1.35)
  if(approaching&&!curious)dx+=Math.sign(dz)*.62
  if(alert)a.wait=0
  if(Math.hypot(dx,dz)<.1&&!alert&&!a.wait&&!curious){a.wait=2+i%5;a.outbound=!a.outbound}
  a.wait=Math.max(0,a.wait-dt)
  const movingNow=!mind?.pause&&focus!==i&&a.wait===0&&Math.hypot(dx,dz)>.02
  if(movingNow){
   const step=Math.min(1,speed*dt/Math.hypot(dx,dz))
   a.x+=step*dx;a.z+=step*dz
   a.angle=Math.atan2(dx,dz)
  }
  const {x,z}=a
  const y=.155
  const base=targets[i].set(x,y,z)
  const toward=focus===i||curious?Math.atan2(camera.position.x-x,camera.position.z-z):a.angle
  const c=Math.cos(toward),s=Math.sin(toward)
  const stride=movingNow?Math.sin(t*speed*5.4+i):0
  const bob=.028*Math.abs(stride)
  const skin=[0xb16e4e,0xf1b888,0x8d533d,0xe1a376,0x694637][i%5]
  const coat=[0x0d8684,0xeb7a37,0x3974ae,0xd34b60,0xeee6d3,0x7655a5][i%6]
  const hair=[0x32251e,0x382c2c,0x161821,0x87513b][i%4]
  function limb(dx:number,dy:number,dz:number,a:number,b:number,d:number,tint:number,pitch=0,roll=0){
   who[body.count]=i
   put(body,x+c*dx+s*dz,y+dy+bob,z-s*dx+c*dz,a,b,d,tint,toward,pitch,roll)
  }
  limb(0,1.16,0,.208,.36,.145,coat)
  limb(0,1.318,0,.239,.148,.132,coat)
  limb(0,1.17,.141,.006,.195,.008,ivory)
  limb(0,1.433,0,.117,.04,.121,dark)
  limb(0,.93,0,.2,.153,.143,dark)
  limb(0,1.47,0,.084,.106,.09,skin)
  limb(0,1.638,.012,.137,.179,.148,skin)
  limb(0,1.733,-.018,.151,.111,.158,hair)
  limb(0,1.64,-.083,.143,.146,.093,hair)
  limb(0,1.614,.157,.022,.033,.02,skin)
  limb(0,1.568,.146,.041,focus===i?.01+.004*Math.sin(t*13):.006,.009,0x853f37)
  if(i%3===0)for(let n=0;n<8;n++)limb(Math.sin(n*2.3)*.109,1.777+.018*Math.sin(n),.048+.056*Math.cos(n*2.3),.059,.068,.062,hair)
  if(i%3===1)limb(0,1.77,-.13,.091,.094,.092,hair)
  for(const a of [-1,1]){
   limb(a*.136,1.628,.008,.021,.038,.024,skin)
   limb(a*.055,1.655,.148,.024,.013,.009,ivory)
   limb(a*.055,1.655,.154,.012,.013,.007,dark)
   limb(a*.052,1.659,.16,.003,.003,.003,ivory)
   limb(a*.054,1.681,.145,.033,.006,.008,hair)
   const swing=a*stride*.36, knee=Math.max(0,-a*stride)*.29
   const kz=Math.sin(swing)*.41,ky=.926-Math.cos(swing)*.41
   limb(a*.105,(ky+.926)/2,kz/2,.101,.263,.102,dark,-swing)
   const ankleZ=kz+Math.sin(swing-knee)*.421,ankleY=ky-Math.cos(swing-knee)*.421
   limb(a*.105,(ky+ankleY)/2,(kz+ankleZ)/2,.078,.246,.08,dark,knee-swing)
   limb(a*.105,ankleY-.028,ankleZ+.043,.087,.069,.16,ivory)
   const wave=a===1&&((focus===i&&t-started<2.7)||(curious&&Math.abs(dz)<.15&&t%6<2))
   const bend=wave?.25+.32*Math.sin((t-started)*7):0
   limb(a*(wave?.323:.229),wave?1.27:1.237,-swing*.33,.074,.198,.079,coat,swing,wave?.79:a*.15)
   limb(a*(wave?.45+.15*Math.sin(bend):.26),wave?1.13+.15*Math.cos(bend):.972,-swing*.88+.04,.058,.173,.063,skin,swing-.22,wave?-bend:0)
   limb(a*(wave?.45+.32*Math.sin(bend):.26),wave?1.13+.32*Math.cos(bend):.838,-swing*1.17+.063,.053,.083,.045,skin)
  }
  return base
 }
 reset()
 return {
  enable(value:boolean){controls.enabled=value;if(value)reset()},
  down(e:PointerEvent){start.set(e.clientX,e.clientY)},click,
  watch(index:number){
   if(index<0){reset();return}
   if(focus!==index)started=previous
   focus=index
   controls.target.copy(targets[index]);controls.target.y=1.52
   camera.position.copy(controls.target).add(new T.Vector3(index<12?.23:-.23,.16,1.58))
  },
  draw(renderer:T.WebGLRenderer,clock:number,keys:Set<string>){
   if(clock-shadowTime>=.08){
    sun.shadow.needsUpdate=true
    shadowTime=clock
   }
   const hour=timeOfDay(w),alert=!!warning(w)
   const daylight=T.MathUtils.clamp(.45+Math.sin((hour-6)*Math.PI/12)*1.05,.06,1)
   sky.setHex(alert?0x849199:0x84cfff).multiplyScalar(daylight)
   fog.color.setHex(alert?0x9aa2aa:0xffefd8).multiplyScalar(daylight)
   fog.density=alert?.043:.013
   sun.intensity=alert?.42:2.06*daylight
   ambient.intensity=.52+daylight*1.16
   camera.aspect=canvas.clientWidth/canvas.clientHeight;camera.updateProjectionMatrix()
   body.count=moving.count=lamps.count=tires.count=shells.count=0
   const dt=Math.min(.3,clock-previous);previous=clock
   for(let i=0;i<people.length;i++)citizen(i,clock,dt,alert,hour)
   for(let i=0;i<12;i++){
    const d=i%2?1:-1,x=d*2.26,z=d*((clock*6.5+i*11)%132-66)
    const paint=[0x168f9a,0xf3b23a,0xdce5eb,0xc84c38,0x344960][i%5]
    put(shells,x,.6,z,1.87,.67,4.15,paint)
    put(shells,x,1.06,z-.17*d,1.61,.65,2.57,0x203342)
    put(shells,x,1.38,z-.17*d,1.58,.106,2.11,paint)
    put(moving,x,.51,z+d*2.08,.79,.19,.025,dark)
    put(moving,x,.49,z-d*2.08,.46,.14,.025,ivory)
    for(const a of [-1,1]){
     put(moving,x+a*.805,1.12,z,.044,.49,.087,dark)
     put(moving,x+a*.923,1.01,z+d*.81,.22,.12,.18,paint)
    }
    for(const a of [-1,1])for(const b of [-1,1]){
     put(tires,x+a*.88,.33,z+b*1.32,.324,.225,.324,0x17202a,0,0,Math.PI/2)
     put(tires,x+a*.996,.33,z+b*1.32,.197,.015,.197,0xc6cbd4,0,0,Math.PI/2)
     put(lamps,x+a*.61,.69,z+b*2.06,.41,.14,.035,b===d?0xfff2c5:0xff3535)
    }
   }
   for(const m of [body,moving,lamps,tires,shells]){
    m.instanceMatrix.needsUpdate=true;m.instanceColor!.needsUpdate=true;m.boundingSphere=null
   }
   if(focus>=0){
    const dest=targets[focus].clone();dest.y=1.43
    camera.position.add(dest.clone().sub(controls.target));controls.target.copy(dest)
   }else{
    const dir=camera.getWorldDirection(new T.Vector3());dir.y=0;dir.normalize()
    const lateral=dir.clone().cross(camera.up)
    const delta=dir.multiplyScalar(.105*(+keys.has('w')-+keys.has('s'))).addScaledVector(lateral,.105*(+keys.has('d')-+keys.has('a')))
    delta.x=T.MathUtils.clamp(camera.position.x+delta.x,-9.35,9.35)-camera.position.x
    delta.z=T.MathUtils.clamp(camera.position.z+delta.z,-60,60)-camera.position.z
    camera.position.add(delta);controls.target.add(delta)
   }
   controls.update()
   camera.position.y=Math.max(.48,camera.position.y)
   renderer.render(scene,camera)
  }
 }
}
