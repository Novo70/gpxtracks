import {BackupSettings} from './Backup'
import AppHeader from './AppHeader'
import {RouteSettings} from './AlongRoute'
import React,{useState,useEffect,useLayoutEffect} from 'react'

import {version,license} from '../package.json'
import logo from './gpxtracks-logo.svg'

import WaypointCategories from './WaypointCategories'
import {Activities} from './Personal'
const titles={proximity:'Persönliche Wegpunkte',waypoint_categories:'Wegpunktkategorien',activities:'Aktivitäten',about:'Über gpxTracks',backup:'Sicherung & Export',general:'Allgemein',map:'Kartendarstellung',height:'Höhenberechnung',osm:'Datenquellen',
  places:'Orte und Ortssuche',route:'Sehenswürdigkeiten'}
const storage='gpx.settings.groups'
function previous(){
  try{
    const ids=JSON.parse(sessionStorage.getItem(storage))
    return Array.isArray(ids)?ids.filter(id=>Object.hasOwn(titles,id)):[]
  }catch{return []}
}

function Group({id,summary,expanded,toggle,children}){
  const open=expanded.includes(id)
  return <div className="settings-group" data-group={id}>
    <h2><button type="button" aria-expanded={open} aria-controls={'group-'+id} onClick={()=>toggle(id)}>
      <span>{titles[id]}</span><small>{summary}</small>
    </button></h2>
    <div hidden={!open} className="settings-body" id={'group-'+id}>{children}</div>
  </div>
}

export default function Settings({tracks,api,initial,save,busy,page,message}){
  const [values,set]=useState(initial)
  const maps=values.provider==='maps_co'
  const [key,setKey]=useState('')
  const [remove,setRemove]=useState(false)
  const [enabled,enable]=useState(()=>Object.fromEntries(['geocoder','reverse','overpass'].map(k=>[k,!!initial[k]])))
  function toggle(k,on){
    const builtin=maps&&k!=='overpass'
    const remembered=builtin?initial.maps_endpoints[k]:values.saved_urls[k]
    const fallback=k==='overpass'?Object.keys(initial.overpass_servers)[0]:''
    enable({...enabled,[k]:on})
    set({...values,[k]:on?remembered||fallback:'',
      saved_urls:!on&&!builtin&&values[k]?{...values.saved_urls,[k]:values[k]}:values.saved_urls})
  }
  const bind=k=>({value:values[k],onChange:e=>set({...values,[k]:e.target.value})})
  const [expanded,expand]=useState(()=>page.start?[...new Set([...previous(),page.start])]:previous())
  const group={expanded,toggle:id=>expand(ids=>ids.includes(id)?ids.filter(x=>x!==id):[...ids,id])}
  useEffect(()=>{
    try{sessionStorage.setItem(storage,JSON.stringify(expanded))}catch{/* Storage may be disabled. */}
  },[expanded])
  useLayoutEffect(()=>{
    if(page.start)document.getElementById('group-'+page.start)?.closest('[data-group]')?.scrollIntoView()
  },[page.start])
  const dirty=Object.keys(enabled).some(k=>enabled[k]!==!!initial[k])||!!key||remove||JSON.stringify(initial)!==JSON.stringify(values)
  useLayoutEffect(()=>{page.dirty.current=dirty},[dirty,page.dirty])
  const mode={local:'Nur lokal',hybrid:'Lokal mit Online-Ergänzung',online:'Online-Dienste'}[values.osm_mode]
  const count=Object.values(values.categories).filter(c=>c.enabled).length
  function submit(e){
    e.preventDefault()
    if(busy||!dirty)return
    const delta=page.dialog.current.open?page.pending.current:-1
    page.dialog.current.close()
    const invalid=e.currentTarget.querySelector(':invalid')
    if(invalid){
      const id=invalid.closest('[data-group]').dataset.group
      if(!expanded.includes(id))expand([...expanded,id])
      for(let node=invalid.parentElement;node;node=node.parentElement)if(node.tagName==='DETAILS')node.open=true
      requestAnimationFrame(()=>{invalid.focus();invalid.reportValidity()})
      return
    }
    save({...values,api_key:maps&&!remove?key:'',remove_key:remove},delta)
  }
  return <form className="settings-page" noValidate onSubmit={submit}>
    <div className="settings-top">
      <AppHeader title="Einstellungen">
        <button type="button" disabled={busy} onClick={page.back}>← Zurück</button>
        <button className="primary" disabled={busy||!dirty}>Speichern</button>
      </AppHeader>
      {message&&<div role="alert">{message}</div>}
    </div>
    <div className="settings-content">
      <div className="settings-tools">
        <div>
          Die Einstellungen gelten für alle Geräte.
        </div>
        <div><button type="button" onClick={()=>expand(Object.keys(titles))}>Alle aufklappen</button>
          <button type="button" onClick={()=>expand([])}>Alle zuklappen</button></div>
      </div>
      <Group {...group} id="osm" summary={mode}>
    <div className="region-grid">
      <label>Datenquelle für Orte und POIs
        <select {...bind('osm_mode')}>
          <option value="local">Nur lokal</option>
          <option value="hybrid">Lokal mit Online-Ergänzung</option>
          <option value="online">Online-Dienste</option>
        </select>
      </label>
      <label>Regionsdaten aktualisieren
        <select {...bind('osm_days')}>
          <option value="0">Nur manuell</option>
          {[7,30,90].map(d=><option key={d} value={d}>Alle {d} Tage</option>)}
        </select>
      </label>
    </div>
    <small>{values.osm_mode==='local'?'Start, Ziel, Zwischenorte und Sehenswürdigkeiten werden ausschließlich lokal ermittelt.':
      values.osm_mode==='hybrid'?'Für Lücken erhalten aktivierte Dienste gerundete Punkte bzw. Kartenausschnitte. Ohne installierte Regionen betrifft das alle Tracks.':
      'Die konfigurierten Online-Dienste gelten für alle Tracks. Installierte Regionen werden hier nicht ausgewertet.'} Für die Umkreissuche {values.osm_mode==='online'?'wird der konfigurierte Ortsdienst verwendet.':
        values.osm_mode==='local'?'werden nur lokale Ortsnamen vorgeschlagen.':'wird nur auf Wunsch zusätzlich online gesucht.'} Kartenkacheln sind unabhängig davon.</small>
        <small>Downloads, Status und Wiederholungen findest du unter „Dienste &amp; Regionen“.</small>
      </Group>
      <Group {...group} id="activities" summary={values.activities.items.filter(a=>a.enabled).length+' aktiv'}>
        <Activities tracks={tracks} value={values.activities} set={activities=>set({...values,activities})}/>
      </Group>
      <Group {...group} id="proximity" summary={'Suchradius '+values.waypoint_radius+' m'}>
        <label>Suchradius entlang des Tracks (m)<input type="number" required min="10" max="1000" {...bind('waypoint_radius')}/></label>
        <label>Abstand für Dublettenhinweis (m, 0 = aus)<input type="number" required min="0" max="100" {...bind('waypoint_duplicate')}/></label>
      </Group>
      <Group {...group} id="waypoint_categories" summary={values.waypoint_categories.items.filter(a=>a.enabled).length+' aktiv'}>
        <WaypointCategories value={values.waypoint_categories} initial={initial.waypoint_categories} set={waypoint_categories=>set({...values,waypoint_categories})}/>
      </Group>
      <Group {...group} id="general" summary={'Suchradius '+values.radius+' km · Rundtour bis '+values.loop_m+' m'}>
        <div className="fields">
          <label>Standardradius (km)<input type="number" min=".1" max="1000" required step="any" {...bind('radius')}/></label>
          <label>Rundtour-Erkennung: maximaler Start-Ziel-Abstand (m)<input type="number" min="0" max="5000" required step="1" {...bind('loop_m')}/></label>
        </div>
      </Group>
      <Group {...group} id="map" summary={!values.tiles?'Kein Kartendienst':values.tiles_enabled==='1'?'Hintergrundkarte aktiv':'Hintergrundkarte aus'}>
        <label><input type="checkbox" checked={values.tiles_enabled==='1'} onChange={e=>set({...values,tiles_enabled:e.target.checked?'1':'0'})}/> Hintergrundkarte automatisch laden</label>
        {values.tiles_enabled==='1'&&<>
          <label>Kartendienst · Adresse mit {'{z}, {x}, {y}'}<input type="url" {...bind('tiles')}/></label>
          <label>Kartenquelle (Urheberhinweis)<input maxLength="200" required={!!values.tiles} {...bind('attribution')}/></label>
        </>}
        <small>Öffentliche HTTPS-Adresse ohne Zugangsdaten oder Suchparameter verwenden.</small>
      </Group>
      <Group {...group} id="height" summary={values.elevation_enabled==='1'?'Glättung '+values.elevation_window+' m · Mindeständerung '+values.elevation_threshold+' m':'Ohne Glättung'}>
        <label><input type="checkbox" checked={values.elevation_enabled==='1'}
          onChange={e=>set({...values,elevation_enabled:e.target.checked?'1':'0'})}/> Höhenglättung für die Grunddaten aktivieren</label>
        <div className="fields">
          <label>Glättungsstrecke (m)<input type="number" min="5" max="500" required {...bind('elevation_window')}/></label>
          <label>Mindesthöhenänderung (m)<input type="number" min="0" max="30" required {...bind('elevation_threshold')}/></label>
        </div>
        <small>Standard: 50 m Glättung und 3 m für einen Richtungswechsel. Größere Werte können kleine Anstiege ausblenden. Das Profil zeigt immer die geglättete Kurve.</small>
      </Group>
      <Group {...group} id="places" summary={values.osm_mode==='local'?'Lokal · '+values.osm_m+' m':enabled.geocoder||enabled.reverse?(maps?'Geocode.maps.co':'Nominatim-kompatibel'):'Online-Ortsdienst aus'}>
        {values.osm_mode!=='online'&&
      <label>Max. Abstand zur Ortslage (m)
        <input type="number" min="0" max="5000" required {...bind('osm_m')}/>
      </label>
        }
        {values.osm_mode==='local'?<small>Ortsnamen kommen aus den installierten Regionen. Die Online-Konfiguration bleibt gespeichert.</small>:<>
        <label>Anbieter für Ortsdaten
          <select value={values.provider} onChange={e=>{
            const provider=e.target.value
            const saved_urls={...values.saved_urls}
            if(!maps)for(const k of ['geocoder','reverse'])if(values[k])saved_urls[k]=values[k]
            const restore=provider===initial.provider
            const geocoder=restore?initial.geocoder:'',reverse=restore?initial.reverse:''
            set({...values,provider,saved_urls,geocoder,reverse})
            enable({...enabled,geocoder:!!geocoder,reverse:!!reverse})
            setKey('');setRemove(false)
          }}>
            <option value="custom">Nominatim-kompatibel · eigene Adressen</option>
            <option value="maps_co">Geocode.maps.co</option>
          </select>
        </label>
        {maps&&<div>
          <label>API-Schlüssel für Geocode.maps.co
            <input type="password" autoComplete="new-password" maxLength={512} value={key} disabled={remove}
              placeholder={initial.key_saved?'Gespeichert · leer lassen zum Beibehalten':'Schlüssel einfügen'}
              onChange={e=>setKey(e.target.value)}/>
          </label>
        </div>}
        {initial.key_saved&&<label><input className="delete-key" type="checkbox" checked={remove} onChange={e=>{
          setRemove(e.target.checked)
          if(maps&&e.target.checked){
            set({...values,geocoder:'',reverse:''})
            enable({...enabled,geocoder:false,reverse:false})
          }
        }}/> Gespeicherten Geocode.maps.co-Schlüssel löschen{maps?' und beide Ortsdienste abschalten':''}</label>}
        <label><input type="checkbox" checked={enabled.geocoder} disabled={maps&&remove}
          onChange={e=>toggle('geocoder',e.target.checked)}/> Online-Ortssuche für den Umkreis</label>
        {enabled.geocoder&&(maps?<small>{values.geocoder}</small>:
          <label>Nominatim-Suchadresse<input type="url" required {...bind('geocoder')}/></label>)}
        <label><input type="checkbox" checked={enabled.reverse} disabled={maps&&remove}
          onChange={e=>toggle('reverse',e.target.checked)}/> Start und Ziel automatisch zuordnen</label>
        {enabled.reverse&&<>
          {maps?<small>{values.reverse}</small>:
            <label>Nominatim-kompatible Reverse-Adresse<input type="url" required {...bind('reverse')}/></label>}
          <small>Gerundete Koordinaten gehen an diesen Dienst. Nur für Serienabfragen zugelassene Anbieter verwenden.</small>
          <label><input type="checkbox" checked={values.route_places==='1'}
            onChange={e=>set({...values,route_places:e.target.checked?'1':'0'})}/> Zwischenorte über den Ortsdienst ermitteln</label>
          {values.route_places==='1'&&<label>Stichprobenabstand für Zwischenorte (m)<input type="number" min="250" max="10000" required {...bind('sample_m')}/></label>}
        </>}
        {(enabled.geocoder||enabled.reverse)&&<>
          <label>Mindestpause zwischen Abfragen (s)<input type="number" min="1.1" max="3600" step="any" required {...bind('interval')}/></label>
          <small>Öffentliche HTTPS-Adressen ohne Zugangsdaten oder Suchparameter verwenden.</small>
        </>}
        </>}
      </Group>
      <Group {...group} id="route" summary={count+(count===1?' Kategorie aktiv':' Kategorien aktiv')}>
        <RouteSettings values={values} set={set} bind={bind} online={enabled.overpass}
          toggle={e=>toggle('overpass',e.target.checked)}/>
      </Group>
      <Group {...group} id="backup" summary={values.backup_path+' · '+(values.backup_schedule==='off'?'Manuelle Sicherung':'Automatische Sicherung')}>
        <BackupSettings {...{api,values,set,bind}}/>
      </Group>
      <Group {...group} id="about" summary={'Version '+version}>
        <div className="about">
          <img src={logo} alt="gpxTracks" width="147" height="32"/>
          <p>GPX-Tracks archivieren, auf der Karte vergleichen und bearbeiten.</p>
          <strong>Version {version}</strong> · Novo70 · {license}
          <p><strong>Sicherheitshinweis:</strong> gpxTracks besitzt keine integrierte Authentifizierung. Wer Netzwerkzugriff hat, kann alle Daten lesen, ändern und das Archiv ersetzen. Nur in abgesicherten, vertrauenswürdigen Netzwerken oder über VPN für berechtigte Nutzer betreiben. Nicht direkt im Internet freigeben.</p>
          <p><a href="/gpx/Bedienung.txt" target="_blank" rel="noopener">Bedienungsanleitung</a>
            <a href="/gpx/Versionen.txt" target="_blank" rel="noopener">Versionshistorie</a>
            <a href="/gpx/THIRD-PARTY.md" target="_blank" rel="noopener">Open-Source-Bibliotheken</a></p>
        </div>
      </Group>
    </div>
    <dialog ref={page.dialog} className="settings-dialog" aria-labelledby="leave-title" aria-describedby="leave-description">
      <h2 id="leave-title">Ungespeicherte Änderungen</h2>
      <p id="leave-description">Möchtest du deine Änderungen speichern, bevor du die Einstellungen verlässt?</p>
      <div>
        <button type="button" onClick={()=>page.dialog.current.close()}>Abbrechen</button>
        <button type="button" onClick={()=>page.close(page.pending.current)}>Verwerfen</button>
        <button className="primary" disabled={busy||!dirty}>Speichern</button>
      </div>
    </dialog>
  </form>
}
