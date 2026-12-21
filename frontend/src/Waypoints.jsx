import React,{useEffect,useRef,useState} from 'react'
import Panel,{usePanel} from './Panel'
import {CircleMarker,Popup} from './MapLayers'
import './waypoints.css'

function Dialog({draft,categories,close,submit,move,error,pending,conflict,reload}){
  const dialog=useRef(null)
  const [form,set]=useState(draft)
  useEffect(()=>{
    const node=dialog.current
    node.showModal()
    return ()=>node.close()
  },[])
  const input=key=>({value:form[key]??'',onChange:e=>set({...form,[key]:e.target.value})})
  return <dialog className="settings-dialog wp-dialog" ref={dialog} aria-labelledby="wp-title"
    onCancel={e=>{e.preventDefault();if(!pending)close()}}>
    <form onSubmit={e=>{e.preventDefault();if(!conflict)submit(form,'save')}}>
      <h2 id="wp-title">Persönlicher Wegpunkt {form.id?'bearbeiten':'anlegen'}</h2>
      <fieldset disabled={pending}>
        <label>Name<input autoFocus required maxLength={120} {...input('name')}/></label>
        <label>Kategorie<select {...input('category_id')}>{categories.filter(c=>c.enabled||c.id===draft.category_id&&draft.id).map(c=>
            <option key={c.id} value={c.id}>{c.name}{!c.enabled?' (inaktiv)':''}</option>)}</select></label>
        <label>Beschreibung<textarea rows="3" maxLength="4000" {...input('description')}/></label>
        <small>{form.latitude.toFixed(6)}, {form.longitude.toFixed(6)}</small>
        <button type="button" disabled={conflict} onClick={()=>move(form)}>Position ändern</button>
        {error&&<p role="alert">{error}</p>}
        {conflict&&<p>Beim Neuladen werden deine ungespeicherten Eingaben verworfen.</p>}
        <div>
          {form.id&&<button type="button" className="wp-delete" disabled={conflict} onClick={()=>{
            if(confirm('„'+draft.name+'“ wirklich löschen?'))submit(draft,'remove')
          }}>Löschen</button>}
          <button type="button" onClick={close}>Abbrechen</button>
          {conflict?<button type="button" className="primary" onClick={reload}>Wegpunkte neu laden</button>:
            <button className="primary" disabled={!form.name?.trim()}>Speichern</button>}
        </div>
      </fieldset>
    </form>
  </dialog>
}

export function useWaypoints(id,api,prepare,locate,catalogueVersion){
  const [data,setData]=useState(null)
  const [visible,show]=usePanel('waypointsVisible',true)
  const [draft,edit]=useState(null)
  const [moving,pick]=useState(null)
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
  const categories=ready?data.categories:[]
  const color=p=>categories.find(c=>c.id===p.category_id)?.color
  function open(p){fail('');setConflict(false);edit(p)}
  function move(p){
    prepare();edit(null);pick(p)
    requestAnimationFrame(()=>document.querySelector('.map')?.scrollIntoView({block:'center'}))
  }
  function choose(pos){
    open({...moving,latitude:pos.lat,longitude:pos.wrap().lng})
    pick(null)
  }
  function cancel(){
    if(moving?.latitude!=null)open(moving)
    pick(null)
  }
  async function submit(form,action){
    const current=generation.current
    lock(true);fail('');setConflict(false)
    try{
      const result=await api(url,{method:'POST',body:JSON.stringify({...form,action})})
      if(current!==generation.current)return
      setData(result);edit(null)
      if(action==='save')show(true)
    }catch(e){if(current===generation.current){fail(e.message);setConflict(e.status===409)}}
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
  const panel=<Panel name="waypoints" title={'Persönliche Wegpunkte'+(ready?' ('+items.length+')':'')}>
    {!ready?<><p role="status">{error||'Wegpunkte werden geladen …'}</p>{error&&<button type="button" onClick={()=>retry(v=>v+1)}>Wegpunkte neu laden</button>}</>:<>
      <div className="wp-row">
        <button type="button" disabled={!!moving||!categories.some(c=>c.enabled)} onClick={()=>move({category_id:categories.find(c=>c.enabled).id})}>+ Wegpunkt</button>
        <label><input type="checkbox" checked={visible} onChange={e=>show(e.target.checked)}/> Auf Karte anzeigen</label>
      </div>
      {items.map(p=><div className="wp-row" key={p.id}>
        <button type="button" className="wp-name" style={{borderLeftColor:color(p)}} title="Auf Karte zeigen"
          onClick={()=>{show(true);locate(p)}}>{p.name}</button>
        <button type="button" disabled={!!moving} onClick={()=>open(p)}>Bearbeiten</button>
      </div>)}
    </>}
  </Panel>
  const markers=visible&&!moving&&items.map(p=><CircleMarker key={p.id+':'+p.version}
    center={[p.latitude,p.longitude]} radius={9} front pathOptions={{color:'#fff',weight:2,fillColor:color(p),fillOpacity:1}}>
    <Popup><strong>{p.name}</strong><br/>{categories.find(c=>c.id===p.category_id)?.name}
      <p className="wp-description">{p.description}</p><button type="button" disabled={!!moving} onClick={()=>open(p)}>Bearbeiten</button></Popup>
  </CircleMarker>)
  const overlay=ready&&<>{moving&&<div className="height-focus" role="status">
    Position auf der Karte wählen <button onClick={cancel}>Abbrechen</button></div>}
    {draft&&<Dialog {...{draft,categories,submit,move,error,pending,conflict,reload}} close={()=>open(null)}/>}</>
  const focused=mark=>visible&&items.some(p=>p.id===mark.waypoint&&p.name===mark.label)
  return {panel,markers,overlay,choose,focused,moving:ready&&moving,stop:()=>pick(null)}
}
