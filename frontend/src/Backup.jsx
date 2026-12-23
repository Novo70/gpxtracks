import Icon from './Icon'
import React,{useEffect,useState,useRef} from 'react'
import './backup.css'

const post=(api,action,data={})=>api('backup/nas/'+action,{method:'POST',body:new Blob([JSON.stringify(data)],{type:'application/json'})})
const size=n=>n<1048576?Math.ceil(n/1024)+' KB':(n/1048576).toLocaleString('de-DE',{maximumFractionDigits:1})+' MB'
const date=s=>new Date(s).toLocaleString('de-DE')
const schedule={off:'Aus',daily:'Täglich',weekly:'Montags',monthly:'Am ersten Tag des Monats'}

export function BackupSettings({values,set,bind,api}){
  const [message,tell]=useState(''),[testing,test]=useState(false)
  const enabled=values.backup_schedule!=='off'
  const toggle=(key,text)=><label><input type="checkbox" checked={values[key]==='1'}
    onChange={e=>set({...values,[key]:e.target.checked?'1':'0'})}/> {text}</label>
  const paths=JSON.stringify([values.backup_path,values.backup_db,values.backup_gpx])
  useEffect(()=>tell(''),[paths])
  async function probe(){
    test(true)
    try{
      await post(api,'probe',Object.fromEntries(Object.entries(values).filter(([k])=>k.startsWith('backup_'))))
      tell('Beide Verzeichnisse sind beschreibbar.')
    }catch(e){tell(e.message)}finally{test(false)}
  }
  return <>
    <label>Sicherungsverzeichnis im Container<input required {...bind('backup_path')}/></label>
    <small>Ohne GPX_BACKUP_DIR liegt /backup im separaten Docker-Volume. Für externe Sicherungen einen NAS-Ordner in .env angeben. Hier kannst du auch einen Unterordner wie /backup/Test wählen. Downloads funktionieren ohne Freigabe.</small>
    <div className="fields">
      <label>Unterordner für Datenbanksicherungen<input required {...bind('backup_db')}/></label>
      <label>Unterordner für GPX-Dateien<input required {...bind('backup_gpx')}/></label>
    </div>
    <button type="button" disabled={testing} onClick={probe}>Verzeichnis prüfen</button>
    <small role="status">{message||'Die Prüfung legt fehlende Unterordner sofort an und entfernt die Testdateien wieder.'}</small>
    <h2>Automatische Datenbanksicherung</h2>
    <label>Intervall<select {...bind('backup_schedule')}>{Object.entries(schedule).map(([v,label])=><option key={v} value={v}>{label}</option>)}</select></label>
    {enabled&&<>
      <div className="fields">
        <label>Uhrzeit (Europe/Berlin)<input type="time" required {...bind('backup_time')}/></label>
        <label>Automatische Sicherungen behalten<input type="number" min="1" max="999" required {...bind('backup_keep')}/></label>
      </div>
      <small>Nach einer erfolgreichen automatischen Sicherung werden ältere automatische Kopien über der gewählten Anzahl entfernt. Manuelle Sicherungen bleiben erhalten.</small>
    </>}
    <h2>GPX-Export</h2>
    <label>Dateizusatz für bearbeitete Tracks<input required maxLength={32} {...bind('backup_suffix')}/></label>
    {toggle('backup_year','Nach Jahr des Trackstarts gruppieren')}
    {toggle('backup_replace','Eigene GPX-Dateien beim manuellen Export aktualisieren')}
    {toggle('backup_auto_gpx','Nach jeder Trackbearbeitung die bearbeitete GPX im Sicherungsordner anlegen oder aktualisieren')}
    <small>Extern geänderte Dateien bleiben erhalten. Bei Namenskonflikten erhält die neue Datei eine Kennung. Beim Zurücksetzen des Tracks bleibt die zuletzt exportierte Datei im Sicherungsordner.</small>
  </>
}

export default function BackupPanel({api,run,busy,settings,configure}){
  const upload=useRef(null)
  const [info,update]=useState(null),[error,fail]=useState('')
  const [mode,choose]=useState('edited'),[file,select]=useState('')
  const [result,show]=useState(null),[notice,tell]=useState({})
  const [confirmation,confirm]=useState('')
  const [restored,setRestored]=useState(false)
  const target=info?.internal?'Docker-Volume':'NAS'
  useEffect(()=>{
    if(sessionStorage.getItem('gpx-restored')){
      sessionStorage.removeItem('gpx-restored')
      setRestored(true)
    }
  },[])
  function preview(data,name){
    confirm('')
    setRestored(false)
    show({...data,name})
  }
  function restore(){
    run(async()=>{
      await api('backup/restore',{method:'POST',body:JSON.stringify({token:result.token,confirm:confirmation})})
      sessionStorage.setItem('gpx-restored','1')
      location.reload()
    })
  }
  async function refresh(){
    try{update(await api('backup/status'));fail('')}catch(e){fail(e.message)}
  }
  useEffect(()=>{refresh()},[])
  useEffect(()=>{
    if(!info?.pending||busy)return
    const timer=setTimeout(refresh,6000)
    return ()=>clearTimeout(timer)
  },[info,busy])
  const available=!!info?.available
  const files=info?.files||[],latest=files.find(f=>f.registered),chosen=files.find(f=>f.name===file)||latest||files[0]
  const count=mode==='edited'?info?.edited:info?.total
  function action(key,body){
    tell({})
    if(key==='check')show(null)
    run(async()=>{
      const data=await post(api,key,body)
      if(key==='check')preview(data,body.name)
      else if(key==='database'){tell({database:'Gesichert · '+data.name});select('')}
      else tell({gpx:data.saved+' geschrieben · '+data.unchanged+' unverändert · '+data.skipped+' übersprungen'})
      await refresh()
    })
  }
  return <div className="backups">
    {restored&&<p role="status">Archiv wiederhergestellt. Bitte Dienste prüfen und gewünschte Sicherungsautomatiken wieder einschalten.</p>}
    <div className="backup-target">
      <div>
        <small>Ausgewähltes Sicherungsverzeichnis</small>
        <strong>{info?target+' · ':''}{settings.backup_path}</strong>
        {(error||!info||!available)&&<small role="status">{error||(!info?'Verzeichnis wird geprüft …':'Kein Sicherungsverzeichnis erreichbar. Downloads sind weiterhin verfügbar.')}</small>}
      </div>
      <button disabled={busy} onClick={configure}>Sicherung &amp; Export einrichten</button>
    </div>
    <div className="backup-card">
      <h2>Datenbanksicherung</h2>
      <small>{latest?'Letzte Sicherung · '+date(latest.created)+' · '+size(latest.size):'Noch keine eigene Sicherung im gewählten Ordner.'}</small>
      {settings.backup_schedule!=='off'&&<small>{schedule[settings.backup_schedule]} um {settings.backup_time} Uhr (Europe/Berlin)</small>}
      <div className="backup-actions">
        <button className="primary" disabled={!available||busy} onClick={()=>{show(null);action('database')}}>Jetzt auf {target} sichern</button>
        <a href="/api/backup" download><Icon name="import"/> Sicherung herunterladen</a>
      </div>
      <small role="status">{notice.database}</small>
    </div>
    <div className="backup-card">
      <h2>GPX-Export</h2>
      <label>Umfang<select value={mode} disabled={busy} onChange={e=>{choose(e.target.value);tell({})}}>
        <option value="edited">Nur bearbeitete Tracks</option>
        <option value="current">Alle Tracks in der aktuellen Fassung</option>
        <option value="original">Alle Originaldateien</option>
      </select></label>
      {info&&<small>{count} {count===1?'Track':'Tracks'}{mode==='edited'&&available?' · '+info.changed+' neu oder geändert seit dem Export':''}</small>}
      {!!info?.pending&&<small>{info.pending} automatische Exporte ausstehend</small>}
      {available&&<small>Ziel · {settings.backup_path}/{settings.backup_gpx} · {settings.backup_replace==='1'?'Eigene Exporte aktualisieren':'Vorhandene Exporte überspringen'}</small>}
      <div className="backup-actions">
        <button className="primary" disabled={!available||busy||!count} onClick={()=>action('gpx',{mode})}>Auf {target} exportieren</button>
        {!!count&&mode==='current'&&<a href="/api/backup/zip?mode=waypoints" download><Icon name="import"/> ZIP mit persönlichen Wegpunkten</a>}
        {!!count&&mode==='current'&&<a href="/api/backup/zip?mode=visits" download><Icon name="import"/> ZIP mit Wegpunkten und Besuchsnotizen</a>}
        {!!count&&<a href={'/api/backup/zip?mode='+mode} download><Icon name="import"/> Als ZIP herunterladen</a>}
      </div>
      {!!count&&mode==='current'&&<small>ZIPs mit Wegpunkten enthalten persönliche Beschreibungen und je nach Auswahl Besuchsnotizen. Bitte vor der Weitergabe prüfen.</small>}
      <small role="status">{notice.gpx}</small>
    </div>
    <div className="backup-card">
      <h2>Sicherung prüfen und wiederherstellen</h2>
      <small>Nur eigene, vertrauenswürdige Sicherungen verwenden. Die Prüfung verändert das laufende Archiv nicht. {info&&<>Maximal {info.max_mib} MiB.</>}</small>
      {chosen&&<>
        <label>Sicherung auf {target}<select disabled={busy} value={chosen.name} onChange={e=>{select(e.target.value);show(null)}}>
          {files.map(f=><option key={f.name} value={f.name}>{date(f.created)} · {size(f.size)} · {f.name}</option>)}
        </select></label>
        <button disabled={busy} onClick={()=>action('check',{name:chosen.name})}>Ausgewählte Sicherung prüfen</button>
      </>}
      <div className="backup-actions"><button disabled={busy} onClick={()=>upload.current.click()}>Andere Sicherungsdatei auswählen und prüfen</button>
      <input hidden ref={upload} type="file" accept=".sqlite" disabled={busy} onChange={e=>{
        const local=e.target.files[0]
        e.target.value=''
        if(!local)return
        show(null)
        run(async()=>preview(await api('backup/check',{method:'POST',body:local}),local.name))
      }}/></div>
      <small>Wähle eine SQLite-Sicherung aus einem beliebigen Speicherort, auf den dein Gerät Zugriff hat.</small>
      {info?.previous&&<a href="/api/backup/previous" download><Icon name="import"/> Stand vor der letzten Wiederherstellung herunterladen</a>}
      {result&&<div role="status"><p><strong>{result.name}</strong> · {result.tracks} Tracks mit geprüften Originaldateien, davon {result.with_metadata} mit eigenen Angaben.</p>
        {result.examples.length>0&&<><small>Beispieltracks ({result.examples.length} von {result.tracks}) · Erste Einträge aus der Datenbankprüfung. Die Prüfung umfasst alle Tracks.</small>
        <ul>{result.examples.map((t,i)=><li key={i}>{t.name} · {t.filename}
          <small>{Object.entries(t.metadata).filter(([,v])=>v).map(([k,v])=>(k==='Tags'?'Stichwörter':k)+': '+v).join(' · ')}</small></li>)}</ul></>}
        {!result.token?<p>Das Datenbankschema passt nicht zu dieser Version. Nur die Prüfung ist möglich.</p>:
          <details className="restore" key={result.token}>
            <summary>Archiv aus dieser Sicherung wiederherstellen …</summary>
            <p><strong>Das gesamte Archiv wird ersetzt.</strong> Aktuell {info?.total??'–'} Tracks, danach {result.tracks}.
              Spätere Änderungen gehen im aktiven Archiv verloren. Es werden keine Tracks zusammengeführt.</p>
            <p>Der bisherige Stand wird automatisch gesichert und ersetzt dabei die vorige Rücksicherungskopie.
              Online-Dienste aus der Sicherung können wieder aktiv werden. Zeitplan und automatischer GPX-Export bleiben ausgeschaltet.</p>
            <label>Andere Fenster schließen und innerhalb von 15 Minuten ERSETZEN eingeben
              <input autoComplete="off" disabled={busy} value={confirmation} onChange={e=>confirm(e.target.value)}/>
            </label>
            <div className="backup-actions">
              <button disabled={busy||confirmation!=='ERSETZEN'} onClick={restore}>Archiv jetzt ersetzen</button>
              <button disabled={busy} onClick={()=>show(null)}>Abbrechen</button>
            </div>
          </details>}
      </div>}
    </div>
    {busy&&<p role="status">Vorgang läuft …</p>}
  </div>
}
