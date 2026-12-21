import React from 'react'
import Panel from './Panel'

const fields={town:'Ort',region:'Region',country:'Land'}
const ends={origin:'Start',destination:'Ziel'}

export default function TrackLocations({track,info,segments,edits,change,editing}){
  const coords={origin:segments[0]?.[0],destination:segments.at(-1)?.at(-1)}
  const empty=!editing&&Object.keys(ends).every(end=>!info?.[end]?.legacy&&
    Object.keys(fields).every(k=>!edits[end]?.[k]?.trim()&&!info?.[end]?.auto?.[k]?.trim()))
  const states=[...new Set(Object.keys(ends).map(end=>info?.[end]?.state).filter(s=>s&&s!=='Zugeordnet'))]
  if(empty)return <div className="track-places">
    <small>{['Keine Ortsangaben',...states].join(' · ')}</small>
    <Panel name="locationTimes" title="Zeiten und Koordinaten">
      {Object.entries(ends).map(([end,title])=><div key={end}>
        <b>{title}</b><Time value={end==='origin'?track.start:track.finish}/>
        <small>{coords[end]?.map(v=>v.toFixed(6)).join(', ')}</small>
      </div>)}
    </Panel>
  </div>
  return <div className="track-places">
    <div className="maphead">
      <h2>Ortsinformationen</h2>
    </div>
    <div className="fields">{Object.entries(ends).map(([end,title])=>{
      const place=info?.[end]
      const own=edits[end]||{}
      const manual=Object.values(own).some(v=>v.trim())
      const state=place?.state==='Zugeordnet'?'':place?.state||'Wird geladen …'
      const hint=[manual&&'Manuell',state].filter(Boolean).join(' · ')
      return <div key={end} className="track-end">
        <b>{title}</b>
        <Time value={end==='origin'?track.start:track.finish}/>
        {hint&&<small>{hint}</small>}
        {place?.legacy&&<p>Bisherige Zuordnung: {place.legacy}</p>}
        <dl>{Object.entries(fields).map(([k,label])=>{
          const automatic=place?.auto?.[k]?.trim()||''
          if(!editing&&!own[k]?.trim()&&!automatic)return null
          return <React.Fragment key={k}>
            <dt>{label}</dt>
            <dd>{editing?<input aria-label={title+': '+label} maxLength={150}
              value={own[k]||''} placeholder={automatic}
              onChange={e=>change({...edits,[end]:{...own,[k]:e.target.value}})}/>
              :own[k]?.trim()||automatic||'–'}</dd>
          </React.Fragment>
        })}
        <dt>Koordinaten</dt><dd>{coords[end]?.map(v=>v.toFixed(6)).join(', ')||'–'}</dd>
        </dl>
        {editing&&manual&&<button className="danger" type="button" onClick={()=>change({...edits,[end]:{}})}>Korrekturen zurücksetzen</button>}
      </div>
    })}</div>
    {editing&&<small>Leere Felder übernehmen die automatische Angabe. Mit „Änderungen speichern“ übernehmen.</small>}
  </div>
}

function Time({value}){
  if(!value||!Number.isFinite(Date.parse(value)))return null
  return <small><time dateTime={value}>{new Date(value).toLocaleString('de-DE')}</time></small>
}
