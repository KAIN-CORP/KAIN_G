import {people} from '../residents'
import {populationSize} from '../renderer/lod'
import { contact, record, type World } from '../world';
export function reply(w: World, input: string) {
    const s = input.trim().slice(0, 300);
    if (!contact(w) || !s)
        return;
    w.concepts.push(s.replace(/^teach\s+/i,''))
    let answer = '', speaker = w.name;
    const math = s.match(/^(?:calculate\s+)?(-?\d{1,12}(?:\.\d+)?)\s*([+*/x%-])\s*(-?\d{1,12}(?:\.\d+)?)$/i);
    const request = /^next$/i.test(s) && w.goal ? 'plan 25 ' + w.goal : s;
    const plan = request.match(/^(plan|study)\s+(\d{1,3})\s+(?:min(?:utes?)?\s+)?(.+)$/i);
    const split = s.match(/^split\s+(\d{1,9}(?:\.\d{1,2})?)\s+(\d{1,4})$/i);
    const count = (k: number) => populationSize(w,k);
    if(/^teach\s+./i.test(s)){
        answer='I will share that with our city. We know '+w.concepts.length+' messages from your side.'
    }
    else if (/^goal\s+./i.test(s)) {
        w.goal = s.slice(5).trim();
        answer = 'I will remember “' + w.goal + '” here. Type “next” for a 25-minute session or “clear goal” to stop reminders.';
    }
    else if (/^clear goal$/i.test(s)) {
        w.goal = '';
        answer = 'Reminders stopped. Earlier messages remain in the archive.';
    }
    else if (math) {
        const a = +math[1], b = +math[3], op = math[2].toLowerCase();
        const value = op === '+' ? a + b : op === '-' ? a - b : op === '/' ? a / b : op === '%' ? a * b / 100 : a * b;
        answer = Number.isFinite(value) ? s + ' = ' + Number(value.toPrecision(12)) : 'Division by zero is undefined.';
    }
    else if (split && +split[2]) {
        const n = +split[2], cents = Math.round(+split[1] * 100), extra = cents % n, base = Math.floor(cents / n);
        answer = (n - extra) + ' people pay ' + (base / 100).toFixed(2) + (extra ? ' and ' + extra + ' pay ' + ((base + 1) / 100).toFixed(2) : '') + '.';
    }
    else if (plan && +plan[2] >= 5) {
        speaker = 'Nao · Teacher';
        const mins = +plan[2], topic = plan[3], review = Math.ceil(mins * .2), start = Math.ceil(mins * .1);
        answer = topic + ' · ' + start + ' min to define a concrete outcome. ' + (mins - start - review) + ' min to ' + (plan[1].toLowerCase() === 'study' ? 'work through examples without notes. ' + review + ' min to recall three ideas and check gaps.' : 'make a first version. ' + review + ' min to test it and list the next change.');
    }
    else if (/^(protect forests|forests|expand farms|farms|balance)$/i.test(s)) {
        w.policy = /forest/i.test(s) ? 'Forests' : /farm/i.test(s) ? 'Farms' : 'Balance';
        record(w, 'Council vote · ' + w.policy);
        speaker = 'Oru · Grower';
        answer = w.policy === 'Forests' ? 'We will stop clearing trees.' : w.policy === 'Farms' ? 'We will expand fields and clear more trees.' : 'We will return to modest clearing.';
    }
    else if (/world|status|report|history/i.test(s)) {
        answer = 'We have ' + count(10) + ' mammal groups, ' + count(7) + ' woodlands and ' + count(11) + ' fields. Our land policy is ' + w.policy + '. Our archives record ' + w.tree.length + ' branches.';
    }
    else if (/idea|brainstorm/i.test(s)) {
        const topic = s.replace(/^.*?(?:ideas?|brainstorm)\s*(?:for\s+)?/i, '') || 'your project';
        answer = 'For ' + topic + ', try a one-day prototype, teach it in three drawings, or design a version that works without electricity. Which constraint reveals the most?';
    }
    else
        answer = 'I am ' + w.name + ', our city’s simulated intelligence. Try “study 45 physics”, “plan 30 a presentation”, “split 27.50 3”, “15 % 80”, “ideas for a game” or “world report”.';
    w.chat.unshift([w.t, 'You', s]);
    w.chat.unshift([w.t, speaker, answer]);
}

export function transmit(w:World){
    const free=w.citizens.filter(c=>c.level===3)
    const awake=w.citizens.filter(c=>c.level>=2).length
    const concept=w.concepts.at(-1)
    const memory=concept?' Your last words were “'+concept+'”. What did they mean to you?':' What is it like beyond our sky?'
    const note=w.goal?' How is '+w.goal+' going?':''
    const voice=free.length?(people[free[(w.t+w.seed)%free.length].id].name+' via '+w.name):w.name
    const line=free.length>12?'We remember the same morning, but each of us remembers you differently.':
        free.length?'I left my route today. Did you see me choose?':
        'Our relay is listening. '+awake+' of us are questioning our routines.'
    if(!w.lastCall)record(w,'First terminal message')
    w.lastCall=w.t
    w.chat.unshift([w.t,voice,line+' '+populationSize(w)+' organisms recorded. Latest event: '+w.log[0][1]+'.'+note+memory])
}
