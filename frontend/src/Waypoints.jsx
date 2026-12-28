import React,{useEffect,useRef,useState} from 'react'
import Panel,{usePanel} from './Panel'
import L from 'leaflet'
import {Circle,CircleMarker,Popup,useMapEvents} from './MapLayers'
import './waypoints.css'

export function Visit({visit}){
  if(!visit?.note&&!visit?.visited_at)return null
  const stamp=visit.visited_at
  return <div className="wp-visit">
    {stamp&&<small>Besuch am {stamp.slice(0,10).split('-').reverse().join('.')} um {stamp.slice(11,16)} Uhr</small>}
    {visit.note&&<p className="wp-description">{visit.note}</p>}
  </div>
}

export function PointStatus({form,set}){
  return <label>Status<select value={form.active??1} onChange={e=>set({...form,active:Number(e.target.value)})}>
    <option value="1">Aktiv</option><option value="0">Nicht mehr vorhanden</option>
  </select>{form.active===0&&<small>Bleibt allen bisherigen Tracks zugeordnet und wird nicht mehr vorgeschlagen.</small>}</label>
}

function distance(origin,latlng){
  return latlng.distanceTo([origin.latitude,origin.longitude])*6371.0088/6371
}

function Correction({origin,readout}){
  useMapEvents({mousemove:e=>{
    if(readout.current)readout.current.textContent=distance(origin,e.latlng).toFixed(1).replace('.',',')+' m'
  }})
  const center=[origin.latitude,origin.longitude]
  return <>
    <Circle center={center} radius={30} interactive={false} pathOptions={{color:'#2563eb',weight:2,fillOpacity:0.07}}/>
    <CircleMarker center={center} radius={5} interactive={false} pathOptions={{color:'#2563eb'}}/>
  </>
}

function Dialog({origin,api,url,duplicate,shared,draft,categories,close,submit,move,error,pending,conflict,reload}){
  const dialog=useRef(null)
  const [form,set]=useState(draft)
  useEffect(()=>{
    const node=dialog.current
    node.showModal()
    return ()=>node.close()
  },[])
  const [matches,setMatches]=useState(draft.id||!duplicate?[]:null)
  const [problem,report]=useState('')
  const [attempt,retry]=useState(0)
  useEffect(()=>{
    if(draft.id||!duplicate)return
    const controller=new AbortController()
    const params=new URLSearchParams({lat:draft.latitude,lon:draft.longitude})
    api(url+'/duplicates?'+params,{signal:controller.signal}).then(setMatches)
      .catch(e=>{if(!controller.signal.aborted)report(e.message)})
    return ()=>controller.abort()
  },[attempt])
  const input=key=>({value:form[key]??'',onChange:e=>set({...form,[key]:e.target.value})})
  return <dialog className="settings-dialog wp-dialog" ref={dialog} aria-labelledby="wp-title"
    onCancel={e=>{e.preventDefault();if(!pending)close()}}>
    {!matches||matches.length?<fieldset disabled={pending}>
      <h2 id="wp-title">{!matches?'Wegpunkte in der Nähe prüfen':'Bereits vorhandene Wegpunkte'}</h2>
      {problem&&<p role="alert">{problem} <button onClick={()=>{report('');retry(v=>v+1)}}>Erneut prüfen</button></p>}
      {matches?.map(p=><section key={p.id} className="wp-match">
        <strong>{p.name} · {Math.round(p.distance)} m</strong>
        <small>{categories.find(c=>c.id===p.category_id)?.name} · {p.titles.join(', ')}</small>
        <p className="wp-description">{p.description}</p>
        {p.linked?<small>Bereits zugeordnet</small>:p.meters==null?<small>Außerhalb des Track-Suchradius</small>:
          <button disabled={conflict} onClick={()=>submit(p,'link')}>Vorhandenen Wegpunkt zuordnen</button>}
      </section>)}
      {error&&<p role="alert">{error}</p>}
      <div><button onClick={close}>Abbrechen</button>
        {conflict?<button onClick={reload}>Wegpunkte neu laden</button>:matches&&<button onClick={()=>setMatches([])}>Trotzdem neu anlegen</button>}</div>
    </fieldset>:<form onSubmit={e=>{e.preventDefault();if(!conflict)submit(form,'save')}}>
      <h2 id="wp-title">Persönlicher Wegpunkt {form.id?'bearbeiten':'anlegen'}</h2>
      <fieldset disabled={pending}>
        <h3>Allgemeine Angaben</h3>
        {shared&&<p className="wp-warning">Name, Kategorie, Status, Beschreibung und Position gelten für alle zugeordneten Tracks.</p>}
        <label>Name<input autoFocus required maxLength={120} {...input('name')}/></label>
        <label>Kategorie<select {...input('category_id')}>{categories.filter(c=>c.enabled||c.id===draft.category_id&&draft.id).map(c=>
            <option key={c.id} value={c.id}>{c.name}{!c.enabled?' (inaktiv)':''}</option>)}</select></label>
        <PointStatus form={form} set={set}/>
        <label>Beschreibung<textarea rows="3" maxLength="4000" {...input('description')}/></label>
        <small>{form.latitude.toFixed(6)}, {form.longitude.toFixed(6)}</small>
        {origin&&(origin.latitude!==form.latitude||origin.longitude!==form.longitude)&&<small>Korrektur um {distance(origin,L.latLng(form.latitude,form.longitude)).toFixed(1).replace('.',',')} m</small>}
        <button type="button" disabled={conflict} onClick={()=>move(form)}>{form.id?'Position korrigieren':'Position neu wählen'}</button>
        <h3>Angaben zu diesem Track</h3>
        <label>Notiz zum Besuch<textarea rows="3" maxLength="4000" {...input('note')}/></label>
        <label>Besuchszeitpunkt (optional)<input type="datetime-local" step="60" {...input('visited_at')}/></label>
        {error&&<p role="alert">{error}</p>}
        {conflict&&<p>Beim Neuladen werden deine ungespeicherten Eingaben verworfen.</p>}
        <div>
          {form.id&&<button type="button" className="wp-delete" disabled={conflict} onClick={()=>{
            if(confirm(shared?'Zuordnung zu diesem Track einschließlich Notiz und Besuchszeit entfernen?':'„'+draft.name+'“ wirklich löschen?'))submit(draft,'remove')
          }}>{shared?'Zuordnung lösen':'Löschen'}</button>}
          <button type="button" onClick={close}>Abbrechen</button>
          {conflict?<button type="button" className="primary" onClick={reload}>Wegpunkte neu laden</button>:
            <button className="primary" disabled={!form.name?.trim()}>Speichern</button>}
        </div>
      </fieldset>
    </form>}
  </dialog>
}

export function useWaypoints(id,api,prepare,locate,catalogueVersion,onChange){
  const [data,setData]=useState(null)
  const [visible,show]=usePanel('waypointsVisible',true)
  const [showNearby,toggleNearby]=usePanel('nearbyVisible',false)
  const [draft,edit]=useState(null)
  const [moving,pick]=useState(null)
  const readout=useRef(null)
  const [warning,warn]=useState('')
  const [error,fail]=useState('')
  const [conflict,setConflict]=useState(false)
  const [loadVersion,retry]=useState(0)
  const [pending,lock]=useState(false)
  const url='tracks/'+id+'/waypoints'
  const generation=useRef(0)
  useEffect(()=>{
    const current=++generation.current
    setData(null);edit(null);pick(null);fail('');setConflict(false);lock(false)
    if(id)api(url).then(result=>{if(current===generation.current)setData(result)})
      .catch(e=>{if(current===generation.current)fail(e.message)})
    return ()=>{generation.current++}
  },[id,catalogueVersion,loadVersion])
  const ready=id&&data?.track===id
  const items=ready?data.items:[]
  const nearby=ready?data.nearby:[]
  const categories=ready?data.categories:[]
  const color=p=>categories.find(c=>c.id===p.category_id)?.color
  function open(p){fail('');setConflict(false);edit(p)}
  const origin=items.find(p=>p.id===(moving||draft)?.id)
  function move(p){
    warn('')
    prepare();edit(null);pick(p)
    requestAnimationFrame(()=>document.querySelector('.map')?.scrollIntoView({block:'center'}))
  }
  function choose(pos){
    if(origin&&distance(origin,pos)>30+1e-7){
      warn('Letzte Auswahl über 30 m. Näher wählen oder neuen Wegpunkt anlegen.')
      return
    }
    open({...moving,latitude:pos.lat,longitude:pos.wrap().lng})
    pick(null)
  }
  function cancel(){
    if(moving?.latitude!=null)open(moving)
    pick(null)
  }
  async function submit(form,action,confirm_move){
    const current=generation.current
    lock(true);fail('');setConflict(false)
    try{
      const result=await api(url,{method:'POST',body:JSON.stringify(action==='link'?{action,id:form.id,version:form.version}:{...form,action,confirm_move,link_count:data.counts[form.id]})})
      if(current!==generation.current)return
      setData(result);edit(null);onChange()
      if(action!=='remove')show(true)
    }catch(e){
      if(current!==generation.current)return
      if(e.confirmMove){
        if(confirm(e.message))await submit(form,action,e.confirmMove)
      }else{fail(e.message);setConflict(e.status===409)}
    }
    finally{if(current===generation.current)lock(false)}
  }
  async function reload(){
    const current=generation.current
    lock(true)
    try{
      const result=await api(url)
      if(current!==generation.current)return
      setData(result);open(null)
    }catch(e){if(current===generation.current)fail('Neuladen fehlgeschlagen: '+e.message)}
    finally{if(current===generation.current)lock(false)}
  }
  const link=p=><button type="button" disabled={pending||!!moving||conflict} onClick={()=>submit(p,'link')}>Zuordnen</button>
  const panel=<Panel name="waypoints" title={'Persönliche Wegpunkte'+(ready?' ('+items.length+')'+(nearby.length?' · '+nearby.length+(nearby.length===1?' weiterer in der Nähe':' weitere in der Nähe'):''):'')}>
    {!ready?<><p role="status">{error||'Wegpunkte werden geladen …'}</p>{error&&<button type="button" onClick={()=>retry(v=>v+1)}>Wegpunkte neu laden</button>}</>:<>
      <div className="wp-row">
        <button type="button" disabled={pending||!!moving||!categories.some(c=>c.enabled)} onClick={()=>move({category_id:categories.find(c=>c.enabled).id})}>+ Wegpunkt</button>
        <label><input type="checkbox" checked={visible} onChange={e=>show(e.target.checked)}/> Auf Karte anzeigen</label>
      </div>
      {error&&!draft&&<p role="alert">{error} <button onClick={reload}>Wegpunkte neu laden</button></p>}
      {!!items.length&&!!nearby.length&&<strong>Zugeordnete Wegpunkte</strong>}
      {items.map(p=><div className="wp-row" key={p.id}>
        <button type="button" className="wp-name" style={{borderLeftColor:color(p)}} title="Auf Karte zeigen"
          onClick={()=>{show(true);locate(p)}}>{p.name}{!p.active&&' · Nicht mehr vorhanden'}</button>
        <button type="button" disabled={pending||!!moving} onClick={()=>open(p)}>Bearbeiten</button>
        <Visit visit={p}/>
      </div>)}
      {!!nearby.length&&<>
        <div className="wp-row"><strong>Weitere Wegpunkte bis {data.radius} m</strong>
          <label><input type="checkbox" checked={showNearby} onChange={e=>toggleNearby(e.target.checked)}/> Auf Karte anzeigen</label>
        </div>
        {nearby.map(p=><div key={p.id} className="wp-row">
          <button type="button" className="wp-name" style={{borderLeftColor:color(p)}} title={p.titles.join(', ')}
            onClick={()=>{toggleNearby(true);locate(p)}}>{p.name} · {Math.round(p.meters)} m</button>
          {link(p)}
        </div>)}
      </>}
    </>}
  </Panel>
  const markers=moving?(origin&&<Correction origin={origin} readout={readout}/>):<>
    {showNearby&&nearby.map(p=><CircleMarker key={'near'+p.id} center={[p.latitude,p.longitude]} radius={9} front
      pathOptions={{color:color(p),weight:3,fillOpacity:0}}>
      <Popup><strong>{p.name} · {Math.round(p.meters)} m</strong>
        <p className="wp-description">{p.description}</p>
        <p className="wp-description">Zugeordnet zu {p.titles.join(', ')}</p>{link(p)}
        {error&&<p role="alert">{error}</p>}
      </Popup>
    </CircleMarker>)}
    {visible&&items.map(p=><CircleMarker key={p.id+':'+p.version}
    center={[p.latitude,p.longitude]} radius={9} front pathOptions={{color:'#fff',weight:2,fillColor:color(p),fillOpacity:1}}>
    <Popup><strong>{p.name}{!p.active&&' · Nicht mehr vorhanden'}</strong><br/>{categories.find(c=>c.id===p.category_id)?.name}
      <p className="wp-description">{p.description}</p><Visit visit={p}/><button type="button" disabled={pending||!!moving} onClick={()=>open(p)}>Bearbeiten</button></Popup>
  </CircleMarker>)}
  </>
  const overlay=ready&&<>{moving&&<div className="height-focus" role="status">
    {origin?<><span>Position korrigieren · max. 30 m</span><strong ref={readout}/>{warning&&<span role="alert">{warning}</span>}</>:'Position auf der Karte wählen'} <button onClick={cancel}>Abbrechen</button></div>}
    {draft&&<Dialog origin={origin} api={api} url={url} duplicate={data.duplicate} shared={data.counts[draft.id]>1} {...{draft,categories,submit,move,error,pending,conflict,reload}} close={()=>open(null)}/>}</>
  const focused=mark=>[...(visible?items:[]),...(showNearby?nearby:[])].some(p=>p.id===mark.waypoint&&p.name===mark.label)
  return {panel,markers,overlay,choose,focused,assigned:items,visibleAssigned:visible?items:undefined,correction:ready&&moving&&origin,moving:ready&&moving,stop:()=>pick(null)}
}
