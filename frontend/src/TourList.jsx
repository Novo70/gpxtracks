import React,{useEffect,useState} from 'react'
import {tour,duration,timeLabel} from './filters.js'
import {QualityBadges} from './QualityReview'
import {qualityLabels,hoursFor} from './trackQuality.js'
import {HeightBadge} from './HeightCheck'
import {kind} from './Overview'
import Icon from './Icon'

export function useGains(api,results,settings){
  const [values,set]=useState({})
  const [failed,fail]=useState(false)
  const revisions=results.map(t=>t.id+':'+t.revision).join(',')
  useEffect(()=>{
    if(!revisions)return
    const controller=new AbortController()
    let timer
    async function read(){
      try{
        const data=await api('gains',{signal:controller.signal})
        if(controller.signal.aborted)return
        set(data);fail(false)
        if(results.some(t=>!Object.hasOwn(data,t.id)))timer=setTimeout(read,3000)
      }catch{
        if(!controller.signal.aborted){fail(true);timer=setTimeout(read,15000)}
      }
    }
    read()
    return ()=>{clearTimeout(timer);controller.abort()}
  },[api,revisions,settings])
  return [values,failed]
}
const labels={from:'Von',to:'Bis',min:'Ab km',max:'Bis km',gainMin:'Aufstieg ab',gainMax:'Aufstieg bis',
  Tags:'Stichwörter',anyTag:'ODER',rating:'Sterne ab',personal:'Angaben',unreviewed:'Ungeprüft',height:'Trackprüfung'}
const heights={...qualityLabels,elevation:'Höhenauffälligkeiten',warnings:'Messreihen',spikes:'Einzelwerte',all:'Auffälligkeiten',missing:'Lücken'}
export function Chips({values,remove,busy}){
  return <div className="chips">{Object.entries(values).filter(([,v])=>v).map(([k,v])=>{
    const value=k==='height'?(heights[v]||'über '+hoursFor(v)+' h'):['from','to'].includes(k)?v.split('-').reverse().join('.'):v
    const label=['q','radius'].includes(k)?value:(labels[k]||k)+(v===true?'':' · '+value)
    return <button key={k} type="button" disabled={busy} onClick={()=>remove(k)} aria-label={label+' entfernen'}>{label} ×</button>
  })}</div>
}
const weekday=new Intl.DateTimeFormat('de-DE',{weekday:'short'})
const kmFormat=new Intl.NumberFormat('de-DE',{maximumFractionDigits:2})
export function TourList({list,gains,...props}){
  return <div className="list" onMouseLeave={()=>props.link.set(null)}>
    {list.map(t=><TourRow key={t.id} t={t} gain={gains[t.id]} {...props}/>)}
  </div>
}
function TourRow({t,gain,selected,open,busy,current,legend,link,qualityFilter,showHeightBadges}){
    const linked=React.useSyncExternalStore(link.subscribe,()=>link.read()===t.id)
    const title=t.meta.Trackname||t.title
    const day=t.start?.slice(0,10)
    const date=day&&new Date(day+'T12:00:00')
    return <button key={t.id} disabled={busy} aria-pressed={selected===t.id}
      className={selected===t.id?'active':linked?'linked':''}
      onMouseEnter={()=>{if(!selected)link.set(t.id)}} onFocus={()=>{if(!selected)link.set(t.id)}}
      onBlur={()=>link.set(null)} onClick={()=>{link.set(null);open(t)}}>
      <span className="tour-name"><i title={kind(t)} style={{background:legend.get(kind(t))}}/>
        <span className="tour-title">{title}</span>
      </span>
      <small>{date&&Number.isFinite(date.getTime())?day.split('-').reverse().join('.')+' · '+weekday.format(date):'Ohne Datum'}
        {t.distance_km!=null&&' · Abstand '+(t.distance_km<1?Math.round(t.distance_km*1000)+' m':t.distance_km.toLocaleString('de-DE',{maximumFractionDigits:2})+' km')}</small>
      <span className="tour-numbers">
        {tour(t)&&<Icon name={tour(t)==='Streckentour'?'straight':'loop'} label={tour(t)}/>}
        <span><Icon name="route" label="Länge"/>{kmFormat.format(t.km)} km</span>
        <span><Icon name="up" label="Höhengewinn"/>{gain===undefined?'…':gain===null?'–':gain+' m'}</span>
        <span><Icon name="clock" label="Dauer"/>{timeLabel(duration(t))}</span>
      </span>
      <small>{[...new Set(['origin','destination'].map(end=>current(t)[end]?.label).filter(Boolean))].join(' → ')}</small>
      {showHeightBadges&&<QualityBadges track={t} filter={qualityFilter}/>}
      {showHeightBadges&&<HeightBadge check={t.height_check}/>}
    </button>
}
