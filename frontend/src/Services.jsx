import React,{useEffect,useState} from 'react'
import Regions from './Regions'

export function Service({title,summary,children}){
  return <details className="service">
    <summary>{title}<small>{summary}</small></summary>
    <div>{children}</div>
  </details>
}

export default function Services(props){
  return <>
    <p>Aktionen werden sofort ausgeführt. Die Datenquellen und Abfrageintervalle legst du in den Einstellungen fest.</p>
    <Regions {...props} Group={Service}/>
    <LocationStatus {...props}/>
    <RouteStatus {...props}/>
  </>
}

function Setup({initial,configureGroup,route=false,busy}){
  const local=initial.osm_mode==='local'
  const link=(group,text)=><button type="button" disabled={busy} onClick={()=>configureGroup(group)}>{text}</button>
  if(local)return <>
    <p>„Nur lokal“ schließt Online-Abfragen aus. Wähle zuerst eine Datenquelle mit Online-Diensten.</p>
    {link('osm','Datenquelle in den Einstellungen ändern')}
  </>
  return <>
    {link('places',route?'Zwischenorte in den Einstellungen aktivieren':'Ortsdienst in den Einstellungen aktivieren')}{' '}
    {route&&link('route','Overpass in den Einstellungen aktivieren')}
  </>
}

function LocationStatus({initial,api,busy,reload,configureGroup}){
  const [notice,notify]=useState('')
  const [status,update]=useState(null)
  useEffect(()=>{
    if(!initial.reverse||initial.osm_mode==='local')return
    const poll=()=>api('locations').then(update).catch(e=>update({error:e.message}))
    poll()
    const timer=setInterval(poll,5000)
    return ()=>clearInterval(timer)
  },[initial,api])
  const enabled=initial.osm_mode!=='local'&&(initial.reverse||initial.geocoder)
  const summary=!enabled?'Deaktiviert':!initial.reverse?'Nur Umkreissuche':status?.error||(
    status?status.done+' / '+status.total+' Positionen · '+status.failed+' Fehler':'Stand wird geladen …')
  return <Service title="Online-Ortsdienst" summary={summary}>
    {!enabled?<Setup initial={initial} configureGroup={configureGroup} busy={busy}/>:<>
        {status&&(status.error?<p>{status.error}</p>:<p role="status">
          {status.blocked&&<strong>Zuordnung pausiert: API-Schlüssel fehlt oder wurde abgelehnt. Bitte neu hinterlegen. </strong>}
          {status.done} von {status.total} Positionen zugeordnet · {status.missing} ohne Treffer · {status.failed} fehlgeschlagen
          {status.wait>5&&' · Pause: '+status.wait+' s'}{' '}
          <button type="button" disabled={busy} onClick={reload}>Trackliste aktualisieren</button>
          {status.failed>0&&<button type="button" onClick={()=>api('locations/retry',{method:'POST'}).then(data=>{update(data);reload()}).catch(e=>update({error:e.message}))}>Fehler erneut versuchen</button>}
        </p>)}
        {(initial.geocoder||initial.reverse)&&<><button type="button" disabled={busy} onClick={async()=>{
          try{
            await api('pause/places',{method:'POST'})
            if(initial.reverse)update(await api('locations'))
            notify('Lokale Ortsdienst-Pausen aufgehoben. Mindestpause und Anbieterfristen bleiben wirksam.')
          }catch(e){notify(e.message)}
        }}>Lokale Ortsdienst-Pausen zurücksetzen</button>
        <small role="status">{notice||'Bei Schlüsselwechsel zuerst die Einstellungen speichern.'}</small></>}

    </>}
  </Service>
}

function RouteStatus({initial,api,configureGroup,busy}){
  const [status,update]=useState(null)
  const [reload,recheck]=useState(0)
  const [notice,notify]=useState('')
  const [sending,send]=useState(false)
  const date=t=>new Date(t*1000).toLocaleString('de-DE',{dateStyle:'short',timeStyle:'medium'})
  async function action(path,message){
    if(path==='pause/budget'&&!window.confirm('Weitere '+status.maximum+' Overpass-Abfragen für heute freigeben? Die bisherigen Aufrufe bleiben gezählt. Anbieterfristen gelten weiter.'))return
    send(true)
    try{
      await api(path,{method:'POST'})
      notify(message)
      recheck(n=>n+1)
    }catch(e){notify(e.message)}
    finally{send(false)}
  }
  useEffect(()=>{
    if(initial.osm_mode==='local'||(!initial.overpass&&initial.route_places!=='1'))return
    let timer,closed=false
    async function poll(){
      try{
        const data=await api('route/status')
        if(closed)return
        update(data)
        timer=setTimeout(poll,data.wait>300?300000:data.wait>60?60000:data.wait>5?15000:5000)
      }catch(e){if(!closed)update({error:e.message})}
    }
    poll()
    return ()=>{closed=true;clearTimeout(timer)}
  },[initial,api,reload])
  const enabled=initial.osm_mode!=='local'&&(initial.overpass||initial.route_places==='1')
  const summary=!enabled?'Deaktiviert':status?.error||(status?
    (initial.overpass?status.done+' / '+status.total+' Tracks · Kontingent '+status.used+' / '+status.maximum:
    'Nur Zwischenorte · '+status.indexed+' Tracks vorbereitet'):'Stand wird geladen …')
  return <Service title="Online-Streckenauswertung" summary={summary}>
    {!enabled?<Setup route initial={initial} configureGroup={configureGroup} busy={busy}/>:<>
    {status&&(status.error?<p>{status.error}</p>:<div role="status">
      <p>Tracks vorbereitet: {status.indexed} / {status.total}</p>
      {initial.overpass&&<>
        <p>POIs: {status.done} vollständig · {status.partial+status.retrying+status.failed} unvollständig · {status.total-status.done-status.partial-status.retrying-status.failed} offen<br/>
          Gebiete: {status.waiting} zur Wiederholung vorgemerkt · {status.stopped} endgültig fehlgeschlagen</p>
        <p>Tageskontingent: {status.used} / {status.maximum} · Heute insgesamt: {status.requests} Abfragen<br/>
          {status.success} erfolgreich · {status.errors} fehlgeschlagen
          {status.requests>status.success+status.errors&&' · '+(status.requests-status.success-status.errors)+' ohne erfasstes Ergebnis'}</p>
        <p>Server für die nächste Abfrage: <b>{status.servers.find(s=>s.url===status.active)?.name}</b></p>
        <div className="scroll"><table>
          <caption>Heute je Server · UTC</caption>
          <thead><tr><th>Server</th><th>Abrufe</th><th>Erfolg</th><th>Fehler</th><th>Ø Dauer</th></tr></thead>
          <tbody>{status.servers.map(server=><tr key={server.url}>
            <th scope="row">{server.name}</th><td>{server.requests}</td><td>{server.success}</td><td>{server.errors}</td>
            <td>{server.average==null?'–':server.average.toLocaleString('de-DE',{maximumFractionDigits:2})+' s'}</td>
          </tr>)}</tbody>
        </table></div>
        {initial.poi_auto==='0'&&<p>Automatische POI-Abfragen ausgeschaltet</p>}
        {status.wait>0&&<p>{status.reason||'Mindestpause'} · Nächste Abfrage frühestens: {date(status.until)}</p>}
        {status.next_retry>0&&<p>Erste vorgemerkte Wiederholung: {date(Math.max(status.next_retry,status.until||0))}</p>}
        <button type="button" disabled={sending} onClick={()=>action('pause/pois','Lokale POI-Pausen aufgehoben. Mindestpause und Anbieterfristen bleiben wirksam.')}>Lokale POI-Pausen zurücksetzen</button>{' '}
        {status.used>=status.maximum&&<button type="button" disabled={sending} onClick={()=>action('pause/budget','Zusätzliches Tageskontingent freigegeben.')}>Tageskontingent erneut freigeben</button>}
        {status.stopped>0&&<button type="button" disabled={sending} onClick={()=>action('route/retry','Fehlgeschlagene Gebiete erneut vorgemerkt.')}>Fehlgeschlagene Gebiete erneut versuchen</button>}
      </>}
    </div>)}
    {notice&&<p role="status">{notice}</p>}

    </>}
  </Service>
}
