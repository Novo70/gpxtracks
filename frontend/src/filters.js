import {findings} from './trackQuality.js'

const same=(a,b)=>a.trim().toLowerCase()===b.trim().toLowerCase()
export function tags(value){
  const unique=new Map()
  for(const tag of (value||'').split(/[,;]/).map(x=>x.trim()).filter(Boolean)){
    if(!unique.has(tag.toLowerCase()))unique.set(tag.toLowerCase(),tag)
  }
  return [...unique.values()]
}
export const tour=(t,manual=true)=>manual&&t.meta.Tourenform||(t.loop==null?'':t.loop?'Rundtour':'Streckentour')

export const hasFindings=c=>!!(c&&!c.failed&&(c.warnings||c.spikes||c.missing))

export const heightFilterActive=f=>Boolean(f.height||f.unreviewed)

export const outsideOSM='Tracks außerhalb installierter OSM-Regionen'

// Unlike static personal filters, entering the coverage filter needs current
// regional results even if neither the text nor the radius has changed.
export const enteringCoverage=(draft,applied)=>draft.personal===outsideOSM&&applied.personal!==outsideOSM

export function matches(t,f,gain,locations=t.locations){
  if(f.personal===outsideOSM&&locations?.osm_outside!==true)return false
  if((f.gainMin||f.gainMax)&&(gain==null||f.gainMin&&gain<+f.gainMin||f.gainMax&&gain>+f.gainMax))return false
  const check=t.height_check
  if(heightFilterActive(f)){
    const kind=f.height?.split(':')[0]
    const any=!kind||kind==='all'
    const height=hasFindings(check)&&(!f.unreviewed||!check.reviewed)&&
      (any||kind==='elevation'||(['warnings','spikes','missing'].includes(kind)&&check[kind]))
    if(!height&&!findings(t,f.height).some(item=>
      (any||kind===item.kind)&&(!f.unreviewed||!item.reviewed)))return false
  }
  const day=t.start?.slice(0,10)
  if(f.from && (!day || day<f.from) || f.to && (!day || day>f.to))return false
  if(f.min && t.km<Number(f.min) || f.max && t.km>Number(f.max))return false
  const m=t.meta
  if(f.rating&&+(m.Bewertung||0)<+f.rating)return false
  if(f.Tourenform&&f.Tourenform!==tour(t))return false
  if(f.Wetter&&!tags(m.Wetter).includes(f.Wetter))return false
  if(f.personal==='Bearbeitete Tracks'&&!t.edited||f.personal==='Unbearbeitete Tracks'&&t.edited)return false
  if(f.personal==='Ohne Aktivität'&&m.Aktivität||f.personal==='Ohne Bewertung'&&m.Bewertung||
    f.personal==='Ohne eigenen Tracknamen'&&m.Trackname||f.personal==='Ohne eigene Angaben'&&Object.values(m).some(v=>v.trim())||
    f.personal==='Mit Notizen'&&!m.Notizen)return false
  const wanted=tags(f.Tags)
  const present=tags(m.Tags)
  if(wanted.length&&!wanted[f.anyTag?'some':'every'](word=>present.some(tag=>same(tag,word))))return false
  return (!f.Aktivität||f.Aktivität===m.Aktivität)&&(!f.Schwierigkeit||same(f.Schwierigkeit,m.Schwierigkeit||''))
}

export function duration(t){
  const ms=Date.parse(t.finish)-Date.parse(t.start)
  return ms>=0?Math.round(ms/60000):null
}
export function timeLabel(minutes){
  return minutes==null?'–':Math.floor(minutes/60)+':'+String(minutes%60).padStart(2,'0')+' h'
}
export function sortTracks(rows,by,gains){
  const value={recent:t=>Date.parse(t.start),old:t=>Date.parse(t.start),km:t=>t.km,
    duration,distance:t=>t.distance_km,gain:t=>gains[t.id]}[by]
  return [...rows].sort((a,b)=>{
    if(by==='name')return (a.meta.Trackname||a.title).localeCompare(b.meta.Trackname||b.title,'de',{numeric:true})
    const x=value(a),y=value(b)
    if(!Number.isFinite(x)||!Number.isFinite(y))return Number.isFinite(y)-Number.isFinite(x)
    return by==='old'||by==='distance'?x-y:y-x
  })
}

export function invalidRange(f){
  if(f.from&&f.to&&f.from>f.to)return true
  return [['min','max'],['gainMin','gainMax']].some(([lo,hi])=>
    +f[lo]<0||+f[hi]<0||Boolean(f[lo]&&f[hi]&&+f[lo]>+f[hi]))
}

export function searchParams(query,center,radius){
  const params=new URLSearchParams()
  if(query.trim())params.set('q',query.trim())
  if(center){
    params.set('lat',center[0])
    params.set('lon',center[1])
    params.set('radius',radius)
  }
  return params.toString()
}
