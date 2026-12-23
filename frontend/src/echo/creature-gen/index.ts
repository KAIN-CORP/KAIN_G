import * as T from 'three'
import type {Life} from '../world'
import {segment,type Part} from '../renderer/parts'

export function creature(a:Life,pos:T.Vector3,size:number,time:number,part:Part,stems:T.InstancedMesh,bodies:T.InstancedMesh){
    const {g,k,id}=a
    const length=size*(.5+g.length+g.landMotion*.46)
    const phase=time*(.004+g.metabolism*.008)+id
    const center=pos.clone()
    center.y+=k<4?size*.5:length*.72
    const color=k<4?0x92fff2:g.meat?0xef6849:k===10?0xffdbab:0xffae46
    part(bodies,center,size*(g.bilateral?1.4:1),size*(g.meat?.64:.84),size*.83,color)
    if(k<4)return

    const hip=new T.Vector3(),joint=new T.Vector3(),foot=new T.Vector3()
    for(let i=0;i<g.legs;i++){
        const side=i%2?1:-1
        const row=Math.floor(i/2)
        const radial=2*Math.PI*i/g.legs
        const along=g.bilateral?(row*2/Math.max(1,g.legs/2-1)-1)*.86:Math.cos(radial)*.7
        const across=g.bilateral?side*.58:Math.sin(radial)*.7
        hip.set(center.x+along*size,center.y,center.z+across*size)
        const stride=a.mind.pause?0:Math.sin(phase+Math.PI*(row+i))
        joint.set(hip.x+length*(.2+stride*.21),hip.y-length*.32,hip.z+across*length*.28)
        foot.set(hip.x+length*stride*.36,pos.y+Math.max(0,stride)*length*.19,hip.z+across*length*.42)
        segment(part,stems,hip,joint,size*.15,0x845341)
        segment(part,stems,joint,foot,size*.109,0x54362f)
    }
    // A low flat grazing plate or two tapered teeth.
    for(const side of [-1,1]){
        part(stems,new T.Vector3(center.x+size*1.12,center.y-size*.25,center.z+side*size*.17),
            size*(g.meat?.099:.17),size*(g.meat?.48:.13),size*.13,0xf7e4bf)
    }
}
