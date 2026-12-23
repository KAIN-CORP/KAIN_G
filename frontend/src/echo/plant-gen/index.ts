import * as T from 'three'
import type {Life} from '../world'
import {segment,type Part} from '../renderer/parts'

export function plantBody(a:Life,pos:T.Vector3,part:Part,stems:T.InstancedMesh,leaves:T.InstancedMesh){
    const {g,k}=a
    const h=(k===7?1.2:k===11?.42:.27)*(.7+g.size)*Math.min(1,.18+a.age*g.growth/14)
    const depth=k===7?1+Math.round(g.depth*2):Math.round(g.depth)
    const color=k===11?0xffc647:g.heat>.6?0x94cc45:k===7?0x146447:0x57ad55
    const spread=.24+g.angle*.88

    // Each shoot splits around its own axis. Rotate the next whorl by the golden angle.
    function branch(base:T.Vector3,len:number,tilt:number,yaw:number,remaining:number){
        const reach=len*Math.sin(tilt)
        const tip=new T.Vector3(base.x+reach*Math.cos(yaw),base.y+len*Math.cos(tilt),base.z+reach*Math.sin(yaw))
        segment(part,stems,base,tip,len*.11,k===7?0x734933:0x638043)
        if(!remaining){
            part(leaves,tip,len*(.54+g.density),len*1.52,len*(.64+g.density*.6),color,tilt*.36)
            return
        }
        for(let i=0;i<g.branches;i++){
            const angle=yaw+2.39996+i*2*Math.PI/g.branches
            branch(tip,len*(.48+.34*g.scale),Math.min(1.37,spread+tilt*.34),angle,remaining-1)
        }
    }
    branch(pos,h*.54,0,a.line*2.39996,depth)
}
