import * as T from 'three'
export function fly(keys:Set<string>,camera:T.Camera,controls:{target:T.Vector3}){
            const move = new T.Vector3(Number(keys.has('d')) - Number(keys.has('a')), Number(keys.has('e')) - Number(keys.has('q')), Number(keys.has('s')) - Number(keys.has('w'))).multiplyScalar(.14);
            camera.position.add(move);
            controls.target.add(move);
}
