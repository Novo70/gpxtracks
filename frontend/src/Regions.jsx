import React,{useEffect,useState} from 'react'

const size=n=>(n/1048576).toLocaleString('de-DE',{maximumFractionDigits:1})+' MiB'
const date=t=>new Date(t*1000).toLocaleString('de-DE',{dateStyle:'medium',timeStyle:'short'})
const order=(a,b)=>a.name.localeCompare(b.name,'de')
const hints={'islas-baleares':'Balearen (inkl. Mallorca)','canary-islands':'Kanarische Inseln (inkl. La Palma)',
  spain:'Spanien gesamt (ohne Kanaren)',portugal:'Portugal gesamt',denmark:'Dänemark (ohne Färöer)'}

export default function Regions({initial,api,reload,Group,configureGroup}){
  const [country,selectCountry]=useState('germany')
  const [selected,choose]=useState('hessen')
  const [status,set]=useState(null)
  const [error,warn]=useState('')
  const [busy,send]=useState('')
  const [version,refresh]=useState(0)
  const [sizes,setSizes]=useState({})
  const [probe,check]=useState('')
  useEffect(()=>{
    let closed=false,timer,all
    async function read(){
      try{
        let data=await api(all?'osm?compact=true':'osm')
        if(closed)return
        if(all&&data.catalog_updated!==all.catalog_updated){
          data=await api('osm')
          if(closed)return
          all=null
        }
        if(!all)all=data
        const files=new Map(data.regions.map(r=>[r.id,r]))
        set({...data,regions:all.regions.map(r=>files.get(r.id)||{...r,bytes:0,updated:null})})
        timer=setTimeout(read,data.job.active||(initial.osm_mode!=='online'&&data.ready<data.total)?2000:10000)
      }catch(e){if(!closed){warn(e.message);timer=setTimeout(read,10000)}}
    }
    read()
    return ()=>{closed=true;clearTimeout(timer)}
  },[api,version,initial.osm_mode])
  useEffect(()=>{
    if(!probe)return
    const controller=new AbortController()
    const timer=setTimeout(async()=>{
      let length=null
      try{
        const data=await api('osm/'+probe+'/size',{method:'POST',signal:controller.signal})
        length=data.bytes
      }catch{/* Size previews are optional. */}
      if(!controller.signal.aborted){
        setSizes(old=>({...old,[probe]:length}))
        check('')
      }
    },350)
    return ()=>{clearTimeout(timer);controller.abort()}
  },[probe,api])
  const regions=status?.regions||[]
  const byId=new Map(regions.map(r=>[r.id,r]))
  const countries=regions.filter(r=>!r.parents.length).sort(order)
  const choices=regions.filter(r=>r.parents.at(-1)===country).sort(order)
  const job=status?.job||{}
  const installed=regions.filter(r=>r.bytes).sort(order)
  const summary=job.active?[byId.get(job.key)?.name,job.phase,job.received?size(job.received):''].filter(Boolean).join(' · '):
    status?installed.length+(installed.length===1?' Region':' Regionen')+' installiert':''
  const selectedRegion=byId.get(selected)
  const blocked=!!busy||job.active||!status
  const conflicts=id=>installed.filter(r=>byId.get(id)?.overlaps.includes(r.id)).map(r=>r.name).join(', ')
  const overlap=conflicts(selected)
  function changeRegion(id){
    choose(id)
    check(id&&!sizes[id]?id:'')
  }
  function changeCountry(id){
    selectCountry(id)
    changeRegion(regions.some(r=>r.parents.at(-1)===id)?'':id)
  }
  function option(r){
    const parent=r.parents.length>1?byId.get(r.parents[0]).name+' › ':''
    const name=hints[r.id]||(r.id===country&&choices.length?r.name+' gesamt':parent+r.name)
    return <option key={r.id} value={r.id}>{name}{r.bytes?' · installiert':''}</option>
  }
  async function run(id,action){
    if(action==='update'){
      const notes=[]
      if(!byId.get(id).bytes&&conflicts(id))notes.push('Überschneidung mit installierten Regionen: '+conflicts(id)+'.')
      if(id==='germany'||sizes[id]>1024**3)notes.push('Dieser Import kann den Arbeitsspeicher eines NAS übersteigen.')
      if(notes.length&&!window.confirm(notes.join(' ')+' Trotzdem starten?'))return
    }
    if(action==='remove'&&!window.confirm('Lokale Regionsdaten für '+byId.get(id).name+' entfernen? Deine GPX-Tracks bleiben erhalten.'+(initial.osm_mode==='hybrid'?' Für die entstehende Lücke sind Online-Abfragen möglich.':'')))return
    send(action||'reindex')
    warn('')
    try{
      await api('osm/'+(action?id+'/'+action:'reindex'),{method:'POST'})
      if(id==='catalog')setSizes({})
      refresh(n=>n+1)
    }catch(e){warn(e.message)}
    finally{send('')}
  }
  return <>
    {error&&<p role="alert">{error}</p>}
    <Group title="Lokale OSM-Regionen" summary={summary||'Regionen werden geladen …'}>
    <div className="regions">
    <div className="region-picker">
      <b>Region hinzufügen</b>
      <div className="region-selectors">
        <label>Land oder Gebiet
          <select value={country} disabled={!status} onChange={e=>changeCountry(e.target.value)}>
            {countries.map(r=><option key={r.id} value={r.id}>{r.name}</option>)}
          </select>
        </label>
        <label>Region
          <select value={selected} disabled={!status} onChange={e=>changeRegion(e.target.value)}>
            {choices.length>0&&<option value="">Region auswählen …</option>}
            {byId.has(country)&&option(byId.get(country))}
            {choices.map(option)}
          </select>
        </label>
        <button className="region-download" type="button" disabled={blocked||!selectedRegion} onClick={()=>run(selected,'update')}>
          {selectedRegion?.bytes?'Aktualisieren':'Herunterladen'}</button>
      </div>
      <div className="region-size" role="status">
        {selectedRegion&&(probe===selected?'Downloadgröße wird ermittelt …':sizes[selected]?
          'Download · '+size(sizes[selected]):<button type="button" disabled={!!busy} onClick={()=>check(selected)}>
            {sizes[selected]===null?'Größe unbekannt · erneut prüfen':'Downloadgröße prüfen'}</button>)}
      </div>
      {country==='spain'&&<small>Der Spanien-Auszug enthält die Balearen. Für La Palma die Kanarischen Inseln separat laden.</small>}
      {overlap&&<p className="region-overlap">Überschneidung mit installierten Regionen: {overlap}.</p>}
      <small>Beim Wechsel der Region wird die Downloadgröße bei Geofabrik abgefragt. Für ein NAS mit wenig Arbeitsspeicher kleinere Regionen wählen.</small>
    </div>
    {installed.length>0&&<b>Installierte Regionen · {installed.length}</b>}
    {job.key&&<div className="region-job" role="status">
      <b>{regions.find(r=>r.id===job.key)?.name}</b> · {job.phase}
      {!!job.received&&<> · {size(job.received)}{job.total?' von '+size(job.total):''}</>}
      {job.active&&<progress aria-label="Regionsimport" max={job.total||1} value={job.total?job.received:undefined}/>}
    </div>}
    {installed.map(r=><div key={r.id} className="region-row installed">
      <div><b>{r.name}</b><small>{r.parents.length>0&&byId.get(r.parents.at(-1)).name+' · '}{date(r.updated)} · {size(r.bytes)}</small></div>
      <button type="button" disabled={blocked} onClick={()=>run(r.id,'update')}>Aktualisieren</button>
      <button type="button" className="danger" disabled={blocked} onClick={()=>run(r.id,'remove')}>Entfernen</button>
    </div>)}
    <small><a href="https://www.openstreetmap.org/copyright">© OpenStreetMap-Mitwirkende · ODbL</a> · Auszüge von Geofabrik</small>
    </div>
    </Group>
    <Group title="Regionskatalog" summary={status?regions.length+' Länder und Regionen verfügbar':
      error?'Regionsliste nicht verfügbar':'Regionsliste wird geladen …'}>
      <div className="region-catalog">
        <div>
          <div>Datenquelle <b>Geofabrik</b></div>
          {status&&<small>{status.catalog_updated?'Letzte Aktualisierung am '+date(status.catalog_updated):'Mitgelieferter Katalog'}</small>}
          <p>Die Aktualisierung lädt die aktuelle Liste der verfügbaren Länder und Regionen. Bereits installierte Kartendaten bleiben unverändert.</p>
        </div>
        <button type="button" disabled={blocked} onClick={()=>run('catalog')}>{busy==='catalog'?'Regionsliste wird aktualisiert …':'Regionsliste aktualisieren'}</button>
      </div>
    </Group>
    <Group title="Lokale Auswertung" summary={initial.osm_mode==='online'?'Deaktiviert':status?
      status.ready+' / '+status.total+' Tracks · '+status.errors+' Fehler':'Stand wird geladen …'}>
      {initial.osm_mode==='online'&&<button type="button" onClick={()=>configureGroup('osm')}>Lokale Auswertung in den Einstellungen aktivieren</button>}
    {status&&initial.osm_mode!=='online'&&<div className="region-row">
      <div>Lokale Auswertung · {status.ready} / {status.total} Tracks{status.errors?' · '+status.errors+' Fehler':''}</div>
      <button type="button" disabled={blocked} onClick={()=>run()}>Neu auswerten</button>
      <button type="button" onClick={reload}>Ansicht aktualisieren</button>
    </div>}
    </Group>
  </>
}
