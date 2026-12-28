import React,{useEffect,useRef,useState} from 'react'
import {presets,satellite} from './basemaps'
import {noticeSignature,noticeAccepted,rememberNotice} from './terrainNotice'
import './terrain.css'

export default function Terrain({title,segments,maps,points,sights,close}){
  const dialog=useRef(null),container=useRef(null),view=useRef(null)
  const [message,setMessage]=useState('')
  const [terrainProblem,setTerrainProblem]=useState(false)
  const [ready,setReady]=useState(false)
  const [relief,setRelief]=useState(true)
  const topo=maps.options.find(p=>p.url===presets.find(item=>item.id==='topo').url)
  const sat=maps.options.find(p=>p.url===satellite&&p.key)
  const [layer,setLayer]=useState(maps.active?.url===satellite||!topo?sat:topo)
  const signature=noticeSignature(topo,sat)
  const [provider,setProvider]=useState(()=>layer&&noticeAccepted(signature)?{key:sat?.key}:null)
  const [remember,setRemember]=useState(false)

  useEffect(()=>{
    const node=dialog.current
    node.showModal()
    return ()=>node.close()
  },[])

  useEffect(()=>{
    if(!provider)return
    let cancelled=false,scene
    setReady(false)
    setRelief(true)
    setTerrainProblem(false)
    setMessage('3D-Karte wird geladen …')
    import('./scene').then(({createScene})=>{
      if(cancelled)return
      scene=createScene(container.current,segments,layer,provider.key,(text,problem=false)=>{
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
  },[provider,segments])

  useEffect(()=>{view.current?.setPoints(points,sights)},[points,sights,ready])

  function change(next){
    setLayer(next)
    view.current?.change(next)
  }
  return <dialog className="terrain" ref={dialog} onCancel={close} aria-label="3D-Ansicht">
    <div className="terrain-tools">
      <div className="terrain-heading">
        <button onClick={close}>Zurück zu 2D</button>
        <strong>{title}</strong>
      </div>
      {ready&&<div className="terrain-controls">
        {sat&&topo&&<select aria-label="3D-Hintergrund" value={layer.id}
          onChange={e=>change(e.target.value===sat.id?sat:topo)}>
          <option value={topo.id}>Topografisch</option><option value={sat.id}>Satellit</option>
        </select>}
        <button onClick={()=>view.current?.fit()}>Ganzer Track</button>
        <div className="terrain-tilt" role="group" aria-label="Neigung">
          <span aria-hidden="true">Neigung</span>
          <button aria-label="Flacher" title="Neigung verringern" onClick={()=>view.current?.tilt(-10)}>−</button>
          <button aria-label="Steiler" title="Neigung erhöhen" onClick={()=>view.current?.tilt(10)}>+</button>
        </div>
      </div>}
    </div>
    {!provider?<div className="terrain-info">{layer?<>
      <h2>Track im Gelände</h2>
      <p>Für die 3D-Ansicht lädt dein Browser Karten von {topo&&sat?'OpenTopoMap oder MapTiler':sat?'MapTiler':'OpenTopoMap'} und Höhendaten von {sat?'MapTiler':'Mapzen über Amazon S3'}. Die Dienste sehen deine IP-Adresse und die angefragten Kartenausschnitte. Der Track bleibt in gpxTracks.</p>
      {sat&&<p>Auch über der topografischen Karte werden MapTiler-Höhendaten abgerufen. Dies kann dein verfügbares MapTiler-Kontingent belasten.</p>}
      <p>Mit zwei Fingern oder gedrückter rechter Maustaste drehen und neigen.</p>
      <label className="terrain-remember"><input type="checkbox" checked={remember} onChange={e=>setRemember(e.target.checked)}/> Diesen Hinweis zukünftig nicht mehr anzeigen</label>
      <button onClick={()=>{if(remember)rememberNotice(signature);setProvider({key:sat?.key})}}>3D laden</button>
    </>:<p>Bitte unter Kartendarstellung „Topografisch“ oder „Satellit“ und das automatische Laden der Hintergrundkarte aktivieren.</p>}</div>:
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
        {layer?.url===topo?.url&&<> · <a href="https://www.openstreetmap.org/copyright" target="_blank" rel="noreferrer">© OpenStreetMap-Mitwirkende</a>, SRTM · <a href="https://opentopomap.org/about" target="_blank" rel="noreferrer">© OpenTopoMap (CC-BY-SA)</a></>}
      </div>
    </>}
  </dialog>
}
