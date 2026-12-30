import React,{useEffect,useId,useRef,useState} from 'react'
import {PointStatus,Visit} from './Waypoints'
import './waypoints.css'

const date=value=>value?.slice(0,10).split('-').reverse().join('.')

function Editor({api,point,categories,tracks,close,save,pending,error}){
  const dialog=useRef(null)
  const [form,set]=useState(point)
  const [query,search]=useState('')
  useEffect(()=>{
    const node=dialog.current
    node.showModal()
    return ()=>node.close()
  },[])
  const [near,loaded]=useState(null),[problem,report]=useState('')
  useEffect(()=>{
    const controller=new AbortController()
    api('waypoints/'+point.id+'/tracks',{signal:controller.signal}).then(loaded)
      .catch(e=>{if(!controller.signal.aborted)report(e.message)})
    return ()=>controller.abort()
  },[point.id,api])
  const field=k=>({value:form[k],onChange:e=>set({...form,[k]:e.target.value})})
  const selected=new Set(form.tracks)
  const linked=new Set(point.tracks)
  const rows=tracks.filter(t=>linked.has(t.id)||near?.distances[t.id]!=null&&matches(query,t.title,t.meta.Trackname,t.filename,t.start,date(t.start)))
    .sort((a,b)=>linked.has(b.id)-linked.has(a.id)||(near?near.distances[a.id]-near.distances[b.id]:0))
  return <dialog ref={dialog} className="bulk wp-library" aria-label="Wegpunkt bearbeiten"
    onCancel={e=>{e.preventDefault();if(!pending)close()}}>
    <h2>Wegpunkt bearbeiten</h2>
    <form onSubmit={e=>{
      e.preventDefault()
      if(point.tracks.some(id=>!selected.has(id)&&point.visits[id])&&
        !confirm('Mit den entfernten Zuordnungen gehen die zugehörigen Notizen und Besuchszeiten verloren. Fortfahren?'))return
      save({...form,previous:point.tracks,action:'save'})
    }}>
      <fieldset disabled={pending}>
        <label>Name<input required maxLength={120} {...field('name')}/></label>
        <label>Kategorie<select {...field('category_id')}>{categories.filter(c=>c.enabled||c.id===point.category_id)
          .map(c=><option key={c.id} value={c.id}>{c.name}{c.enabled?'':' (inaktiv)'}</option>)}</select></label>
        <PointStatus form={form} set={set}/>
        <label>Beschreibung<textarea rows="3" maxLength={4000} {...field('description')}/></label>
        <small>{point.latitude.toFixed(6)}, {point.longitude.toFixed(6)} · Position in der Trackansicht korrigieren</small>
        <label>Tracks zuordnen ({selected.size})<input type="search" placeholder="Name, Datei oder Datum" value={query} onChange={e=>search(e.target.value)}/></label>
        {near?<small>Suchradius {near.radius} m · {Object.values(near.distances).filter(m=>m<=near.radius).length} von {tracks.length} Tracks im Umkreis</small>:
          <small role="status">{problem||'Abstände werden berechnet …'}</small>}
        <div className="bulk-rows">{rows.map(t=><label key={t.id}>
          <input type="checkbox" checked={selected.has(t.id)} onChange={e=>{
            const next=new Set(selected)
            if(e.target.checked)next.add(t.id)
            else next.delete(t.id)
            set({...form,tracks:[...next]})
          }}/> {t.meta.Trackname||t.title} <small>{date(t.start)} · {t.filename}
          {near?.distances[t.id]!=null&&' · '+Math.round(near.distances[t.id])+' m'+(near.distances[t.id]>near.radius?' (außerhalb)':'')}</small>
        </label>)}{!rows.length&&<p>Keine passenden Tracks.</p>}</div>
        <small>{selected.size?'Änderungen gelten für alle zugeordneten Tracks.':'Mindestens einen Track auswählen.'}</small>
        {error&&<p role="alert">{error}</p>}
        <footer>
          <button type="button" className="danger" onClick={()=>{
            if(confirm('„'+point.name+'“ endgültig aus allen zugeordneten Tracks ('+point.tracks.length+') löschen?'))
              save({...point,previous:point.tracks,action:'remove'})
          }}>Überall löschen</button>
          <button type="button" onClick={close}>Abbrechen</button>
          <button className="primary" disabled={!selected.size||!form.name.trim()}>Speichern</button>
        </footer>
      </fieldset>
    </form>
  </dialog>
}

function matches(query,...fields){
  return fields.join(' ').toLocaleLowerCase('de').includes(query.trim().toLocaleLowerCase('de'))
}

export function WaypointVisits({point,byId,show,busy}){
  return <>
    {point.description&&<p className="wp-description">{point.description}</p>}
    <div className="wp-row">{point.tracks.map(id=>{
      const t=byId.get(id)
      return t&&<div className="wp-track-visit" key={id}><button title={t.filename} disabled={busy} onClick={()=>show(id,null)}>{t.meta.Trackname||t.title} · {date(t.start)||t.filename}</button><Visit visit={point.visits[id]}/></div>
    })}</div>
  </>
}

export function WaypointCard({point:p,category,byId,show,busy,edit}){
  const [expanded,setExpanded]=useState(false)
  const detailsId=useId()
  return <article style={{borderLeftColor:category?.color}}>
    <div className="wp-library-header">
      <button type="button" className="wp-library-toggle" aria-expanded={expanded} aria-controls={detailsId}
        onClick={()=>setExpanded(open=>!open)}>
        <span className="wp-chevron" aria-hidden="true"/>
        <span className="wp-library-title">
          <strong>{p.name}</strong>
          <small>{[category?.name,!p.active&&'Nicht mehr vorhanden'].filter(Boolean).join(' · ')}</small>
        </span>
        <span className="wp-track-count">{p.tracks.length} {p.tracks.length===1?'Track':'Tracks'}</span>
      </button>
      <button type="button" disabled={busy} onClick={()=>edit(p)}>Bearbeiten</button>
    </div>
    <div id={detailsId} hidden={!expanded} className="wp-library-details">
      {expanded&&<WaypointVisits point={p} byId={byId} show={show} busy={busy}/>}
    </div>
  </article>
}

export default function WaypointLibrary({tracks,api,show,changed,busy,lock}){
  const [data,set]=useState(null),[error,fail]=useState(''),[draft,edit]=useState(null)
  const [status,setStatus]=useState('')
  const [query,search]=useState(''),[category,filter]=useState(''),[version,reload]=useState(0)
  useEffect(()=>{
    const controller=new AbortController()
    fail('')
    api('waypoints',{signal:controller.signal}).then(set).catch(e=>{if(!controller.signal.aborted)fail(e.message)})
    return ()=>controller.abort()
  },[version,api])
  async function save(form){
    lock(true);fail('')
    try{
      const {visits,...payload}=form
      set(await api('waypoints',{method:'POST',body:JSON.stringify(payload)}))
      edit(null);changed()
    }catch(e){fail(e.message)}finally{lock(false)}
  }
  const byId=new Map(tracks.map(t=>[t.id,t]))
  const cats=new Map(data?.categories.map(c=>[c.id,c]))
  const items=data?.items.filter(p=>(!status||p.active===Number(status))&&(!category||p.category_id===category)&&matches(query,p.name,p.description,cats.get(p.category_id)?.name,...Object.values(p.visits).map(v=>v.note)))
  return <section className="imports wp-library">
    <div className="wp-row">
      <input type="search" aria-label="Wegpunkte suchen" placeholder="Name, Beschreibung oder Notiz suchen" value={query} onChange={e=>search(e.target.value)}/>
      <select aria-label="Status filtern" value={status} onChange={e=>setStatus(e.target.value)}>
        <option value="">Alle Status</option><option value="1">Aktiv</option><option value="0">Nicht mehr vorhanden</option>
      </select>
      <select aria-label="Kategorie filtern" value={category} onChange={e=>filter(e.target.value)}>
        <option value="">Alle Kategorien</option>
        {data?.categories.map(c=><option key={c.id} value={c.id}>{c.name}</option>)}
      </select>
      <button disabled={busy} onClick={()=>reload(v=>v+1)}>Neu laden</button>
    </div>
    {!draft&&error&&<p role="alert">{error}</p>}
    {!data&&!error&&<p>Lädt …</p>}
    {data&&<p role="status">{items.length} von {data.items.length} Wegpunkten</p>}
    {items?.map(p=><WaypointCard key={p.id} point={p} category={cats.get(p.category_id)}
      byId={byId} show={show} busy={busy} edit={point=>{fail('');edit(point)}}/>)}
    {draft&&<Editor api={api} point={draft} categories={data.categories} tracks={tracks} pending={busy} error={error}
      close={()=>{edit(null);if(error)reload(v=>v+1)}} save={save}/>}
  </section>
}
