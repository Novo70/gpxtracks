import React,{useEffect,useRef,useState} from 'react'
import {noticeSignature,noticeProviders,noticeAccepted,rememberNotice} from './terrainNotice'
import {terrainSelection} from './basemaps'
import MapTools from './MapTools'
import './terrain.css'

export default function Terrain({tools,cursor,maps,points,sights,focus,close}){
  const container=useRef(null),view=useRef(null)
  const [message,setMessage]=useState('')
  const [terrainProblem,setTerrainProblem]=useState(false)
  const [ready,setReady]=useState(false)
  const [relief,setRelief]=useState(true)
  const {options:layers,active:initialLayer,dem:sat}=terrainSelection(maps)
  const [layer,setLayer]=useState(initialLayer)
  const baseCredit=maps.creditFor(layer?.preset?.provider==='MapTiler'&&sat?null:layer)
  const providers=noticeProviders(layers)
  const signature=noticeSignature(layers,sat)
  const [provider,setProvider]=useState(()=>noticeAccepted(signature)?{key:sat?.key}:null)
  const [remember,setRemember]=useState(false)

  useEffect(()=>{
    if(!provider)return
    let cancelled=false,scene
    setReady(false)
    setRelief(true)
    setTerrainProblem(false)
    setMessage('3D-Karte wird geladen …')
    import('./scene').then(({createScene})=>{
      if(cancelled)return
      scene=createScene(container.current,cursor,layer,provider.key,(text,problem=false)=>{
        if(!cancelled){setMessage(text);setTerrainProblem(problem)}
      },()=>{if(!cancelled)setReady(true)})
      view.current=scene
    }).catch(()=>{
      if(!cancelled)setMessage('3D konnte nicht starten. Bitte Verbindung und WebGL 2 prüfen.')
    })
    return ()=>{
      cancelled=true
      view.current=null
      scene?.remove()
    }
  },[provider,cursor])

  useEffect(()=>{if(ready)view.current?.setArrows(tools.arrows)},[ready,tools.arrows])

  useEffect(()=>{view.current?.setPoints(points,sights)},[points,sights,ready])

  useEffect(()=>{if(ready&&focus)view.current?.focus(focus)},[ready,focus])

  const picker=ready&&layers.length?{options:layers,active:layer,choose:id=>{
    const next=id==='off'?null:layers.find(p=>p.id===id)
    if(next===undefined)return
    setLayer(next)
    view.current?.change(next)
  }}:null
  return <div className="terrain" role="region" aria-label="3D-Ansicht">
    <MapTools {...tools} on2D={close} maps={picker} active={ready}
      fitTrack={()=>{tools.fitTrack();view.current?.fit()}}/>
    {ready&&<div className="terrain-tilt" role="group" aria-label="Neigung">
      Neigung
      <button aria-label="Neigung verringern" onClick={()=>view.current?.tilt(-10)}>−</button>
      <button aria-label="Neigung erhöhen" onClick={()=>view.current?.tilt(10)}>+</button>
    </div>}
    {!provider?<div className="terrain-info">{layers.length?<>
      <h2>Track im Gelände</h2>
      <p>Für die 3D-Ansicht lädt dein Browser Karten von {providers.join(' oder ')} und Höhendaten von {sat?'MapTiler':'Mapzen über Amazon S3'}. Die Dienste sehen deine IP-Adresse und die angefragten Kartenausschnitte. Der Track bleibt in gpxTracks.</p>
      {sat&&<p>MapTiler-Höhendaten werden unabhängig von der gewählten Hintergrundkarte abgerufen. Dies kann dein verfügbares MapTiler-Kontingent belasten.</p>}
      <p>Mit zwei Fingern oder gedrückter rechter Maustaste drehen und neigen.</p>
      <label className="terrain-remember"><input type="checkbox" checked={remember} onChange={e=>setRemember(e.target.checked)}/> Diesen Hinweis zukünftig nicht mehr anzeigen</label>
      <button onClick={()=>{if(remember)rememberNotice(signature);setProvider({key:sat?.key})}}>3D laden</button>
    </>:<p>Bitte unter Kartendarstellung mindestens eine Karte und das automatische Laden der Hintergrundkarte aktivieren.</p>}</div>:
    <>
      {(message||!relief)&&<div className="terrain-notice">
        <span role="status">{message||'Gelände vorübergehend ausgeschaltet.'}</span>
        {ready&&(terrainProblem||!relief)&&<button aria-pressed={relief}
          onClick={()=>{view.current?.setRelief(!relief);setRelief(!relief)}}>{relief?'Gelände aus':'Gelände ein'}</button>}
      </div>}
      <div className="terrain-map" ref={container}/>
      <div className="terrain-credit">
        {sat?<><a href="https://www.maptiler.com/" target="_blank" rel="noreferrer"><img width="74" alt="MapTiler" src="https://api.maptiler.com/resources/logo.svg"/></a> <a href="https://www.maptiler.com/copyright/" target="_blank" rel="noreferrer">© MapTiler</a></>:
          <a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md" target="_blank" rel="noreferrer">Terrain Tiles © Mapzen</a>}
        {baseCredit&&<>
          {' · '}<span dangerouslySetInnerHTML={{__html:baseCredit}}/>
        </>}
      </div>
    </>}
  </div>
}
