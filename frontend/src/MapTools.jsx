import React from 'react'
import Icon from './Icon'

function Tool({name,label,pressed,action}){
  return <button type="button" className={'tool-'+name} title={label} aria-label={label}
    aria-pressed={pressed} onClick={action}><Icon name={name}/></button>
}

export default function MapTools({full,setFull,side,setSide,arrows,setArrows,pois,setPois,
  tiles,setTiles,active,fitTrack,hasTiles,hasPois}){
  return <div className="map-tools" role="group" aria-label="Kartenwerkzeuge">
    {active&&<Tool name="fit" label="Ganzer Track" action={fitTrack}/>}
    <Tool name={full?'shrink':'full'} label={full?'Vollbild beenden':'Vollbild'} action={()=>setFull(!full)}/>
    {!full&&<Tool name="side" label="Trackliste" pressed={side} action={()=>setSide(!side)}/>}
    {active&&hasPois&&<Tool name="poi" label="Sehenswürdigkeiten" pressed={pois} action={()=>setPois(!pois)}/>}
    {active&&<Tool name="arrows" label="Laufrichtung" pressed={arrows} action={()=>setArrows(!arrows)}/>}
    {hasTiles&&<Tool name="layers" label="Hintergrundkarte" pressed={tiles} action={()=>setTiles(!tiles)}/>}
  </div>
}
