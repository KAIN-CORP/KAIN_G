export const stages = ['Primordial sea', 'First cells', 'Photosynthesis', 'Great oxygenation', 'Complex cells', 'Multicellular life', 'Cambrian radiation', 'Land flora', 'Land animals', 'First forests', 'Age of giants', 'Mass extinction', 'Mammal radiation', 'Tools', 'Fire', 'Language', 'Agriculture', 'Settlements', 'Writing', 'Cities', 'Industry', 'Electricity', 'Computing', 'Artificial intelligence'];
export const kinds = ['Microbe', 'Phototroph', 'Eukaryote', 'Colony', 'Swimmer', 'Fern', 'Grazer', 'Tree', 'Marine giant', 'Land giant', 'Mammal', 'Grain'];
export const hazards = ['Meteor', 'Volcanic winter', 'Flood', 'Drought'];
export const regions = ['Global', 'Northwest', 'Northeast', 'Southwest', 'Southeast'];
export const N = 32;
export const clamp = (x: number) => Math.max(0, Math.min(1, x));
export const plant = (k: number) => [5, 7, 11].includes(k);
export const land = (k: number) => k >= 5 && k !== 8;
type Gene = {
    heat: number;
    water: number;
    size: number;
    mind: number;
    legs: number;
    branches: number;
    meat: boolean;
    bilateral: boolean;
};
export type Life = {
    id: number;
    k: number;
    p: number;
    g: Gene;
    line: number;
    energy: number;
    age: number;
};
type Branch = {
    parent: number;
    k: number;
    g: Gene;
    born: number;
};
type Zone = {
    temp: number;
    rain: number;
    food: number;
    hazard: number;
    left: number;
};
const zone = (): Zone => ({ temp: 0, rain: 0, food: 1, hazard: -1, left: 0 });
const initial = () => ({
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
    w.name = pick(w, ['Iri', 'Aro', 'Eli', 'Una']) + pick(w, ['on', 'va', 'sa', 'mir']);
    w.height = Array(N * N).fill(0);
    for (const scale of [16, 8, 4, 2]) {
        const m = N / scale + 1, noise = Array.from({ length: m * m }, () => rand(w) - .5);
        w.height = w.height.map((h, p) => {
            const x = p % N / scale, y = Math.floor(p / N) / scale, i = Math.floor(x) + m * Math.floor(y);
            const mix = (j: number) => noise[j] + (noise[j + 1] - noise[j]) * (x % 1);
            return h + (mix(i) + (mix(i + m) - mix(i)) * (y % 1)) * Math.sqrt(scale);
        });
    }
    const mean = w.height.reduce((a, b) => a + b) / N / N;
    w.height = w.height.map((h, p) => h - mean + 1.7 - Math.hypot(p % N - 16, Math.floor(p / N) - 16) * .135);
    record(w, stages[0]);
    return w;
}
export function record(w: World, s: string) { w.log.unshift([w.t, s]); }
export function region(p: number) { return 1 + Number(p % N >= 16) + 2 * Number(p >= 512); }
export function weather(w: World, p: number) {
    const a = w.zones[0], b = w.zones[region(p)];
    const active = (i: number) => a.hazard === i || b.hazard === i;
    const heat = clamp(.85 - Math.abs(Math.floor(p / N) - 16) * .035 - w.height[p] * .06 + .09 * Math.sin(w.t / 65) + a.temp + b.temp - (active(1) || active(0) ? .5 : 0));
    const water = clamp(.55 + .24 * Math.sin(p % N * .4 + w.t / 110) + a.rain + b.rain + (active(2) ? 1 : active(3) ? -1 : 0));
    return { heat, water, food: a.food * b.food * (active(0) ? .22 : 1), impact: active(0) };
}
function near(w: World, p: number) {
    const x = Math.max(0, Math.min(31, p % N + pick(w, [-1, 0, 1])));
    return x + N * Math.max(0, Math.min(31, Math.floor(p / N) + pick(w, [-1, 0, 1])));
}
function birth(w: World, k: number, p: number, parent?: Life) {
    const old = parent?.g;
    const mutate = (x: number) => clamp(x + (rand(w) - .5) * .19);
    const changed = parent?.k !== k;
    const g: Gene = {
        heat: mutate(old?.heat ?? .5), water: mutate(old?.water ?? .5),
        size: k === 8 || k === 9 ? Math.max(.8, mutate(changed ? .95 : old!.size)) : Math.min(.74, mutate(changed ? .33 : old!.size)),
        mind: mutate(old?.mind ?? 0), legs: changed || rand(w) < .06 ? pick(w, [2, 4, 6, 8]) : old!.legs,
        branches: changed || rand(w) < .08 ? pick(w, [2, 3]) : old!.branches,
        meat: k >= 4 && (changed ? rand(w) < .18 : rand(w) < .025 ? !old!.meat : old!.meat),
        bilateral: k >= 4 || rand(w) < .45
    };
    let line = parent?.line ?? -1;
    const ancestor = w.tree[line]?.g;
    if (changed || Math.abs(g.heat - ancestor.heat) + Math.abs(g.water - ancestor.water) + Math.abs(g.mind - ancestor.mind) + Math.abs(g.size - ancestor.size) > .56) {
        w.tree.push({ parent: line, k, g, born: w.t });
        line = w.tree.length - 1;
    }
    const a = { k, p, g, line, id: ++w.serial, energy: 3, age: 0 };
    w.life.push(a);
    return a;
}
function sites(w: World, k: number, r = 0) {
    return w.height.flatMap((h, p) => (h > 0) === land(k) && (!r || region(p) === r) ? [p] : []);
}
export function disaster(w: World, r: number, i: number) {
    const z = w.zones[r];
    z.hazard = i;
    z.left = i < 0 ? 0 : 55;
    record(w, regions[r] + ' · ' + (hazards[i] ?? 'Hazard averted'));
}
export function population(w: World, k: number, r: number, action: string) {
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
    record(w, regions[r] + ' · ' + action + ' ' + kinds[k]);
}
function advance(w: World) {
    w.stage++;
    w.since = w.t;
    w.knowledge = 0;
    record(w, stages[w.stage]);
}
export function contact(w: World) {
    return w.stage >= 23 && w.life.some(a => a.k === 10);
}
function signal(w: World) {
    w.lastCall = w.t;
    const checkIn = w.goal ? ' How is your goal going — ' + w.goal + '? Type “next” to plan a session.' : ' I can help you plan, study or calculate.';
    w.chat.unshift([w.t, w.name, 'We count ' + w.life.filter(a => plant(a.k)).length + ' stands of vegetation. Should we protect forests or expand farms?' + checkIn]);
}
function evolve(w: World, groups: Life[][]) {
    const s = w.stage;
    const radiation = (k: number, from: number, count = 12) => {
        const parents = groups[from].filter(a => a.energy > 2.5 && a.age > 2);
        if (!parents.length || rand(w) > Math.min(.32, parents.length * .012))
            return false;
        const spots = sites(w, k);
        if (!spots.length)
            return false;
        for (let i = 0; i < count; i++)
            birth(w, k, pick(w, spots), pick(w, parents));
        return true;
    };
    if (!s) {
        if (rand(w) < .03) {
            population(w, 0, 0, 'Introduce');
            advance(w);
        }
    }
    else if (s === 1) {
        if (radiation(1, 0))
            advance(w);
    }
    else if (s === 2) {
        if (w.oxygen > .25)
            advance(w);
    }
    else if (s <= 9) {
        const [k, from] = [[2, 1], [3, 2], [4, 3], [5, 1], [6, 4], [7, 5], [8, 4]][s - 3];
        if (s === 7 && !groups[5].length)
            return;
        if (s === 9 && (!groups[6].length || groups[7].length < 10))
            return;
        if (radiation(k, from, 20)) {
            if (s === 9)
                for (let i = 0; i < 20; i++)
                    birth(w, 9, pick(w, sites(w, 9)), pick(w, groups[6]));
            advance(w);
        }
    }
    else if (s === 10) {
        w.stress += (groups[8].length + groups[9].length) * rand(w);
        if (w.stress > 2400) {
            disaster(w, 0, 0);
            w.stress = 0;
        }
        if (!groups[8].length && !groups[9].length)
            advance(w);
    }
    else if (s === 11) {
        if (!w.zones[0].left && groups[5].length + groups[7].length > 15 && radiation(10, 6, 28))
            advance(w);
    }
    else if (s < 23) {
        const thinkers = groups[10].filter(a => a.g.mind > .45 && a.energy > 2);
        if (!thinkers.length)
            return;
        const founder = pick(w, thinkers);
        w.knowledge += founder.g.mind * Math.sqrt(thinkers.length) * rand(w);
        if (w.knowledge < 45 + s * 2)
            return;
        if (s === 15) {
            if (!radiation(11, 5))
                return;
            w.city = founder.p;
        }
        if (s >= 16 && groups[11].length < 4)
            return;
        advance(w);
        if (contact(w))
            signal(w);
    }
    else if (contact(w) && w.t - w.lastCall >= 600)
        signal(w);
}
export function step(w: World) {
    w.t++;
    if (w.t % 25 === 0) {
        const p = Math.floor(rand(w) * N * N), q = near(w, p);
        const d = (w.height[p] - w.height[q]) * .06;
        w.height[p] -= d;
        w.height[q] += d;
    }
    const groups = kinds.map(() => [] as Life[]);
    const cells = Array.from({ length: N * N }, () => [] as Life[]);
    for (const a of w.life) {
        groups[a.k].push(a);
        cells[a.p].push(a);
    }
    w.oxygen = clamp(w.oxygen + .00012 * groups[1].length - .0002);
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
            if (!c.impact && (w.height[q] > 0) === land(k) && (cells[q].some(prey) || rand(w) < .42))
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
                cleared++;
                if (groups[11].length < 120 && groups[11].length)
                    birth(w, 11, p, pick(w, groups[11]));
                continue;
            }
        }
        a.age++;
        a.energy += fit * food - .24 - .09 * g.size - .11 * (crowd - 1) - groups[k].length / cap * .31;
        if (c.impact) {
            if (g.size > .68 || p % 4 !== 0)
                a.energy -= g.size ** 3 * 12;
            else
                a.energy = Math.max(1, a.energy);
        }
        if ((w.height[p] > 0) !== land(k) || a.age > 85 + g.size * 80 || rand(w) < .004)
            a.energy = 0;
        if (a.energy >= 4 && groups[k].length < cap) {
            const q = near(w, a.p);
            if ((w.height[q] > 0) === land(k) && cells[q].length < 5) {
                birth(w, k, q, a);
                a.energy -= 2;
            }
        }
        a.energy = Math.min(6, a.energy);
    }
    if (cleared && (!w.log.length || !w.log[0][1].includes('Deforestation')))
        record(w, 'Deforestation · woodland cleared for farms');
    w.life = w.life.filter(a => a.energy > 0);
    const alive = kinds.map(() => [] as Life[]);
    for (const a of w.life)
        alive[a.k].push(a);
    groups.forEach((g, k) => { if (g.length && !alive[k].length)
        record(w, kinds[k] + ' extinct'); });
    evolve(w, alive);
    for (const z of w.zones)
        if (z.left && !--z.left)
            z.hazard = -1;
}
