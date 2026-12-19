import React,{useEffect,useState,useRef,useLayoutEffect} from 'react'

import {usePosition,PositionLabel} from './Position'
import {heightAt} from './trackPosition'
import Panel from './Panel'
import {profileLayout} from './profileLayout'

export function useElevation(id,api,settings={},revision){
  const [data,set]=useState()
  useEffect(()=>{
    set(undefined)
    if(!id)return
    const controller=new AbortController()
    api('tracks/'+id+'/elevation',{signal:controller.signal}).then(value=>{if(!controller.signal.aborted)set(value)}).catch(e=>{
      if(!controller.signal.aborted)set({error:e.message})
    })
    return ()=>controller.abort()
  },[id,revision,api,settings.elevation_enabled,settings.elevation_window,settings.elevation_threshold])
  return data
}

export function Profile({data,towns=[],cursor}){
  return <div className="profile-wrap">
    <PositionLabel cursor={cursor} data={data}/>
    <Panel name="profile" className="profile-panel" initial title="Höhenprofil">
      {data?.runs?<div className="elevation">
        <Chart data={data} cursor={cursor} extrema={data.extrema} profile={data.enabled?data:data.comparison} km={data.km} towns={towns}/>
      </div>:<small>{data===undefined?'Profil wird geladen …':data?.error||'Keine Höhenangaben'}</small>}
    </Panel>
  </div>
}

export default function Elevation({data,towns=[],children,edited,openEditor,onLocate,canLocate}){
  if(data===undefined)return <small>Höhenprofil wird berechnet …</small>
  if(!data)return <div className="elevation">
    <small>Keine Höhenangaben in der GPX-Datei.</small>
    <Panel name="calculation" title="Details zur Höhenberechnung">{children}</Panel>
  </div>
  if(data.error)return <small>Höhenprofil: {data.error}</small>
  const {missing,enabled,comparison,threshold,window:width}=data
  const original=enabled?comparison:data
  const adjusted=enabled?data:comparison
  const {extrema}=data
  const {low,high}=extrema
  const meters=n=>Math.round(n)+' m'
  const value=(profile,key)=>['up','down'].includes(key)&&!profile.runs.some(run=>run.length>1)?'–':
    profile[key].toLocaleString('de-DE',{maximumFractionDigits:['up','down'].includes(key)?0:2})+' m'
  return <figure className="elevation">
    {missing>0&&<small>{missing} Punkte ohne Höhe · nur zusammenhängende Messwerte ausgewertet</small>}
    <Panel name="calculation" title="Details zur Höhenberechnung">
      <small>Tiefpunkt {meters(low)} · Höchster Punkt {meters(high)}</small>
      <small>Geglättete Kurve · Punkte zeigen die gemessenen Extremwerte nach Ausreißerprüfung.</small>
      {extrema.excluded>0&&<small>
        {extrema.excluded===1?'Ein unplausibler Höhenwert wurde':extrema.excluded+' unplausible Höhenwerte wurden'} vor der Glättung aus den Nachbarwerten neu berechnet. Die GPX-Datei bleibt unverändert.
      </small>}
      {data.corrections?.map((point,i)=><React.Fragment key={i}><button type="button" className="height-location"
        key={i} disabled={!canLocate} onClick={()=>onLocate(point)}>
        {pointLabel(point)}
        <span>Auf Karte zeigen</span>
      </button>
      {openEditor&&<button onClick={()=>openEditor(point)}>Im Editor öffnen</button>}</React.Fragment>)}
      {data.warnings?.length>0&&<div className="height-warning">
        <b>{data.warnings.length===1?'Auffällige Höhenmessreihe':'Auffällige Höhenmessreihen'}</b>
        {data.warnings.map((span,i)=><React.Fragment key={i}><button type="button" className="height-location"
          key={i} disabled={!canLocate} onClick={()=>onLocate(span)}>
          {distanceLabel(span.start)} bis {distanceLabel(span.end)}
          <span>Auf Karte zeigen</span>
        </button>
        {openEditor&&<button onClick={()=>openEditor(span)}>Im Editor öffnen</button>}</React.Fragment>)}
        <small>Die Höhe ändert sich hier stark und kehrt kurz darauf zum Ausgangsniveau zurück. Das kann am Gelände oder an Messfehlern liegen. Diese Abschnitte wurden nicht zusätzlich korrigiert.</small>
      </div>}
      <table>
        <thead><tr><th scope="col">Kennzahl</th><th scope="col">{edited?'Bearbeitet':'Original'}</th><th scope="col">Auswertung</th></tr></thead>
        <tbody>{Object.entries({up:'Höhengewinn',down:'Höhenverlust',low:'Minimale Höhe',high:'Maximale Höhe'}).map(([key,title])=>
          <tr key={key}><th scope="row">{title}</th><td>{value(original,key)}</td><td>{value(['low','high'].includes(key)?extrema:adjusted,key)}</td></tr>)}</tbody>
      </table>
      <small>Tiefpunkt bei {distanceLabel(extrema.low_km)}, höchster Punkt bei {distanceLabel(extrema.high_km)}. Die Glättung verändert diese Höhen nicht.</small>
      <small>Glättungsstrecke: {width} m · Richtungswechsel ab {threshold} m. Für Auf- und Abstieg verwenden die Grunddaten {enabled?'die geglätteten Werte':'die ungeglätteten Werte'}.</small>
      {children}
    </Panel>
  </figure>
}

const distanceLabel=km=>km.toLocaleString('de-DE',{maximumFractionDigits:2})+' km'
const heightLabel=h=>h.toLocaleString('de-DE',{maximumFractionDigits:2})+' m'
export const pointLabel=p=>distanceLabel(p.km)+' · '+(p.original!=null?heightLabel(p.original)+' → ':'')+heightLabel(p.height)

const format=(n,digits=2)=>n.toLocaleString('de-DE',{maximumFractionDigits:digits,useGrouping:false})

export function useProfileWidth(){
  const element=useRef(null)
  const [width,resize]=useState(600)
  useLayoutEffect(()=>{
    const observer=new ResizeObserver(([entry])=>{
      if(entry.contentRect.width)resize(entry.contentRect.width)
    })
    observer.observe(element.current)
    return ()=>observer.disconnect()
  },[])
  return {element,width}
}

export function ProfileAxes({layout}){
  const {left,right,top,bottom,x,y,heights,distances,km,low,high}=layout
  return <>
      {heights.map((h,i)=><g key={i}>
        <line x1={left} x2={right} y1={y(h)} y2={y(h)} stroke="#ccd9e7"/>
        <text x={left-7} y={y(h)+4} textAnchor="end">{format(h,high-low<4?1:0)} m</text>
      </g>)}
      <path d={'M'+left+' '+top+'V'+bottom+'H'+right} fill="none" stroke="#7999b7"/>
      {distances.map(d=><g key={d}>
        <line x1={x(d)} x2={x(d)} y1={bottom} y2={bottom+5} stroke="#7999b7"/>
        <text x={x(d)} y={bottom+20} textAnchor={!d?'start':d===km?'end':'middle'}>
          {format(d,km<1?3:2)} km
        </text>
      </g>)}
  </>
}

export function ProfileGuide({x,y,top,bottom,km,height}){
  return <g pointerEvents="none">
    <line x1={x(km)} x2={x(km)} y1={top} y2={bottom} stroke="#b84200" strokeDasharray="4 3"/>
    {height!=null&&<circle cx={x(km)} cy={y(height)} r="5" fill="#d14b00" stroke="white" strokeWidth="2"/>}
  </g>
}

function Chart({profile,extrema,km,towns,cursor,data}){
  const {runs}=profile
  const low=Math.min(profile.low,extrema.low)
  const high=Math.max(profile.high,extrema.high)
  const points=extrema.high===extrema.low?['low']:['low','high']
  const {element,width}=useProfileWidth()
  const layout=profileLayout(width,km,low,high,towns.length>0)
  const {left,right,top,bottom,x,y}=layout
  const markers=[]
  for(const town of towns){
    const previous=markers.at(-1)
    if(previous&&x(town.km)-x(previous.km)<30)previous.names.push(town.name)
    else markers.push({km:town.km,names:[town.name]})
  }
  function locate(e,fix=false,zoom=false){
    const px=e.clientX-element.current.getBoundingClientRect().left
    if(px<left-1||px>right+1)return cursor.show(null,fix)
    cursor.profile(Math.min(1,Math.max(0,(px-left)/(right-left)))*km,fix,zoom)
  }
  return <>
    <svg ref={element} onPointerMove={e=>{if(e.pointerType!=='touch')locate(e)}}
      onPointerLeave={()=>cursor.show(null)} onClick={e=>locate(e,true)} onDoubleClick={e=>locate(e,true,true)} height={bottom+28} role="img" aria-label="Geglättetes Höhenprofil in Metern über der Strecke in Kilometern">
      <ProfileAxes layout={layout}/>
      {markers.map((m,i)=><g key={i}>
        <title>{m.names.join(', ')} · {format(m.km)} km</title>
        <line x1={x(m.km)} x2={x(m.km)} y1={top-6} y2={bottom} stroke="#7999b7" strokeDasharray="4 4"/>
        <g transform={'translate('+x(m.km)+',16)'}>
          <circle r="12" fill="#184978"/>
          <text y="4" fill="white" textAnchor="middle">{i+1}</text>
        </g>
      </g>)}
      {runs.map((run,i)=>run.length===1
        ? <circle key={i} cx={x(run[0][0])} cy={y(run[0][1])} r="3" fill="#0b60af"/>
        : <polyline key={i} points={run.map(([d,h])=>x(d)+','+y(h)).join(' ')}
            fill="none" stroke="#0b60af" strokeWidth="2"/>)}
      {points.map(key=><circle key={key} cx={x(extrema[key+'_km'])} cy={y(extrema[key])}
        r="4" fill="#184978" stroke="white" strokeWidth="1.5">
        <title>{points.length===1?'Konstante Höhe':key==='low'?'Tiefpunkt':'Höchster Punkt'} · {format(extrema[key])} m · {distanceLabel(extrema[key+'_km'])}</title>
      </circle>)}
      <Guide {...{cursor,data,x,y,top,bottom}}/>
    </svg>
    <div className="profile-labels">{markers.map((m,i)=><div key={i}><b>{i+1}</b> {m.names.join(' · ')}</div>)}</div>
  </>
}

function Guide({cursor,data,x,y,top,bottom}){
  const {pos}=usePosition(cursor)
  if(!pos)return null
  const h=heightAt(data,pos)
  return <ProfileGuide {...{x,y,top,bottom}} km={pos.km} height={h}/>
}
