import {goals} from './awareness'
import {populationSize} from './renderer/lod'
import {contact, hazards, region, type World} from './world'

const names = ['Mira','Oru','Nao','Sol','Tavi','Kira','Remi','Zia','Ezra','Lea','Ari','Noor','Anya','Idris','Pia','Juno','Ravi','Sana','Elio','Liv','Yuri','Mae','Jai','Uma']
const jobs = ['Transit engineer','Grower','Teacher','Baker','Nurse','Musician']
const places = ['the station','the market','the library','the bakery','the clinic','the music hall']
const interests = [
 'I keep sketching a tram line through the old forest. I could save six minutes if we moved the stop.',
 'I kept seeds from the first fields. I want to see which ones still sprout.',
 'My class asked if the sky has another side. Now I have someone to ask.',
 'I leave the first loaf on the counter for the night shift. It’s always gone by seven.',
 'Our clinic has a roof garden. I go up there after a long shift to hear the birds.',
 'I’m recording the sounds of this street. Even the crossing lights have a beat.'
]
export const people = names.map((name,i)=>({name,job:jobs[i%6],place:places[i%6],interest:interests[i%6]}))
export const timeOfDay=(w:World)=> (8+(w.t-w.since)/50)%24
export const invitation='I can see a light moving above the avenue. Is someone there?'
export function reachOut(w:World){
 if(!contact(w)||w.chat.some(m=>m[1]==='Mira · Transit engineer'||m[2]===invitation))return false
 w.chat.unshift([w.t,'Mira · Incoming',invitation])
 return true
}
export function warning(w:World){
 const zone=w.zones[region(w.city)]
 return hazards[zone?.hazard] || hazards[w.zones[0].hazard] || ''
}
export function routine(w:World,i:number){
 const hour=timeOfDay(w), p=people[i]
 if(warning(w))return 'Seeking shelter'
 const mind=w.citizens[i]
 if(mind?.pause)return 'Why does this repeat?'
 if(mind?.level>=2)return goals[mind.goal]
 if(hour<6||hour>=21)return 'Heading home'
 if(hour>=12&&hour<14)return 'Taking a lunch break'
 if(hour>=17)return 'Meeting friends'
 if(i%6===1&&w.policy==='Forests')return 'Checking the tree nursery'
 return 'On shift at '+p.place
}
export function meet(w:World,i:number,question='Say hello'){
 if(!contact(w)||!people[i])return
 const p=people[i], speaker=p.name+' · '+p.job
 const visits=w.chat.filter(m=>m[1]===speaker).length
 const alert=warning(w)
 const text=question==='Your story'?p.interest:
 question==='What changed?'?alert?alert+' warning. We’re leaving the avenue. Can you help us from the World panel?':
 w.policy==='Forests'?'The council stopped clearing trees. We’re finding space for gardens between the buildings.':
 w.policy==='Farms'?'More land is going to crops. I miss the shade on my walk home.':
 'We have '+populationSize(w,11)+' fields right now. The council is trying to keep room for trees too.':
 visits?'You came back! '+(w.goal?'How is “'+w.goal+'” going?':'I’m '+routine(w,i).toLowerCase()+' today.'):
 'Can you hear me through the relay? I’m '+p.name+'. I work at '+p.place+'. '+p.interest
 w.chat.unshift([w.t,'You',question+' · '+p.name])
 w.chat.unshift([w.t,speaker,text])
}
