import {evolveFar,populationSize,type Cohort} from './renderer/lod';
import {transmit} from './ai-terminal';
import {blank,notice,reflect,type Citizen,type Mind} from './awareness';
import {niches,observed} from './milestones';
import {utility} from './behavior';
import {type Gene, type Base,inherit,distance} from './genome';
import {generate} from './terrain';
export const stages = ['Primordial sea', 'First cells', 'Photosynthesis', 'Great oxygenation', 'Complex cells', 'Multicellular life', 'Cambrian radiation', 'Land flora', 'Land animals', 'First forests', 'Age of giants', 'Mass extinction', 'Mammal radiation', 'Tools', 'Fire', 'Language', 'Agriculture', 'Settlements', 'Writing', 'Cities', 'Industry', 'Electricity', 'Computing', 'Artificial intelligence'];
export const kinds = ['Microbe', 'Phototroph', 'Eukaryote', 'Colony', 'Swimmer', 'Fern', 'Grazer', 'Tree', 'Marine giant', 'Land giant', 'Mammal', 'Grain'];
export const hazards = ['Meteor', 'Volcanic winter', 'Flood', 'Drought'];
export const regions = ['Global', 'Northwest', 'Northeast', 'Southwest', 'Southeast'];
export const N = 32;
export const clamp = (x: number) => Math.max(0, Math.min(1, x));
export const plant = (k: number) => [5, 7, 11].includes(k);
export const land = (k: number) => k >= 5 && k !== 8;
export type Life = {
    mind:Mind;
    id: number;
    k: number;
    p: number;
    g: Gene;
    line: number;
    energy: number;
    age: number;
};
type Branch = {
    origin:number; extinct?:number;
    parent: number;
    k: number;
    g: Gene;
    born: number;
};
type Zone = {
    dust:number; temp: number;
    rain: number;
    food: number;
    hazard: number;
    left: number;
};
const zone = (): Zone => ({ dust:0,temp: 0, rain: 0, food: 1, hazard: -1, left: 0 });
const initial = () => ({
    revision:0,far:[] as Cohort[],lodRandom:1,concepts:[] as string[], first:[0,0,0,0],pulses:[0,0,0,0,0],citizens:[] as Citizen[],
    stats:{large:0,small:0,largeLeft:0,smallLeft:0,peak:0,cleared:0,crops:0},
    seed: 0, random: 0, t: 0, stage: 0, since: 0, oxygen: 0, knowledge: 0, serial: 0, city: -1, stress: 0,
    height: [] as number[], zones: regions.map(zone), life: [] as Life[], tree: [] as Branch[],
    log: [] as [
        number,
        string
    ][], chat: [] as [
        number,
        string,
        string
    ][], policy: 'Balance', name: '', lastCall: 0, goal: '',
});
export type World = ReturnType<typeof initial>;
function rand(w: World) {
    w.random = (Math.imul(w.random, 1664525) + 1013904223) >>> 0;
    return w.random / 4294967296;
}
function pick<T>(w: World, a: T[]) { return a[Math.floor(rand(w) * a.length)]; }
export function create(seed: number) {
    const w = initial();
    w.random = w.seed = seed >>> 0;
    w.lodRandom=w.seed
    w.name = pick(w, ['Iri', 'Aro', 'Eli', 'Una']) + pick(w, ['on', 'va', 'sa', 'mir']);
    generate(w,rand);
    record(w, stages[0]);
    return w;
}
export function record(w: World, s: string) { w.log.unshift([w.t, s]); }
export function region(p: number) { return 1 + Number(p % N >= 16) + 2 * Number(p >= 512); }
export function weather(w: World, p: number) {
    const a = w.zones[0], b = w.zones[region(p)];
    const active = (i: number) => a.hazard === i || b.hazard === i;
    const dust=Math.max(a.dust,b.dust)
    const heat = clamp(.85 - Math.abs(Math.floor(p / N) - 16) * .035 - w.height[p] * .06 + .09 * Math.sin(w.t / 65) + a.temp + b.temp - dust*.52);
    const water = clamp(.55 + .24 * Math.sin(p % N * .4 + w.t / 110) + a.rain + b.rain + (active(2) ? 1 : active(3) ? -1 : 0));
    return { heat, water,dust, food: a.food * b.food, impact:dust>.45 };
}
function near(w: World, p: number) {
    const x = Math.max(0, Math.min(31, p % N + pick(w, [-1, 0, 1])));
    return x + N * Math.max(0, Math.min(31, Math.floor(p / N) + pick(w, [-1, 0, 1])));
}
function birth(w: World, k: number, p: number, parent?: Life, env?:ReturnType<typeof niches>,counts?:Life[][]) {
    const old = parent?.g;
    const mutate = (x: number) => clamp(x + (rand(w) - .5) * .19);
    const burst=env?.stable&&env.forms<9&&k>=3&&k<=4;
    const base: Base = {
        heat: mutate(old?.heat ?? .5), water: mutate(old?.water ?? .5),
        size:mutate(old?.size??.24), mind:mutate(old?.mind??0),
        legs:!old||burst||rand(w)<.045?pick(w,[2,4,6,8]):old.legs,
        branches:!old||rand(w)<.08?pick(w,[2,3]):old.branches,
        meat:k>=3&&(burst?rand(w)<.28:rand(w)<.018?!old?.meat:!!old?.meat),
        bilateral:burst?rand(w)<.7:old?.bilateral??false
    };
    const g=inherit(old,base,()=>rand(w),burst||w.stage===11?.16:.065);
    if(env&&counts){
        // Keep the more competitive of two sibling variants when large prey are plentiful.
        if(old&&(k===4||k===6)&&env.room>.23&&counts[7].length>8&&w.stage<=10&&!w.stats.peak){
            g.size=Math.max(g.size,mutate(old.size))
            g.metabolism=Math.max(g.metabolism,mutate(old.metabolism))
        }
        const next=env.classify(k,g)
        if(next!==k&&(k===8||k===9||counts[next].length< (next===7?90:55))){
            if(land(next)!==land(k)){
                const shore=sites(w,next).filter(q=>Math.abs(w.height[q])<.45)
                if(shore.length)p=pick(w,shore)
            }
            if(land(next)===(w.height[p]>0))k=next
        }
    }
    const changed=parent?.k!==k
    let line = parent?.line ?? -1;
    const ancestor = w.tree[line]?.g;
    if(changed||distance(g,ancestor,p,w.tree[line].origin)>1.35){
        w.tree.push({parent:line,k,g,born:w.t,origin:p})
        line=w.tree.length-1
    }
    const a = { mind:blank(),k, p, g, line, id: ++w.serial, energy: 3, age: 0 };
    w.life.push(a);
    return a;
}
function sites(w: World, k: number, r = 0) {
    return w.height.flatMap((h, p) => (h > 0) === land(k) && (!r || region(p) === r) ? [p] : []);
}
function bodyCount(w:World,large:boolean){
    const match=(a:Life)=>large?a.g.size>.7:a.g.size<.42
    return w.life.filter(match).length+w.far.reduce((n,c)=>n+(match(c.sample)?c.count:0),0)
}
export function disaster(w: World, r: number, i: number) {
    const z = w.zones[r];
    notice(w,r)
    z.hazard = i;
    if(!r&&i<0&&w.stage===10)w.stats.peak=0
    z.dust=i===0?1:i===1?.76:0
    if(!r&&w.stage===10&&z.dust>.5){
        w.stats.large=bodyCount(w,true)
        w.stats.small=bodyCount(w,false)
        w.stats.peak=z.dust
    }
    z.left = i < 0 ? 0 : 55;
    record(w, regions[r] + ' · ' + (hazards[i] ?? 'Hazard averted'));
}
export function population(w: World, k: number, r: number, action: string) {
    notice(w,r)
    const distant=w.far.filter(c=>c.sample.k===k&&(!r||region(c.sample.p)===r))
    for(const c of distant){
        if(action==='Remove')c.count=0
        if(action==='Cull')c.count=Math.floor(c.count/2)
        if(action==='Boost')c.count+=3
    }
    w.far=w.far.filter(c=>c.count)
    const local = w.life.filter(a => a.k === k && (!r || region(a.p) === r));
    if (action === 'Remove' || action === 'Cull') {
        const gone = new Set(local.slice(0, action === 'Remove' ? local.length : Math.ceil(local.length / 2)));
        w.life = w.life.filter(a => !gone.has(a));
    }
    else {
        const places = sites(w, k, r);
        if (!places.length || (!local.length && action === 'Boost'))
            return;
        for (let i = 0; i < 12; i++)
            birth(w, k, pick(w, places), pick(w, local));
    }
    const living=new Set([...w.life.map(a=>a.line),...w.far.map(c=>c.sample.line)])
    for(const a of [...local,...distant.map(c=>c.sample)])if(!living.has(a.line))w.tree[a.line].extinct=w.t
    record(w, regions[r] + ' · ' + action + ' ' + kinds[k]);
}
function advance(w: World) {
    w.stage++;
    w.since = w.t;
    w.knowledge = 0;
    record(w, stages[w.stage]);
}
export function contact(w: World) {
    return w.stage>=23&&populationSize(w,10)>0;
}
function evolve(w: World, groups: Life[][]) {
    const s = w.stage;
    if(s===0){
        w.stress+=rand(w)*w.zones[0].food*w.height.filter(h=>h<0).length/1024
        if(w.stress>3){
            const ocean=sites(w,0)
            for(let i=0;i<14;i++)birth(w,0,pick(w,ocean))
            w.stress=0;advance(w)
        }
    }else if(s<10){
        if(observed(w,groups))advance(w)
    }
    else if (s === 10) {
        w.stress += (groups[8].length + groups[9].length) * rand(w);
        if (w.stress > 2400&&!w.stats.peak) {
            disaster(w, 0, 0);
            w.stress = 0;
        }
        if (w.stats.peak>.5 && w.stats.large>0 && w.stats.largeLeft<w.stats.large*.42 && (groups[8].length+groups[9].length===0 || (w.zones[0].dust<.6 && groups[8].length+groups[9].length<=w.stats.large*.05)))
            advance(w);
    }
    else if (s === 11) {
        if (!w.zones[0].left && groups[5].length + groups[7].length > 15 && groups[10].length>=6)
            advance(w);
    }
    else if (s < 23) {
        const thinkers = groups[10].filter(a => a.g.mind > .45 && a.energy > 2);
        if (!thinkers.length)
            return;
        const founder = pick(w, thinkers);
        w.knowledge += founder.g.mind * Math.sqrt(thinkers.length) * rand(w);
        const harvest=groups[11].reduce((sum,a)=>sum+a.g.growth,0)
        const cooperation=thinkers.reduce((sum,a)=>sum+a.g.social,0)
        const resources=groups[7].length+groups[5].length
        const infrastructure=[1,resources/70,cooperation/7,resources/120,harvest/24,cooperation/6,harvest/55,resources/95,w.zones[0].food,cooperation/10,founder.g.mind]
        w.knowledge-=.12
        if (!infrastructure[s-12]||w.knowledge*Math.min(1,infrastructure[s-12]) < 32 + s * 1.4)
            return;
        if (s === 15) {
            const crop=groups[5].reduce<Life|undefined>((best,a)=>!best||a.g.growth+a.g.light>best.g.growth+best.g.light?a:best,undefined)
            const plots=groups[7].slice(0,8)
            if(!crop||!plots.length)return
            w.city=founder.p
            for(const plot of plots){
                birth(w,11,plot.p,crop)
                w.stats.cleared++;w.stats.crops++
            }
            w.life=w.life.filter(a=>!plots.includes(a))
            w.far=w.far.filter(c=>!plots.includes(c.sample)||--c.count>0)
            for(const plot of plots)if(!w.life.some(a=>a.line===plot.line)&&!w.far.some(c=>c.sample.line===plot.line))w.tree[plot.line].extinct=w.t
            record(w,'Deforestation · '+plots.length+' plots cultivated from fern #'+crop.line)
        }
        if (s >= 16 && groups[11].length < 4)
            return;
        advance(w);
        if (contact(w))
            transmit(w);
    }
    else if (contact(w) && w.t - w.lastCall >= 600 || (contact(w)&&w.first[3]===w.t-1))
        transmit(w);
}
export function step(w: World) {
    w.t++;
    if (w.t % 25 === 0) {
        const p = Math.floor(rand(w) * N * N), q = near(w, p);
        const d = (w.height[p] - w.height[q]) * .06;
        w.height[p] -= d;
        w.height[q] += d;
    }
    for(const z of w.zones)z.dust*=.949
    evolveFar(w)
    if(w.stage===23&&!w.life.length){
        reflect(w)
        if(contact(w)&&(w.t-w.lastCall>=600||w.first[3]===w.t-1))transmit(w)
        for(const z of w.zones)if(z.left&&!--z.left)z.hazard=-1
        return
    }
    const groups = kinds.map(() => [] as Life[]);
    const cells = Array.from({ length: N * N }, () => [] as Life[]);
    for (const a of w.life) {
        groups[a.k].push(a);
        cells[a.p].push(a);
    }
    if(w.far.length)w.oxygen=clamp(w.oxygen+.00012*w.far.reduce((n,c)=>n+(c.sample.k===1?c.count*(1-weather(w,c.sample.p).dust):0),0))
    w.oxygen = clamp(w.oxygen + .00012 * groups[1].reduce((sum,a)=>sum+(1-weather(w,a.p).dust)*(.7+a.g.photosynthesis),0) - .0002);
    if(w.stage<23)for(const c of w.far)groups[c.sample.k].push(c.sample)
    const env=niches(w,groups)
    let cleared = 0;
    for (const a of [...w.life]) {
        if (a.energy <= 0)
            continue;
        const { k, p, g } = a, flora = plant(k), mobile = !flora && k >= 4;
        const c = weather(w, p);
        const fit = 1 - Math.abs(g.heat - c.heat) * .75 - (land(k) ? Math.abs(g.water - c.water) * .55 : 0);
        const crowd = cells[p].filter(b => b.k === k).length;
        const cap = flora ? 160 : k === 10 ? 115 : 68;
        let food = c.food * (flora ? .55 + c.water : 1);
        if (flora && k !== 7 && cells[p].some(b => b.k === 7))
            food *= .35;
        if (mobile) {
            const prey = (b: Life) => b.energy > 0 && b.k !== k && (g.meat ? !plant(b.k) && b.k >= 4 && b.g.size <= g.size : land(k) ? plant(b.k) : b.k < 4);
            const q = near(w, p);
            if (!a.mind.pause&&!c.impact && (w.height[q] > 0) === land(k) && (utility(a,cells[q],prey)>utility(a,cells[p],prey) || rand(w) < .32))
                a.p = q;
            const meal = cells[a.p].find(prey);
            food *= .67;
            if (meal) {
                meal.energy -= .9;
                food += 1.2;
            }
            if (k === 10)
                food += g.mind * .48;
        }
        if (w.stage >= 16 && groups[10].length) {
            if (k === 11)
                food += w.policy === 'Farms' ? .85 : .45;
            if (k === 7 && w.policy !== 'Forests' && rand(w) < (w.policy === 'Farms' ? .018 : .003)) {
                a.energy = 0;
                cleared++;w.stats.cleared++;
                if (groups[11].length < 120 && groups[11].length)
                    {birth(w, 11, p, pick(w, groups[11]));w.stats.crops++}
                continue;
            }
        }
        if(flora||k===1)food*=1-c.dust*.99
        if(flora)food*=.7+g.growth*.46+g.light*.2
        if(k<4&&w.oxygen>.25)food*=.68+Math.min(.64,g.aerobic*4)
        if(k===1)food+=g.photosynthesis*.55
        if(k===4&&env.vacant>.3)food*=.8+g.landMotion
        if(mobile&&env.room>.23&&groups[7].length>=9&&w.stage<=10&&!w.stats.peak)
            food+=env.room*(g.size*.72+g.metabolism*.55)
        a.age++;
        a.energy += fit * food - .24 - .09 * g.size - .11 * (crowd - 1) - groups[k].length / cap * .31;
        if(c.dust>.02){
            const demand=(.3+g.metabolism)*g.size**3
            a.energy+=c.dust*(.81*g.generalist-12*demand-.17)
        }
        if ((w.height[p] > 0) !== land(k) || a.age > 60 + g.lifespan*120 || rand(w) < .004)
            a.energy = 0;
        if (a.energy >= 4 && (groups[k].length < cap || (w.stage<11&&rand(w)<.08))) {
            let q = near(w, a.p); if(flora)for(let n=1;n<g.dispersal*4;n++)q=near(w,q);
            if ((w.height[q] > 0) === land(k) && cells[q].length < 5) {
                birth(w,k,q,a,env,groups);
                a.energy -= 2;
            }
        }
        a.energy = Math.min(6, a.energy);
    }
    if (cleared && (!w.log.length || !w.log[0][1].includes('Deforestation')))
        record(w, 'Deforestation · woodland cleared for farms');
    w.life = w.life.filter(a => a.energy > 0);
    if(w.stage<23&&w.far.length){
        // One candidate migrant per successful lineage, independent of group size.
        for(const c of w.far){
            const a=c.sample
            if(c.food<2||rand(w)>.11)continue
            const next=env.classify(a.k,a.g)
            const q=near(w,a.p)
            if((w.height[q]>0)!==land(a.k)||groups[next].length>=85)continue
            if(next!==a.k||groups[a.k].length<25)birth(w,a.k,q,a,env,groups)
        }
    }
    const alive = kinds.map(() => [] as Life[]);
    for (const a of w.life)
        alive[a.k].push(a);
    if(w.stage<23)for(const c of w.far)alive[c.sample.k].push(c.sample)
    groups.forEach((g, k) => { if (g.length && !alive[k].length && !populationSize(w,k))
        record(w, kinds[k] + ' extinct'); });
    const extant=new Set(w.life.map(a=>a.line))
    for(const c of w.far)extant.add(c.sample.line)
    for(const group of groups)for(const a of group)if(!extant.has(a.line))w.tree[a.line].extinct=w.t
    if(w.stage===10&&w.stats.peak){
        w.stats.largeLeft=bodyCount(w,true)
        w.stats.smallLeft=bodyCount(w,false)
    }
    evolve(w, alive);reflect(w)
    for (const z of w.zones)
        if (z.left && !--z.left)
            z.hazard = -1;
}
