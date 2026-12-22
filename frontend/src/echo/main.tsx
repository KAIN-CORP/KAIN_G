import { useState, useEffect, useRef } from 'react';
import { createRoot } from 'react-dom/client';
import { Orbit, Radio, Pause, Play, SlidersHorizontal, History, GitFork, Send, LocateFixed } from 'lucide-react';
import { create, step, stages, contact, kinds, regions, hazards, population, disaster, record, plant, type World } from './world';
import { reply } from './dialogue';
import { view } from './view';
import './style.css';
import {people, meet, routine, timeOfDay, warning, reachOut, invitation} from './residents';
const key = 'evolife.second-earth.v1';
function load(): World {
    try {
        const data = JSON.parse(localStorage.getItem(key) ?? 'null');
        if (data?.height?.length === 1024 && data?.zones?.length === 5)
            return data;
    }
    catch { }
    return create(42);
}
const w = load();
let speed = 1;
function App() {
    const canvas = useRef<HTMLCanvasElement>(null);
    const scene = useRef<ReturnType<typeof view> | null>(null);
    const [, refresh] = useState(0);
    const update = () => refresh(x => x + 1);
    const [panel, show] = useState(contact(w) ? 3 : 0);
    const [r, region] = useState(0), [k, kind] = useState(0);
    const [input, type] = useState(''), [tag, setTag] = useState(0);
    const [status, note] = useState('Autosave on');
    const [seed, setSeed] = useState(String(w.seed));
    const [branch, inspect] = useState(-1);
    const [inside,setInside]=useState(false);
    const inStreet=useRef(false);
    const [incoming,invite]=useState(false);
    const [person,setPerson]=useState(-1);
    const article=useRef<HTMLElement>(null);
    function streets(active:boolean){
        inStreet.current=active;
        scene.current?.street(active);
        setInside(active);
        setPerson(-1);
        if(active){
            speed=1;show(3);setTag(0);
            const fresh=reachOut(w);
            invite(fresh||w.chat[0]?.[2]===invitation);
            if(fresh)save();
        }
        else follow(-1);
    }
    function visit(i:number,question?:string){
        if(!contact(w))return;
        invite(false);
        scene.current?.watch(i);
        setPerson(i);
        show(3);
        meet(w,i,question);
        article.current?.scrollTo(0,0);
        save();update();
    }
    const zone = w.zones[r];
    function save() {
        try {
            localStorage.setItem(key, JSON.stringify(w));
            note('Saved locally · ' + w.t);
        }
        catch {
            note('Save failed · storage unavailable or full');
        }
    }
    function follow(id: number) { inStreet.current=false;scene.current?.street(false);setInside(false);setPerson(-1);scene.current?.follow(id); setTag(id); }
    useEffect(() => {
        try {
            scene.current = view(canvas.current!, w, follow,visit);
            if(contact(w))streets(true);
        }
        catch {
            note('WebGL unavailable · simulation active');
        }
        let previous = performance.now(), credit = 0, ui = 0, saved = w.t;
        function frame(time: number) {
            if (speed) {
                credit += Math.min(200, time - previous) * speed / 250;
                const started = performance.now();
                while (credit >= 1 && performance.now() - started < 15) {
                    const before = w.stage;
                    step(w);
                    credit--;
                    if (before === 22 && contact(w)) {
                        credit = 0;
                        streets(true);
                        save();
                        break;
                    }
                }
            }
            else
                credit = 0;
            previous = time;
            if(inStreet.current&&!contact(w))follow(-1);
            scene.current?.draw(time,speed);
            if (time - ui > 200) {
                ui = time;
                update();
            }
            if (w.t - saved >= 350) {
                save();
                saved = w.t;
            }
            requestAnimationFrame(frame);
        }
        requestAnimationFrame(frame);
        window.addEventListener('pagehide', save);
    }, []);
    function say(s: string) { reply(w, s); type(''); save(); update(); }
    const current = w.life.find(a => a.id === tag);
    const selected = w.tree[branch];
    const active = new Set(w.life.map(a => a.line));
    return <>
  <header><Orbit size={28}/><b>SECOND EARTH</b><small>EVOLIFE &nbsp; / &nbsp; {w.seed}</small>
   <span className="spacer"/><small>{status}</small><button onClick={save}>Save</button>{location.protocol !== 'file:' && <a href="/">Back to lab ↗</a>}
  </header>
  <main>
   <section>
    <canvas ref={canvas}/>
    {inside&&contact(w)?<div className="hud cityHud">
     <label>{warning(w)||'LIVE'} · {String(Math.floor(timeOfDay(w))).padStart(2,'0')}:{String(Math.floor(timeOfDay(w)%1*60)).padStart(2,'0')}</label>
     <h1>{person>=0?people[person].name:'Meridian Avenue'}</h1>
     <div>{person>=0?people[person].job+' · '+routine(w,person):'Select a passerby to meet them'}</div>
    </div>:<div className="hud">
     <label>EPOCH {String(w.stage + 1).padStart(2, '0')} / 24 &nbsp; • &nbsp; TICK {w.t.toLocaleString()}</label>
     <h1>{stages[w.stage]}</h1>
     <div>{w.life.length} organisms &nbsp; · &nbsp; {w.life.filter(a => plant(a.k)).length} plants &nbsp; · &nbsp; O₂ index {Math.round(w.oxygen * 100)}</div>
     {w.zones.map((z, i) => z.left > 0 && <p key={i}>{regions[i]} · {hazards[z.hazard]} · {z.left} ticks</p>)}
    </div>}
    <div className="dock">
     {inside&&person>=0&&<button onClick={()=>streets(true)}>Return to avenue ×</button>}
     {tag !== 0 && <button onClick={() => follow(0)}>Following {tag < 0 ? 'settlement' : current ? kinds[current.k] + ' #' + tag : 'lineage or last position'} ×</button>}
     <div className="row">
      <button aria-label={speed ? 'Pause' : 'Resume'} onClick={() => { speed = speed ? 0 : 1; update(); }}>{speed ? <Pause /> : <Play />}</button>
      {[1, 10, 100].map(n => <button key={n} className={speed === n ? 'on' : ''} onClick={() => { speed = n; update(); }}>{n}×</button>)}
      {contact(w)?<button onClick={()=>streets(!inside)}><LocateFixed /> {inside?'Planet':'Street'}</button>:<button disabled={w.stage < 17} onClick={() => follow(-1)}><LocateFixed /> City</button>}
     </div>
     <small>{inside?'Drag to look around · WASD to explore · Wheel to zoom':'Drag to orbit · Wheel to zoom · WASD / Q E to fly · Click to follow'}</small>
    </div>
   </section>
   <aside>
    <nav>{[History, SlidersHorizontal, GitFork, Radio].map((Icon, i) => <button key={i} className={panel === i ? 'on' : ''} onClick={() => show(i)}><Icon />{['History', 'World', 'Life', 'Contact'][i]}{i === 3 && contact(w) ? ' •' : ''}</button>)}</nav>
    <article ref={article}>
    {panel === 0 && <>
     <label>PLANETARY ARCHIVE</label><h2>World history</h2>
     <progress value={w.stage} max={23}/>
     <p>{w.stage < 23 ? 'Next milestone · ' + stages[w.stage + 1] : 'Civilization continues evolving.'}</p>
     {w.log.slice(0, 300).map(([t, s], i) => <div className="event" key={w.log.length - i}><small>{t}</small>{s}</div>)}
    </>}
    {panel === 1 && <>
     <label>INTERVENTIONS</label><h2>Environment</h2>
     <select aria-label="Region" value={r} onChange={e => region(+e.target.value)}>{regions.map((s, i) => <option key={s} value={i}>{s}</option>)}</select>
     {(['temp', 'rain', 'food'] as const).map((f, i) => <div key={f}><p>{['Temperature', 'Rainfall', 'Nutrients'][i]} · {zone[f]}</p><input type="range" min={i === 2 ? 0 : -1} max={i === 2 ? 2 : 1} step=".05" value={zone[f]} onChange={e => { zone[f] = +e.target.value; update(); }}/></div>)}
     <div className="wrap">{hazards.map((s, i) => <button key={i} onClick={() => disaster(w, r, i)}>{s}</button>)}<button onClick={() => disaster(w, r, -1)}>Avert</button></div>
     <h2>Population</h2>
     <select aria-label="Species" value={k} onChange={e => kind(+e.target.value)}>{kinds.map((s, i) => <option key={s} value={i}>{s} · {w.life.filter(a => a.k === i).length} globally</option>)}</select>
     <div className="wrap">{['Introduce', 'Remove', 'Boost', 'Cull'].map(s => <button key={s} onClick={() => { population(w, k, r, s); update(); }}>{s}</button>)}</div>
     <p>Interventions can change the sequence or end all life. Reintroduce lost groups to restore a food chain.</p>
     <label>NEW WORLD SEED</label><input type="number" value={seed} onChange={e => setSeed(e.target.value)}/>
     <button onClick={() => { if (confirm('Replace this Second Earth save and its conversations?')) {
            Object.assign(w, create(+seed));
            record(w, 'New world');
            save();
            location.reload();
        } }}>Restart world</button>
    </>}
    {panel === 2 && <>
     <label>{active.size} LIVING BRANCHES</label><h2>Tree of life</h2>
     {selected && <><p>{kinds[selected.k]} #{branch} · born {selected.born} · {active.has(branch) ? 'living' : 'lost'}</p>
     <p>Size {selected.g.size.toFixed(2)} · Cognition {selected.g.mind.toFixed(2)} · Heat {selected.g.heat.toFixed(2)}</p>
     {selected.parent >= 0 && <button onClick={() => inspect(selected.parent)}>↑ Parent #{selected.parent}</button>}
     {active.has(branch) && <button onClick={() => follow(w.life.find(a => a.line === branch)!.id)}>Follow</button>}</>}
     <p>Choose a living branch to trace its ancestry.</p>
     {[...active].sort((a, b) => b - a).map(i => <button className="branch" key={i} onClick={() => inspect(i)}>{kinds[w.tree[i].k]} #{i} <small>← {w.tree[i].parent < 0 ? 'origin' : w.tree[i].parent}</small></button>)}
    </>}
    {panel === 3 && <>
     <label>{contact(w) ? 'SIGNAL CONNECTED' : 'LISTENING FOR A SIGNAL'}</label>
     <h2>{contact(w) ? w.name + ' · City relay' : 'Across worlds'}</h2>
     <p>{contact(w) ? 'Local simulated council · ' + w.policy + ' policy. Messages stay in this save.' : 'A living civilization must develop computing and build its own AI. Try 100× to accelerate the search. Street view opens at first contact.'}</p>
     {contact(w) && <>
      {inside&&<div className="neighbors">
       {incoming&&<div className="incoming"><label>MIRA · INCOMING</label><p>{invitation}</p><button onClick={()=>visit(0)}>Answer Mira</button></div>}
       <select aria-label="Meet a resident" value={person} onChange={e=>visit(+e.target.value)}>
        <option disabled value={-1}>Meet a resident…</option>
        {people.map((p,i)=><option key={p.name} value={i}>{p.name} · {p.job}</option>)}
       </select>
       {person>=0&&<>
         <div className="wrap">{['Say hello','Your story','What changed?'].map(q=><button key={q} onClick={()=>visit(person,q)}>{q}</button>)}</div>
         <div>{w.chat.find(m=>m[1]===people[person].name+' · '+people[person].job)?.[2]}</div>
       </>}
      </div>}
      <form onSubmit={e => { e.preventDefault(); say(input); }}><input aria-label="Message" value={input} maxLength={300} placeholder="Study 45 astronomy" onChange={e => type(e.target.value)}/><button aria-label="Send"><Send /></button></form>
      <div className="wrap">{['Protect forests', 'Expand farms', 'World report', 'Plan 30 a demo', 'Split 50 3', 'Help'].map(s => <button key={s} onClick={() => say(s)}>{s}</button>)}</div>
      <p>{w.goal ? 'Shared goal · ' + w.goal : 'Type “goal learn guitar” to share a goal with the council.'}</p>
      {w.goal && <div className="wrap"><button onClick={() => say('Next')}>Plan next session</button><button onClick={() => say('Clear goal')}>Stop reminders</button></div>}
     </>}
     {w.chat.slice(0, 100).map(([t, n, s], i) => <div key={w.chat.length - i} className="msg"><label>{n} · {t}</label><div>{s}</div></div>)}
    </>}
    </article>
   </aside>
  </main>
 </>;
}
createRoot(document.getElementById('root')!).render(<App />);
