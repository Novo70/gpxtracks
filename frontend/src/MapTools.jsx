import React from 'react'
import {MapPicker} from './Basemaps'
import Icon from './Icon'

function Tool({name,label,pressed,action}){
  return <button type="button" className={'tool-'+name} title={label} aria-label={label}
    aria-pressed={pressed} onClick={action}><Icon name={name}/></button>
}

export default function MapTools({full,setFull,side,setSide,arrows,setArrows,pois,setPois,
  maps,on3D,on2D,active,fitTrack,hasPois}){
  return <div className="map-tools" role="group" aria-label="Kartenwerkzeuge">
    {active&&<Tool name="fit" label="Ganzer Track" action={fitTrack}/>}
    <Tool name={full?'shrink':'full'} label={full?'Vollbild beenden':'Vollbild'} action={()=>setFull(!full)}/>
    {!full&&<Tool name="side" label="Trackliste" pressed={side} action={()=>setSide(!side)}/>}
    {active&&hasPois&&<Tool name="poi" label="Sehenswürdigkeiten" pressed={pois} action={()=>setPois(!pois)}/>}
    {active&&<Tool name="arrows" label="Laufrichtung" pressed={arrows} action={()=>setArrows(!arrows)}/>}
    {on3D&&<button type="button" onClick={on3D} aria-label="3D-Ansicht" title="3D-Ansicht">3D</button>}
    {on2D&&<button type="button" onClick={on2D} aria-label="2D-Ansicht" title="2D-Ansicht">2D</button>}
    {maps&&<MapPicker maps={maps}/>}
  </div>
}
