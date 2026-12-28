import React,{useEffect,useRef,useState} from 'react'

export default function ImportPanel({busy,upload,report,catalog,show,reimport}){
  const [shared,setShared]=useState([])
  useEffect(()=>{
    const nodes=Array.from(document.querySelectorAll('[data-gpx-share]'))
    if(!nodes.length)return
    setShared(nodes.map(node=>{
      const encoded=node.textContent
      const chunks=[]
      for(let i=0;i<encoded.length;i+=65536){
        const raw=atob(encoded.slice(i,i+65536))
        const bytes=new Uint8Array(raw.length)
        for(let j=0;j<raw.length;j++)bytes[j]=raw.charCodeAt(j)
        chunks.push(bytes)
      }
      node.remove()
      return new File(chunks,node.dataset.gpxShare,{type:'application/gpx+xml'})
    }))
  },[])
  const input=useRef(null)
  const [dragging,drag]=useState(false)
  const {rows,total}=report
  const tracks=new Map(catalog.map(t=>[t.id,t]))
  const added=rows.filter(r=>r.status==='importiert').map(r=>r.id)
  const deleted=rows.filter(r=>r.status==='zuvor gelöscht').length
  const failed=rows.filter(r=>r.error).length
  function start(files){
    if(!busy&&files.length)upload(Array.from(files))
  }
  return <div className="imports">
    {shared.length>0?<div className="drop-area">
      <strong>Geteilte GPX-Dateien</strong>
      {shared.map((file,i)=><span key={i} style={{overflowWrap:'anywhere'}}>{file.name}</span>)}
      <button className="primary" disabled={busy} onClick={()=>{start(shared);setShared([])}}>Jetzt importieren</button>
      <button disabled={busy} onClick={()=>setShared([])}>Verwerfen</button>
    </div>:<div className="drop-area" data-dragging={dragging}
      onDragOver={e=>{e.preventDefault();drag(!busy)}}
      onDragLeave={e=>{if(!e.currentTarget.contains(e.relatedTarget))drag(false)}}
      onDrop={e=>{e.preventDefault();drag(false);start(e.dataTransfer.files)}}>
      <strong>GPX-Dateien hier ablegen</strong>
      <button className="primary" disabled={busy} onClick={()=>input.current.click()}>GPX-Dateien auswählen</button>
      <input ref={input} hidden disabled={busy} type="file" multiple accept=".gpx"
        onChange={e=>{start(e.target.files);e.target.value=''}}/>
      <small>Der Import startet sofort. Lass die Seite bis zum Abschluss geöffnet.</small>
    </div>}
    <p>Identische und zuvor gelöschte Dateien werden übersprungen. Gelöschte Tracks können nach Bestätigung erneut importiert werden. Je nach Einstellungen ergänzt gpxTracks anschließend Orte und Sehenswürdigkeiten im Hintergrund.</p>
    {total>0&&<>
      {busy&&<progress aria-label="Importfortschritt" value={rows.length} max={total}/>}
      <p role="status">{busy?rows.length+' von '+total+' verarbeitet':added.length+' importiert · '+(rows.length-added.length-failed-deleted)+' bereits vorhanden · '+deleted+' zuvor gelöscht · '+failed+' Fehler'}</p>
      {!busy&&added.length>1&&<button onClick={()=>show('',new Set(added))}>Importierte Tracks anzeigen</button>}
      <ul className="import-results">{rows.map(({name,id,status,error},i)=>{
        const t=tracks.get(id)
        return <li key={i}>
          <div><strong>{t?.meta.Trackname||t?.title||name}</strong>{t&&<small>{name}</small>}</div>
          {error?<span className="import-error">{error}</span>:<span>{status}</span>}
          {!busy&&status==='zuvor gelöscht'&&<button onClick={()=>reimport(i)}>Erneut importieren</button>}
          {!busy&&t&&<button onClick={()=>show(id,null)}>Track öffnen</button>}
        </li>
      })}</ul>
    </>}
  </div>
}
