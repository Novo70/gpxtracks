import React from 'react'
import {Polyline,CircleMarker,Tooltip} from './MapLayers'

export const trackBlue='#3388ff'
export const kind=t=>t.activity||'Ohne Aktivität'
export function colors(items){
  return new Map([['Ohne Aktivität','#596579'],...items.map(a=>[a.name,a.color])])
}

// Keep pointer movement out of App. Only the two affected list rows and
// the changed map lines need new markup as the pointer crosses tracks.
export function createHighlight(){
  let current=null
  const listeners=new Set()
  return {
    subscribe(fn){listeners.add(fn);return ()=>listeners.delete(fn)},
    read:()=>current,
    set(id){
      if(current===id)return
      current=id
      listeners.forEach(fn=>fn())
    }
  }
}

export function Overview({link,tracks,geometry,legend,open,pick}){
  return tracks.map(t=>geometry[t.id]&&<TourLine key={t.id+':'+pick}
    t={t} segments={geometry[t.id]} {...{link,legend,open,pick}}/>)
}

function TourLine({link,t,segments,legend,open,pick}){
    const state=React.useSyncExternalStore(link.subscribe,()=>{
      const id=link.read()
      return !id?'normal':id===t.id?'active':'muted'
    })
    const props={
      pathOptions:{color:state==='active'?trackBlue:legend.get(kind(t)),
        weight:state==='active'?8:4,opacity:state==='active'?1:state==='muted' ? .25 : .9,
        fillOpacity:state==='active' ? .8 : state==='muted' ? .1 : .3},
      front:state==='active',
      eventHandlers:{mouseover:()=>link.set(t.id),mouseout:()=>link.set(null),click:()=>{link.set(null);open(t)}},interactive:!pick,bubblingMouseEvents:false
    }
    const label=<Tooltip sticky>{t.meta.Trackname||t.title} · {t.start?.slice(0,10).split('-').reverse().join('.')||'Ohne Datum'} · {t.km.toLocaleString('de-DE',{maximumFractionDigits:2})} km</Tooltip>
    return <React.Fragment key={t.id+':'+pick}>
      <Polyline positions={segments} smoothFactor={2} {...props}>{label}</Polyline>
      {segments.map((s,i)=>s.length===1&&<CircleMarker key={i} center={s[0]} radius={4} {...props}>{label}</CircleMarker>)}
    </React.Fragment>
}
