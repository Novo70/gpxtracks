import Panel from './Panel'
import React,{useEffect,useState} from 'react'
import {CircleMarker,Popup,Tooltip,useMap} from './MapLayers'

const km=value=>'km '+value.toLocaleString('de-DE',{maximumFractionDigits:2})

export function useRoute(id,settings,api,version,updateEnds){
  const [record,set]=useState(null)
  const enabled=(!!settings&&settings.osm_mode!=='online')||!!settings?.reverse||!!settings?.overpass
  useEffect(()=>{
    set(null)
    if(!enabled||!id)return
    const controller=new AbortController()
    let timer
    async function read(){
      try{
        const data=await api('tracks/'+id+'/route',{signal:controller.signal})
        if(controller.signal.aborted)return
        set({id,...data})
        if(data.refresh.places){
          const ends=await api('locations/tracks',{signal:controller.signal})
          if(!controller.signal.aborted)updateEnds(ends)
        }
        const placesPending=!data.blocked&&(data.pending||data.refresh.places?.pending)
        const poisPending=data.state===0||data.state===-2||(data.state===1&&data.areas_total==null)
        if(placesPending||data.refresh.pois?.pending||poisPending||data.preparing){
          const wait=data.wait||0
          timer=setTimeout(read,placesPending||data.preparing?3000:data.areas_total==null?3000:wait>60?60000:wait>5?15000:(data.state!==0||settings.poi_auto!=='1')?30000:3000)
        }
      }catch(e){
        if(!controller.signal.aborted)set({id,error:e.message})
      }
    }
    read()
    return ()=>{clearTimeout(timer);controller.abort()}
  },[id,settings,api,enabled,version,updateEnds])
  return enabled?(record?.id===id?record:null):false
}

export function Sights({data,focus}){
  const map=useMap()
  useEffect(()=>{
    if(focus&&focus.id===data?.id)map.setView([focus.lat,focus.lon],Math.max(map.getZoom(),15))
  },[focus,map,data?.id])
  return data?.pois?.map(p=><CircleMarker key={p.osm} center={[p.lat,p.lon]} radius={focus?.osm===p.osm?9:6}
    pathOptions={{color:'#fff',weight:2,fillColor:'#a14309',fillOpacity:1}}>
    <Tooltip>{p.name}</Tooltip>
    <Popup><b>{p.name}</b><br/>{p.category} · {km(p.km)} · {Math.round(p.meters)} m Abstand</Popup>
  </CircleMarker>)
}

export function ManualSearch({id,data,settings,api,reload}){
  const [sending,setSending]=useState(false)
  const [error,setError]=useState('')
  async function start(kind){
    setSending(true);setError('')
    try{
      await api('tracks/'+id+'/refresh/'+kind,{method:'POST'})
      reload(v=>v+1)
    }catch(e){setError(e.message)}
    finally{setSending(false)}
  }
  if(settings?.osm_mode==='local'||(settings?.osm_mode==='hybrid'&&data?.missing===0))return null
  const services=[['places','Orte',settings?.reverse],['pois','POIs',settings?.overpass]]
  return <Panel className="track-refresh" name="refresh" title={<>Orts- und POI-Daten aktualisieren
      <span aria-live="polite">
        {services.map(([kind,title])=>{
          const job=data?.refresh?.[kind]
          if(!job?.pending&&!job?.errors)return null
          const state=kind==='places'&&data.blocked?'API-Schlüssel prüfen':job.wait>0?'pausiert':'läuft'
          return <small key={kind}>{title}: {job.pending?state+' · '+(job.total-job.pending)+'/'+job.total:''}
            {job.errors>0&&<strong>{job.pending?' · ':''}{job.errors} Fehler</strong>}</small>
        })}
        {(error||data?.error)&&<small>{error||data.error}</small>}
      </span>
    </>}>
    <small>Bei aktiver Automatik werden die Daten selbstständig ermittelt. Nutze die manuelle Aktualisierung für Tests oder bei fehlenden Angaben. Sie verbraucht zusätzliches API-Kontingent.</small>
    {services.map(([kind,title,provider])=>{
      const job=data?.refresh?.[kind]
      const blocked=kind==='places'&&data?.blocked
      return <div key={kind} className="manual-search">
        <button type="button" disabled={!provider||sending||data===null||!!job?.pending||blocked}
          onClick={()=>start(kind)}>{title} neu suchen</button>
        <small role="status">{!provider?'Dienst in den Einstellungen aktivieren.':blocked?'API-Schlüssel prüfen.':
          job?<>{job.pending?'Läuft':'Abgeschlossen'} · {job.total-job.pending}/{job.total}
            {job.wait>0?' · Pause: '+job.wait+' s':''}
            {job.errors>0?' · Fehler: '+job.errors+' (Protokoll prüfen)':''}</>:
          kind==='places'?(settings.route_places==='1'?'Start, Ziel und Zwischenorte':'Start und Ziel'):'Abstand je Kategorie'}</small>
      </div>
    })}
    <small>Bisherige Ergebnisse bleiben bis zur Aktualisierung sichtbar.</small>
  </Panel>
}

export function AlongRoute({data,focus,settings,pois=false}){
  const local=settings&&settings.osm_mode!=='online'
  const online=settings?.osm_mode!=='local'
  if(!local&&settings?.route_places!=='1'&&!settings?.overpass)return null
  if(pois&&(!data||data.error||!(local||settings.overpass)))return null
  if(data===false)return <small>Orte und Sehenswürdigkeiten in den Einstellungen aktivieren.</small>
  if(!data||data.error)return <small>{data?.error||'Streckeninformationen werden geladen …'}</small>
  return <div className="along">
    {!pois&&<>
    {local&&<small role="status">{data.local_state==='error'?'Lokale Auswertung fehlgeschlagen. Protokoll prüfen.':
      data.local_state==='pending'?'Lokale Daten werden ausgewertet …':
      (data.regions?.length?'Lokal · '+data.regions.join(', '):'Keine passende Region installiert')+
      (data.missing?' · '+data.missing+' Stichproben außerhalb der Regionen':'')}</small>}
    {(local||settings.route_places==='1')&&<>
      <b>Orte</b>
      <ol>{data.towns.map((t,i)=><li key={i} title={t.label}><small>{km(t.km)}</small>{t.name}
        {t.meters>0&&<small>{Math.round(t.meters)} m Abstand</small>}</li>)}</ol>
      <small>{data.preparing?'Stichproben werden vorbereitet.':data.pending?
        (data.blocked?'API-Schlüssel prüfen.':data.pending+' Positionen noch offen.'):
        !data.towns.length?'Keine Ortsnamen ermittelt.':'Kilometerangaben sind Näherungswerte.'}
        {data.errors>0&&' · '+data.errors+' Fehler'}</small>
    </>}
    {!!data.municipalities?.length&&<small>Gemeinden · {data.municipalities.map(m=>m.name).join(', ')}</small>}
    </>}
    {pois&&<Panel name="pois" title={'Sehenswürdigkeiten ('+data.pois.length+')'}>
      {online&&settings.overpass&&(!local||data.missing>0)&&<>
      {data.state!==1&&settings.poi_auto==='0'&&<small>Automatische POI-Abfragen ausgeschaltet.</small>}
      <small>{data.areas_total==null?'Gebiete werden vorbereitet …':
        data.areas_done+' von '+data.areas_total+' Gebieten ausgewertet'+(data.state===1?'':' · Ergebnis noch unvollständig')}</small>
      {data.state===-2&&<small>Wiederholung vorgemerkt.</small>}
      {data.state===-1&&<small>Fehlgeschlagene Gebiete unter Dienste & Regionen erneut versuchen.</small>}
      {data.state===1&&data.areas_total!=null&&!data.pois.length&&<small>Keine Treffer im gewählten Abstand.</small>}
      </>}
      {data.pois.map(p=><button type="button" className="sight" key={p.osm}
        onClick={()=>focus({...p,id:data.id})}>
        <span>{km(p.km)} · {p.name}</span><small>{p.category} · {Math.round(p.meters)} m Abstand</small>
      </button>)}
    </Panel>}
  </div>
}

function Categories({values,set}){
  const options=values.categories
  function change(code,patch){
    set({...values,categories:{...options,[code]:{...options[code],...patch}}})
  }
  function reset(){
    set({...values,categories:Object.fromEntries(Object.entries(options).map(([k,v])=>
      [k,{...v,enabled:v.default_enabled,meters:v.default_meters}]))})
  }
  return <details className="categories">
    <summary>Kategorien und Suchradien · {Object.values(options).filter(v=>v.enabled).length} von {Object.keys(options).length} aktiv</summary>
    <small>Abstand zur Strecke in Metern. Änderungen gelten nach dem Speichern für Anzeige und Suche.</small>
    <table><thead><tr><th>Kategorie</th><th>Abstand (m)</th></tr></thead>
      <tbody>{Object.entries(options).map(([code,item])=><tr key={code}>
        <td><label><input type="checkbox" checked={item.enabled} onChange={e=>change(code,{enabled:e.target.checked})}/> {item.name}</label></td>
        <td><input aria-label={'Abstand: '+item.name} type="number" min="10" max="1000" required
          value={item.meters} onChange={e=>change(code,{meters:e.target.value===''?'':Number(e.target.value)})}/></td>
      </tr>)}</tbody>
    </table>
    <button type="button" onClick={reset}>Standardwerte wiederherstellen</button>
  </details>
}

function OverpassSettings({values,set,bind}){
  const servers=Object.entries(values.overpass_servers)
  const backup=servers.find(([url])=>url!==values.overpass)
  const [custom,chooseCustom]=useState(!!values.overpass&&!values.overpass_servers[values.overpass])
  return <>
    <h2>Overpass für Sehenswürdigkeiten</h2>
    <label>Primärer Server
      <select value={custom?'custom':values.overpass} onChange={e=>{
        const url=e.target.value
        chooseCustom(url==='custom')
        set({...values,overpass:url==='custom'?'':url})
      }}>
        {servers.map(([url,name])=><option key={url} value={url}>{name} · {new URL(url).hostname}</option>)}
        <option value="custom">Eigene Adresse</option>
      </select>
    </label>
    {custom?<label>Overpass-API<input type="url" required {...bind('overpass')}/></label>:
      values.overpass&&<><label><input type="checkbox" checked={values.poi_failover==='1'}
        onChange={e=>set({...values,poi_failover:e.target.checked?'1':'0'})}/> Bei Dienststörungen automatisch zu {backup[1]} wechseln</label>
        <small>Beide Server teilen sich Gebietsdaten und Tageskontingent. Zum gezielten Test eines Servers den Wechsel ausschalten.</small></>}
    <div className="fields">
      {!custom&&values.overpass&&values.poi_failover==='1'&&<label>Wechsel nach Dienstfehlern in Folge<input type="number" min="1" max="7" required {...bind('poi_switch_after')}/></label>}
      <label>Zeitlimit für Verbindung und Empfang (s)<input type="number" min="30" max="180" required {...bind('poi_timeout')}/></label>
      <label>Abfragen pro UTC-Tag<input type="number" min="1" max="1000" required {...bind('poi_daily')}/></label>
      <label>Mindestpause zwischen Abfragen (s)<input type="number" min="10" max="3600" required {...bind('poi_interval')}/></label>
    </div>
  </>
}

export function RouteSettings({values,set,bind,online,toggle}){
  return <>
    {values.osm_mode!=='local'&&<>
      <label><input type="checkbox" checked={online} onChange={toggle}/> Overpass verwenden</label>
      {online&&<>
    <OverpassSettings values={values} set={set} bind={bind}/>
    <label><input type="checkbox" checked={values.poi_auto==='1'}
      onChange={e=>set({...values,poi_auto:e.target.checked?'1':'0'})}/> POIs automatisch abfragen</label>
    <small>Mit gespeicherter Overpass-Adresse bleiben manuelle Suchen und vorhandene Treffer auch ohne Automatik verfügbar. Bereits beauftragte manuelle Suchen laufen weiter. Overpass erhält Gebietsausschnitte, der Ortsdienst gerundete Punkte.</small>
    <label><input type="checkbox" checked={values.poi_log_all==='1'}
      onChange={e=>set({...values,poi_log_all:e.target.checked?'1':'0'})}/> Alle Overpass-Abrufe protokollieren</label>
    <small>Für Tests einschalten. Sonst werden nur Fehler und Abrufe über 10 Sekunden oder über 2 MiB protokolliert.</small>
      </>}
    </>}
    <Categories values={values} set={set}/>
  </>
}
