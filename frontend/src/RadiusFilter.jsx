import React,{useEffect,useRef,useState} from 'react'

export default function RadiusFilter({settings,api,point,setPoint,place,setPlace,radius,setR,
    pick,togglePick,clear,busy,applied,show,expanded}){
  const [results,setResults]=useState([])
  const [notice,notify]=useState('')
  const [online,request]=useState(false)
  const [manual,coordinates]=useState(false)
  const [active,highlight]=useState(-1)
  const input=useRef(null)
  const mode=settings?.osm_mode
  const local=mode==='local'||mode==='hybrid'
  const canSend=mode!=='local'&&settings?.geocoder
  const q=place.trim()
  const pending=!point&&q.length>=2
  useEffect(()=>{
    highlight(-1)
    setResults([])
    notify('')
    if(!expanded||!pending){
      request(false)
      return
    }
    if(!local&&!online)return
    const controller=new AbortController()
    const {signal}=controller
    const timer=setTimeout(async()=>{
      notify(online?'Online-Suche läuft …':'Lokale Suche läuft …')
      try{
        const hits=online?
          await api('places?'+new URLSearchParams({q,online:true}),{method:'POST',signal}):
          await api('places/local',{method:'POST',body:q,signal})
        if(signal.aborted)return
        setResults(hits)
        notify(hits.length?(online?'Online-Treffer':'Lokale Treffer')+' · Mittelpunkt auswählen':
          online?'Kein Online-Treffer.':'Kein Treffer in den installierten Regionen.')
      }catch(e){if(!signal.aborted)notify(e.message)}
    },online?0:280)
    return ()=>{clearTimeout(timer);controller.abort()}
  },[expanded,q,pending,local,online,api,mode])
  function choose(hit){
    setPlace(hit.area?hit.name+', '+hit.area:hit.name)
    setPoint(hit.lat+', '+hit.lon)
    request(false)
    coordinates(false)
    if(pick)togglePick()
    input.current.focus()
  }
  function keyboard(e){
    if(e.key==='Escape'){
      setResults([]);highlight(-1);notify('');request(false)
    }else if(results.length&&['ArrowDown','ArrowUp'].includes(e.key)){
      e.preventDefault()
      const i=e.key==='ArrowDown'?(active+1)%results.length:active<=0?results.length-1:active-1
      highlight(i)
      document.getElementById('place-'+i)?.scrollIntoView({block:'nearest'})
    }else if(e.key==='Enter'&&q&&!point){
      e.preventDefault()
      if(results[active]||results.length===1)choose(results[active]||results[0])
      else if(!local&&canSend&&pending&&!online)request(true)
      else if(results.length)notify('Bitte einen Mittelpunkt auswählen.')
      else if(!pending)notify('Bitte mindestens zwei Zeichen eingeben.')
    }
  }
  return <div className="radius-filter">
    <div className="radius-heading">
      <button className="filter-toggle" type="button" aria-expanded={expanded} aria-controls="radius-fields" onClick={()=>{request(false);if(pick)togglePick();show(!expanded)}}>
        <span>Umkreissuche</span>
        {applied&&<small>{applied}</small>}
      </button>
      {(point||q||applied||pick)&&<button type="button" disabled={busy} aria-label="Umkreis entfernen"
        title="Umkreis entfernen" onClick={()=>{request(false);coordinates(false);clear()}}>×</button>}
    </div>
    <div id="radius-fields" hidden={!expanded}>
      <label>Mittelpunkt
        <input ref={input} value={place} disabled={busy} maxLength={150} autoComplete="off"
          placeholder="Ortsname eingeben" role="combobox" aria-autocomplete="list" aria-expanded={!!results.length}
          aria-controls="place-results" aria-activedescendant={active>=0?'place-'+active:undefined}
          onKeyDown={keyboard} onChange={e=>{
            setPlace(e.target.value);setPoint('');request(false);coordinates(false)
            if(pick)togglePick()
          }}/>
      </label>
      <small role="status">{notice}</small>
      <div id="place-results" role="listbox" aria-label="Ortsvorschläge" hidden={!results.length}>
        {results.map((hit,i)=><button type="button" key={i} id={'place-'+i} role="option"
          tabIndex={-1} aria-selected={active===i} onClick={()=>choose(hit)}>
          {hit.name}{hit.area&&<small>{hit.area}</small>}
        </button>)}
      </div>
      {local&&!q&&!point&&<small>Ab zwei Zeichen in installierten Regionen suchen.</small>}
      {!local&&!canSend&&<small>Kein Ortsdienst eingerichtet. Karte oder Koordinaten verwenden.</small>}
      {canSend&&!point&&<button type="button" disabled={!pending||busy}
        onClick={()=>request(!online)}>{online?(local?'Zur lokalen Suche':'Online-Suche schließen'):
          local?'Weitere Orte online suchen':'Ort online suchen'}</button>}
      {point&&!place&&<small>Suchpunkt · {point}</small>}
      <button type="button" onClick={togglePick}>{pick?'Kartenauswahl abbrechen':'Punkt auf Karte wählen'}</button>
      <details className="advanced" open={manual} onToggle={e=>coordinates(e.currentTarget.open)}>
        <summary>Koordinaten eingeben</summary>
        <label>Breite, Länge<input placeholder="51.3, 9.5" value={point} onChange={e=>{
          setPoint(e.target.value);setPlace('');request(false)
          if(pick)togglePick()
        }}/></label>
      </details>
      <label>Radius (km)<input type="number" min={point?".1":undefined} max={point?"1000":undefined} required={!!point} step="any"
        value={radius} onChange={e=>setR(e.target.value)}/></label>
      {canSend&&settings.provider==='maps_co'&&<small>Ortsdaten: Geocode.maps.co</small>}
    </div>
  </div>
}
