import { it, expect } from 'vitest';
import { create, step, stages, contact, disaster, population } from './world';
import { reply } from './dialogue';
it('preserves RNG, ancestry and population across a save', () => {
    const a = create(42);
    expect(a.life).toHaveLength(0);
    reply(a, 'Protect forests');
    expect(a.chat).toHaveLength(0);
    for (let i = 0; i < 120; i++)
        step(a);
    const b = JSON.parse(JSON.stringify(a));
    for (let i = 0; i < 100; i++) {
        step(a);
        step(b);
    }
    expect(JSON.stringify(a)).toEqual(JSON.stringify(b));
    a.tree.forEach((branch, i) => expect(branch.parent).toBeLessThan(i));
});
it('maintains Earth order and lets the council affect the future', () => {
    const a = create(42);
    while (!contact(a) && a.t < 2000)
        step(a);
    expect(a.log.map(x => x[1]).reverse().filter(x => stages.includes(x))).toEqual(stages);
    expect(a.life.some(x => [8, 9].includes(x.k))).toBe(false);
    expect(a.chat.length).toBeGreaterThan(0);
    const b = structuredClone(a);
    reply(a, 'Protect forests');
    reply(b, 'Expand farms');
    for (let i = 0; i < 120; i++) {
        step(a);
        step(b);
    }
    expect(a.life).not.toEqual(b.life);
    reply(a, 'goal learn guitar');
    reply(a, 'Next');
    expect(a.chat[0][2]).toContain('learn guitar');
    reply(a, '<script>alert(1)</script>');
    expect(a.chat[1][2]).toBe('<script>alert(1)</script>');
    reply(a, 'split 10 3');
    expect(a.chat[0][2]).toContain('3.34');
    population(a, 10, 0, 'Remove');
    expect(contact(a)).toBe(false);
}, 20000);
it('cancels regional hazards independently', () => {
    const a = create(2);
    disaster(a, 1, 2);
    disaster(a, 2, 3);
    disaster(a, 1, -1);
    step(a);
    expect(a.zones[1].left).toBe(0);
    expect(a.zones[2].left).toBe(54);
});

import {meet,reachOut,routine,warning} from './residents'
it('limits invitations to first contact and remembers residents across saves',()=>{
 const w=create(42)
 expect(reachOut(w)).toBe(false)
 while(!contact(w)&&w.t<2000)step(w)
 expect(reachOut(w)).toBe(true)
 expect(reachOut(w)).toBe(false)
 meet(w,0)
 const restored=JSON.parse(JSON.stringify(w))
 expect(reachOut(restored)).toBe(false)
 meet(restored,0)
 expect(restored.chat[0][2]).toContain('You came back')
 disaster(restored,0,2)
 expect(warning(restored)).toBe('Flood')
 expect(routine(restored,0)).toBe('Seeking shelter')
 meet(restored,0,'What changed?')
 expect(restored.chat[0][2]).toContain('Flood')
},20000)
