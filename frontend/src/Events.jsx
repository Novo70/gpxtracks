import React,{useEffect,useState} from 'react'

export default function Events({api}){
  const [level,setLevel]=useState(''),[area,setArea]=useState('')
  const [pages,setPages]=useState([])
  const [data,setData]=useState(null),[error,setError]=useState('')
  const reset=()=>setPages([])
  useEffect(()=>{
    const controller=new AbortController()
    const params=new URLSearchParams({level,area})
    if(pages.length)params.set('before',pages.at(-1))
    setError('');setData(null)
    api('events?'+params,{signal:controller.signal}).then(setData).catch(e=>{
      if(!controller.signal.aborted)setError(e.message)
    })
    return ()=>controller.abort()
  },[level,area,pages,api])
  return <section className="imports journal">
    <div className="journal-tools">
      <label>Stufe<select value={level} onChange={e=>{setLevel(e.target.value);reset()}}>
        <option value="">Alle</option>{['Info','Warnung','Fehler'].map(x=><option key={x}>{x}</option>)}
      </select></label>
      <label>Bereich<select value={area} onChange={e=>{setArea(e.target.value);reset()}}>
        <option value="">Alle</option>
        {['Import','Track','Ortssuche','Ortszuordnung','Strecke','OSM','Sicherung','Einstellungen','System'].map(x=><option key={x}>{x}</option>)}
      </select></label>
      <button onClick={reset}>Aktualisieren</button>
    </div>
    {error?<p role="alert">{error}</p>:!data?<p>Lädt …</p>:!data.items.length?<p>Keine passenden Ereignisse.</p>:
    <div className="scroll"><table>
      <thead><tr><th>Zeitpunkt</th><th>Stufe</th><th>Bereich</th><th>Ereignis</th></tr></thead>
      <tbody>{data.items.map(e=><tr key={e.id}>
        <td>{new Date(e.created.replace(' ','T')+'Z').toLocaleString('de-DE')}</td>
        <td data-level={e.level}>{e.level}</td><td>{e.area}</td>
        <td>{e.message}{e.resolved&&<small>{e.resolved}</small>}</td>
      </tr>)}</tbody>
    </table></div>}
    <div><button disabled={!pages.length} onClick={()=>setPages(pages.slice(0,-1))}>Neuere</button>{' '}
    <button disabled={!data?.more} onClick={()=>setPages([...pages,data.items.at(-1).id])}>Ältere</button></div>
  </section>
}
