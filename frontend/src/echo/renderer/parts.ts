import * as T from 'three'

export type Part = (mesh:T.InstancedMesh, center:T.Vector3, x:number, y:number, z:number,
    color:number, rotation?:number|T.Quaternion)=>void

const up = new T.Vector3(0,1,0)
const direction = new T.Vector3()
const midpoint = new T.Vector3()
const orientation = new T.Quaternion()

// Reuse the transform scratch space. The renderer copies each matrix immediately.
export function segment(part:Part,mesh:T.InstancedMesh,a:T.Vector3,b:T.Vector3,radius:number,color:number){
    direction.subVectors(b,a)
    const length=direction.length()
    if(!length)return
    midpoint.lerpVectors(a,b,.5)
    orientation.setFromUnitVectors(up,direction.multiplyScalar(1/length))
    part(mesh,midpoint,radius,length,radius,color,orientation)
}
