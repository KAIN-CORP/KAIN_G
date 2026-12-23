import {focusArea} from './renderer/lod';
import {creature} from './creature-gen';
import {plantBody} from './plant-gen';
import {fly} from './camera';
import {within} from './terrain';
import * as T from 'three';
import { OrbitControls } from 'three/examples/jsm/controls/OrbitControls.js';
import { N, plant, land, weather, type World } from './world';
import { avenue } from './avenue';
export function view(canvas: HTMLCanvasElement, w: World, select: (id: number) => void, choose:(i:number)=>void) {
    const renderer = new T.WebGLRenderer({ canvas, antialias: false, powerPreference:'high-performance' });
    const pixelLimit=Math.min(devicePixelRatio,1.6)
    renderer.setPixelRatio(pixelLimit);
    let cost=16.67,frames=0
    const scene = new T.Scene(), camera = new T.PerspectiveCamera(43, 1, .025, 200);
    scene.background = new T.Color(0x092236);
    scene.fog = new T.FogExp2(0x123649, .014);
    camera.position.set(18, 24, 31);
    const controls = new OrbitControls(camera, canvas);
    controls.enableDamping = true;
    controls.maxPolarAngle = 1.51;
    controls.maxDistance = 78;
    const sun = new T.DirectionalLight(0xffe2ba, 2.6);
    sun.position.set(-16, 22, 8);
    scene.add(sun, new T.HemisphereLight(0xd7faff, 0x826269, 1.8));
    const sea = new T.Mesh(new T.PlaneGeometry(180, 180), new T.MeshPhongMaterial({ color: 0x107591, transparent: true, opacity: .72, shininess: 75 }));
    sea.rotation.x = -Math.PI / 2;
    sea.renderOrder = 1;
    scene.add(sea);
    const xyz = (p: number) => new T.Vector3(p % N - 15.5, w.height[p], Math.floor(p / N) - 15.5);
    const tiles: T.Mesh[] = [];
    for (let z = 0; z < 31; z += 8)
        for (let x = 0; x < 31; x += 8) {
            const geo = new T.BufferGeometry(), indices: number[] = [];
            for (let j = z; j < Math.min(31, z + 8); j++)
                for (let i = x; i < Math.min(31, x + 8); i++) {
                    const p = j * N + i;
                    indices.push(p, p + N, p + 1, p + 1, p + N, p + N + 1);
                }
            geo.setAttribute('position', new T.Float32BufferAttribute(new Float32Array(indices.length * 3), 3));
            geo.setAttribute('color', new T.Float32BufferAttribute(new Float32Array(indices.length * 3), 3));
            const mesh = new T.Mesh(geo, new T.MeshStandardMaterial({ vertexColors: true, flatShading: true }));
            mesh.userData.points = indices; mesh.userData.x=x-11.5; mesh.userData.z=z-11.5;
            tiles.push(mesh);
            scene.add(mesh);
        }
    function terrain() {
        const colors = w.height.map((h, p) => {
            const c = weather(w, p);
            return new T.Color(h < -.8 ? 0x15516c : h < 0 ? 0x43baba : h < .25 ? 0xf3cf91 : c.heat < .22 ? 0xe7faff :
                h > 2.1 ? 0x967c6c : w.stage < 7 || c.water < .25 ? 0xc37b52 : c.water > .6 ? 0x497e61 : 0x90a35a);
        });
        for (const mesh of tiles) {
            const { position, color } = mesh.geometry.attributes;
            mesh.userData.points.forEach((p: number, i: number) => {
                const v = xyz(p), c = colors[p];
                position.setXYZ(i, v.x, v.y, v.z);
                color.setXYZ(i, c.r, c.g, c.b);
            });
            position.needsUpdate = color.needsUpdate = true;
            mesh.geometry.computeVertexNormals();
            mesh.geometry.computeBoundingSphere();
        }
    }
    function batch(geo: T.BufferGeometry, n: number) {
        const mesh = new T.InstancedMesh(geo, new T.MeshStandardMaterial({ flatShading: true }), n);
        mesh.frustumCulled = false;
        scene.add(mesh);
        return mesh;
    }
    const bodies = batch(new T.IcosahedronGeometry(1), 6000), stems = batch(new T.CylinderGeometry(.63, 1, 1, 5), 24000);
    const leaves = batch(new T.OctahedronGeometry(1), 6000), blocks = batch(new T.BoxGeometry(), 100);
    const signals=new T.InstancedMesh(new T.OctahedronGeometry(1),new T.MeshBasicMaterial(),24)
    signals.frustumCulled=false
    scene.add(signals)
    const batches = [bodies, stems, leaves, blocks];
    const dummy = new T.Object3D(), tint = new T.Color();
    function part(mesh: T.InstancedMesh, v: T.Vector3, x: number, y: number, z: number, color: number, angle:number|T.Quaternion = 0) {
        if (mesh.count >= mesh.instanceMatrix.count)
            return;
        dummy.position.copy(v);
        dummy.scale.set(x, y, z);
        if(typeof angle==='number')dummy.rotation.set(0,0,angle)
        else dummy.quaternion.copy(angle)
        dummy.updateMatrix();
        mesh.setMatrixAt(mesh.count, dummy.matrix);
        mesh.setColorAt(mesh.count++, tint.setHex(color));
    }
    const ring = new T.Mesh(new T.TorusGeometry(.61, .026, 6, 44), new T.MeshBasicMaterial({ color: 0xffe58b }));
    ring.rotation.x = Math.PI / 2;
    scene.add(ring);
    const keys = new Set<string>();
    window.addEventListener('keydown', e => { if (!(e.target instanceof HTMLInputElement))
        keys.add(e.key.toLowerCase()); });
    window.addEventListener('keyup', e => keys.delete(e.key.toLowerCase()));
    window.addEventListener('blur', () => keys.clear());
    const ray = new T.Raycaster();
    let down = 0, ids: number[] = [], follow = 0, line = -1, last = -1;
    let street:ReturnType<typeof avenue>|undefined, inside=false, clock=0, previous=0;
    canvas.onpointerdown = e => {down = e.clientX + e.clientY; if(inside)street?.down(e)};
    canvas.onclick = e => {
        if(inside)return street?.click(e);
        if (Math.abs(e.clientX + e.clientY - down) > 4)
            return;
        const rect = canvas.getBoundingClientRect();
        ray.setFromCamera(new T.Vector2((e.clientX - rect.left) / rect.width * 2 - 1, 1 - (e.clientY - rect.top) / rect.height * 2), camera);
        const hit = ray.intersectObjects(batches)[0];
        if (hit)
            select(hit.object === blocks ? -1 : hit.object === bodies ? ids[hit.instanceId!] : hit.object.userData.ids[hit.instanceId!]);
    };
    const positions = new Map<number, T.Vector3>();
    let lastLOD=-1
    return {
        reset(){last=-1;lastLOD=-1;positions.clear();controls.reset();street?.enable(false);street=undefined},
        street(active:boolean){
            if(active&&!street)street=avenue(canvas,w,choose);
            inside=active;lastLOD=-1;
            if(active)focusArea(w,0,0,-1)
            controls.enabled=!active;
            renderer.shadowMap.enabled=active;
            renderer.shadowMap.type=T.PCFShadowMap;
            street?.enable(active);
        },
        watch(i:number){street?.watch(i)},
        follow(id: number) {
            follow = id;
            const sample=w.far.find(c=>c.sample.id===id)?.sample
            if(sample)focusArea(w,sample.p%32-15.5,(sample.p>>5)-15.5,5,id)
            const a = w.life.find(a => a.id === id);
            line = a && plant(a.k) ? a.line : -1;
            if (id)
                camera.position.copy(controls.target).add(id < 0 ? new T.Vector3(1, 1, 5) : new T.Vector3(2, 2, 3));
        },
        draw(time: number, speed:number) {
            // Reduce raster load under sustained pressure without changing the
            // simulation rate. Long breaks between visible frames are ignored.
            const delta=time-previous
            if(delta>0&&delta<100)cost+=.09*(delta-cost)
            if(++frames%30===0){
                const current=renderer.getPixelRatio()
                const next=cost>19?Math.max(.68,current*.85):cost<16.9&&frames%300===0?Math.min(pixelLimit,current+.08):current
                if(current!==next)renderer.setPixelRatio(next)
            }
            const width = canvas.clientWidth, height = canvas.clientHeight;
            if (camera.aspect !== width / height || canvas.width !== Math.floor(width * renderer.getPixelRatio())) {
                renderer.setSize(width, height, false);
                camera.aspect = width / height;
                camera.updateProjectionMatrix();
            }
            if(speed)clock+=Math.min(100,time-previous)*.001*Math.min(speed,3);
            previous=time;
            if(inside&&street)return street.draw(renderer,clock,keys);
            const haze=w.zones[0].dust
            ;(scene.background as T.Color).setHex(0x092236).lerp(tint.setHex(0x948574),haze)
            sun.intensity=2.6*(1-.92*haze)
            if (last < 0 || w.t - last >= (speed===100?32:8)) {
                terrain();
                last = w.t;
            }
            fly(keys,camera,controls)
            if(lastLOD<0||w.t-lastLOD>=6){
                const radius=w.stage<23?Math.max(6,camera.position.distanceTo(controls.target)*.62):
                    Math.sqrt(Math.max(0,11**2-camera.position.y**2))
                focusArea(w,controls.target.x,controls.target.z,radius,follow)
                lastLOD=w.t
            }

            for(const tile of tiles){
                const active=within(tile.userData.x,tile.userData.z,camera.position.x,camera.position.z,camera.position.y)
                if(active&&!tile.parent)scene.add(tile)
                if(!active&&tile.parent){scene.remove(tile);tile.geometry.dispose()}
            }
            for (const b of batches) {
                b.count = 0;
                b.userData.ids = [];
            }
            ids = [];
            let target: T.Vector3 | undefined;
            const living = new Set(w.life.map(a => a.id));
            for (const id of positions.keys())
                if (!living.has(id))
                    positions.delete(id);
            for (const a of w.life) {
                const { k, g, id } = a;
                const v = xyz(a.p), size = (.13 + g.size * .23) * (k === 8 || k === 9 ? 2 : 1);
                v.y = land(k) ? v.y + .1 : Math.max(v.y + .06, -.23);
                v.x += .13 * Math.sin(id);
                v.z += .13 * Math.cos(id);
                const pos = positions.get(id) ?? v.clone();
                pos.lerp(v, .23);
                positions.set(id, pos);
                if (follow === id || (!target && line === a.line))
                    target = pos;
                const begin = stems.count, first = leaves.count;
                if (plant(k)) {
                    plantBody(a,pos,part,stems,leaves)
                }
                else {
                    ids.push(id)
                    creature(a,pos,size,clock*1000,part,stems,bodies)
                }
                for (let i = begin; i < stems.count; i++)
                    stems.userData.ids[i] = id;
                for (let i = first; i < leaves.count; i++)
                    leaves.userData.ids[i] = id;
            }
            for(const c of w.far){
                const a=c.sample,v=xyz(a.p)
                v.y+=.15
                ids.push(a.id)
                const size=.09+Math.sqrt(c.count)*.045
                part(bodies,v,size,size,size,plant(a.k)?0x458b47:0xd9b483)
            }
            signals.count=0
            for(const c of w.citizens){
                if(!c.level)continue
                const v=xyz(c.p)
                v.y+=1.1+Math.sin(clock*2+c.id)*.08
                const r=c.pause?.22:.11
                part(signals,v,r,r*1.75,r,[0,0xff8c40,0x24ecff,0xffe25a][c.level],clock)
            }
            signals.instanceMatrix.needsUpdate=true
            if(signals.instanceColor)signals.instanceColor.needsUpdate=true
            if (w.stage >= 17) {
                const city = xyz(w.city);
                if (follow === -1)
                    target = city.clone().add(new T.Vector3(0, w.stage >= 23 ? 1.65 : .6, 0));
                for (let i = 1; i <= (w.stage >= 19 ? 19 : 5); i++) {
                    const v = city.clone(), h = .2 + (i % 5) * .09 * (w.stage >= 20 ? 3 : 1);
                    v.x += Math.cos(i * 2.4) * Math.sqrt(i) * .35;
                    v.z += Math.sin(i * 2.4) * Math.sqrt(i) * .35;
                    v.y += h / 2;
                    part(blocks, v, .34, h, .34, i % 3 ? 0xf3dec2 : 0xba5140);
                }
                if (w.stage >= 23) {
                    part(blocks, city.clone().add(new T.Vector3(0, 1, 0)), .52, 2, .52, 0x163652);
                    const pulse = Math.sin(clock * 3);
                    const joint = (x: number, y: number, z = 0) => city.clone().add(new T.Vector3(x, 2.2 + y + .04 * pulse, z));
                    const glow = 0x67ffe9;
                    part(blocks, joint(0, .39), .28, .42, .17, glow);
                    part(blocks, joint(0, .77), .26, .28, .23, glow);
                    part(blocks, joint(0, .79, .12), .23, .07, .02, 0x154160);
                    for (const side of [-1, 1]) {
                        part(blocks, joint(.09 * side, .04), .09, .32, .11, 0x38c7d9);
                        part(blocks, joint(.22 * side, .46), .08, .26, .1, glow, .45 * side);
                        part(blocks, joint(.31 * side, side > 0 ? .46 : .24), .07, .24, .08, glow, side > 0 ? -.35 + pulse * .48 : .24);
                    }
                }
            }
            ring.visible = !!target;
            if (target) {
                camera.position.add(target.clone().sub(controls.target));
                controls.target.copy(target);
                ring.position.copy(target);
                ring.position.y += .18;
            }
            for (const b of batches) {
                if(!b.count)continue
                b.instanceMatrix.clearUpdateRanges()
                b.instanceMatrix.addUpdateRange(0,b.count*16)
                b.instanceMatrix.needsUpdate = true
                if(b.instanceColor){
                    b.instanceColor.clearUpdateRanges()
                    b.instanceColor.addUpdateRange(0,b.count*3)
                    b.instanceColor.needsUpdate=true
                }
                b.boundingSphere = null;
            }
            controls.update();
            renderer.render(scene, camera);
        }
    };
}
