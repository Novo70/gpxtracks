import React,{useState} from 'react'
import {preset,selection,sources} from './basemaps'
import {credits} from './credits'
import Icon from './Icon'
import {savedNotice,resetNotice,rangeNoticeAccepted,resetRangeNotice} from './terrainNotice'
import './basemaps.css'

const storage='gpx.basemap'
export function useBasemap(settings){
  const [id,setId]=useState(()=>{try{return localStorage.getItem(storage)}catch{return null}})
  const state=selection(settings,id)
  const {active}=state
  const creditFor=layer=>credits(settings,layer).map
  let credit=creditFor(active)
  if(active?.preset?.provider==='MapTiler'){
    credit='<a href="https://www.maptiler.com/"><img width="80" alt="MapTiler" src="https://api.maptiler.com/resources/logo.svg"></a> '+credit.replace('© MapTiler','<a href="https://www.maptiler.com/copyright/">© MapTiler</a>')
  }
  function choose(value){
    setId(value)
    try{localStorage.setItem(storage,value)}catch{}
  }
  return {...state,credit,creditFor,choose}
}

export function MapPicker({maps}){
  if(!maps.options.length)return null
  return <label className="map-picker" title={'Hintergrundkarte · '+(maps.active?.name||'Keine')}>
    <Icon name="layers"/>
    <select aria-label="Hintergrundkarte" value={maps.active?.id||'off'} onChange={e=>maps.choose(e.target.value)}>
      {maps.options.map(p=><option key={p.id} value={p.id}>{p.name}</option>)}
      <option value="off">Keine Hintergrundkarte</option>
    </select>
  </label>
}

export function MapSettings({values,set}){
  const [notice,setNotice]=useState(()=>savedNotice())
  const [rangeNotice,setRangeNotice]=useState(()=>rangeNoticeAccepted())
  const items=sources(values)
  const first=items.find(p=>p.enabled)
  function save(list){set({...values,basemaps:JSON.stringify(list)})}
  function edit(item,patch){save(items.map(p=>p===item?{...p,...patch}:p))}
  return <div className="map-settings">
    {values.invalid_maps&&<div className="map-source" role="status">
      <strong>Ungültige Karteneinstellungen wurden deaktiviert.</strong>
      <p>Die bisherigen Werte bleiben im Archiv und in neuen Sicherungen, bis du eine geänderte Kartenliste speicherst oder sie hier verwirfst.</p>
      <label><input type="checkbox" checked={!!values.discard_invalid_maps}
        onChange={e=>set({...values,discard_invalid_maps:e.target.checked})}/> Alte Werte beim Speichern auch ohne neue Karte löschen</label>
    </div>}
    <label><input type="checkbox" checked={values.tiles_enabled==='1'} onChange={e=>set({...values,tiles_enabled:e.target.checked?'1':'0'})}/> Hintergrundkarte automatisch laden</label>
    {items.map(item=><div key={item.id} className="map-source">
      <div className="source-row">
        <label><input type="checkbox" checked={item.enabled} onChange={e=>edit(item,{enabled:e.target.checked})}/> {item.name||'Neue Karte'}</label>
        {first===item?<strong>Standard</strong>:item.enabled&&<button type="button" onClick={()=>save([item,...items.filter(p=>p!==item)])}>Als Standard</button>}
      </div>
      <details ref={node=>{if(node&&(!item.url||preset(values,item)?.key_param&&!item.key))node.open=true}}>
        <summary>Kartendienst bearbeiten</summary>
        <label>Bezeichnung<input required maxLength={60} value={item.name} onChange={e=>edit(item,{name:e.target.value})}/></label>
        {preset(values,item)?.key_param?<><label>Öffentlicher MapTiler-Schlüssel<input required autoComplete="off" pattern="[a-zA-Z0-9_\-]+" maxLength={128} value={item.key} onChange={e=>edit(item,{key:e.target.value.trim()})}/></label>
          <small>Für alle Nutzer und in Sicherungen sichtbar. Auf die eigene Domain beschränken.</small></>:
          <label>Kartendienst · HTTPS mit {'{z}, {x}, {y}'}<input type="url" required value={item.url} onChange={e=>edit(item,{url:e.target.value})}/></label>}
        <label>Kartenquelle (Urheberhinweis)<input required readOnly={!!preset(values,item)?.key_param} maxLength={200} value={item.credit} onChange={e=>edit(item,{credit:e.target.value})}/></label>
        <label>Maximale Zoomstufe<input type="number" min="1" max="22" required value={item.zoom||''} onChange={e=>edit(item,{zoom:Number(e.target.value)})}/></label>
        <button type="button" className="danger" onClick={()=>{if(!item.url||confirm('Kartendienst „'+item.name+'“ entfernen?'))save(items.filter(p=>p!==item))}}>Entfernen</button>
      </details>
    </div>)}
    <div className="source-row">
      {values.basemap_presets.map(p=>p.source).filter(t=>!items.some(p=>p.url===t.url)).map(t=><button type="button" key={t.id} disabled={items.length>=16} onClick={()=>save([...items,{...t,id:uniqueId()}])}>+ {t.name}{preset(values,t)?.key_param?' ('+preset(values,t).provider+')':''}</button>)}
      <button type="button" disabled={items.length>=16} onClick={()=>save([...items,{id:uniqueId(),name:'',url:'',credit:'',enabled:true,zoom:19,key:''}])}>+ Eigene Karte</button>
    </div>
    {notice&&<div className="source-row"><button type="button" onClick={()=>{if(resetNotice())setNotice('')}}>3D-Hinweis wieder anzeigen</button><small>Gilt für diesen Browser.</small></div>}
    {rangeNotice&&<div className="source-row"><button type="button" onClick={()=>{if(resetRangeNotice())setRangeNotice(false)}}>Höhenmodell-Hinweis wieder anzeigen</button><small>Gilt für diesen Browser.</small></div>}
    <small>Die Auswahl am Ebenensymbol gilt für diesen Browser und hat Vorrang vor dem Standard. Nur die gewählte Quelle erhält Anfragen für den Kartenausschnitt.</small>
  </div>
}
function uniqueId(){return Array.from(crypto.getRandomValues(new Uint32Array(4))).join('-')}
