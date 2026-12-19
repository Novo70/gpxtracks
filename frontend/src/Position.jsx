import React,{useEffect,useRef,useSyncExternalStore} from 'react'
import {useMapEvents,Marker} from './MapLayers'
import L from 'leaflet'
import {atDistance,indexTrack,nearest,heightAt} from './trackPosition'

export const positionPin=L.divIcon({className:'position-pin',iconSize:[16,16]})
export function positionStore(segments){
  const lines=indexTrack(segments),listeners=new Set()
  let state={pos:null,fixed:false},map
  function update(pos,fixed=false){
    state={pos,fixed:!!pos&&fixed}
    listeners.forEach(f=>f())
  }
  return {
    lines,subscribe:f=>{listeners.add(f);return ()=>listeners.delete(f)},read:()=>state,
    attach:m=>{map=m},clear:()=>update(null),
    show(pos,fix=false){if(fix||!state.fixed)update(pos,fix)},
    profile(k,fix,zoom){
      const p=atDistance(lines,k)
      this.show(p,fix)
      if(p&&zoom)map?.setView(p.center,Math.max(17,map.getZoom()+1))
    }
  }
}
export function usePosition(cursor){
  return useSyncExternalStore(cursor.subscribe,cursor.read)
}
export function PositionLayer({cursor}){
  const {pos}=usePosition(cursor)
  const pixels=useRef(null)
  function find(e){
    if(!pixels.current)pixels.current=cursor.lines.map(line=>line.map(p=>({...p,...map.latLngToLayerPoint(p)})))
    return nearest(pixels.current,e.layerPoint,cursor.read().pos)
  }
  const map=useMapEvents({
    moveend:()=>{pixels.current=null},
    viewreset:()=>{pixels.current=null},
    mousemove:e=>{if(!cursor.read().fixed&&!e.originalEvent.buttons)cursor.show(find(e))},
    mouseout:()=>cursor.show(null),
    click:e=>cursor.show(find(e),true)
  })
  useEffect(()=>{
    pixels.current=null
    cursor.attach(map)
    const escape=e=>{if(e.key==='Escape')cursor.clear()}
    window.addEventListener('keydown',escape)
    return ()=>{window.removeEventListener('keydown',escape);cursor.attach(null)}
  },[map,cursor])
  return pos?<Marker position={pos.center} icon={positionPin} interactive={false} keyboard={false} zIndexOffset={1500}/>:null
}
export function PositionLabel({cursor,data}){
  const {pos,fixed}=usePosition(cursor)
  if(!pos)return null
  const height=heightAt(data,pos),stamp=data?.times?.[pos.s]?.[pos.i]
  const time=stamp&&Number.isFinite(Date.parse(stamp))?new Date(stamp).toLocaleTimeString('de-DE',{hour:'2-digit',minute:'2-digit'}):null
  return <span className="position-label" data-fixed={fixed}>
    {pos.km.toLocaleString('de-DE',{minimumFractionDigits:2,maximumFractionDigits:2})} km · {height==null?'–':Math.round(height)+' m'}{time&&' · '+time}
    {fixed&&<button type="button" aria-label="Fixierung aufheben" onClick={cursor.clear}>×</button>}
  </span>
}
