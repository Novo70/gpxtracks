import React from 'react'
import {names,tags} from './filters.js'

export function Filters({tracks,values,set}){
  const bind=k=>({value:values[k]||'',onChange:e=>set({...values,[k]:e.target.value})})
  return <div className="track-filters">
    <div className="pair">
      <label>Von<input type="date" {...bind('from')} max={values.to}/></label>
      <label>Bis<input type="date" {...bind('to')} min={values.from}/></label>
      <label>Ab km<input type="number" step="any" min="0" max={values.max} {...bind('min')}/></label>
      <label>Bis km<input type="number" step="any" min={values.min||0} {...bind('max')}/></label>
      <label>Aufstieg ab (m)<input type="number" min="0" max={values.gainMax} {...bind('gainMin')}/></label>
      <label>Bis (m)<input type="number" min={values.gainMin||0} {...bind('gainMax')}/></label>
    </div>
    {names.map(k=>{
      const choices=tracks.flatMap(t=>k==='Tags'?tags(t.meta[k]):[t.meta[k]?.trim()])
      const options=[...new Set([...choices,values[k]].filter(Boolean))].sort((a,b)=>a.localeCompare(b,'de'))
      return <label key={k}>{k}<select {...bind(k)}><option value="">Alle</option>
        {options.map(v=><option key={v}>{v}</option>)}</select></label>
    })}
    <label>Höhendaten<select {...bind('height')}>
      <option value="">Alle Tracks</option>
      <option value="all">Alle Auffälligkeiten</option>
      <option value="spikes">Korrigierte Einzelmessungen</option>
      <option value="warnings">Auffällige Messreihen</option>
      <option value="missing">Fehlende Höhenangaben</option>
    </select></label>
    <label><input type="checkbox" checked={!!values.unreviewed}
      onChange={e=>set({...values,unreviewed:e.target.checked})}/> Nur ungeprüfte Auffälligkeiten</label>
    <label><input type="checkbox" checked={!!values.missing} onChange={e=>set({...values,missing:e.target.checked})}/> Unvollständige Zusatzdaten</label>
  </div>
}
