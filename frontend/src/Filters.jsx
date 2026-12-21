import React from 'react'
import {PersonalFilters} from './Personal'

export function Filters({items,tracks,values,set}){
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
    <PersonalFilters {...{tracks,values,set,items}}/>
    <label>Höhendaten<select {...bind('height')}>
      <option value="">Alle Tracks</option>
      <option value="all">Alle Auffälligkeiten</option>
      <option value="spikes">Korrigierte Einzelmessungen</option>
      <option value="warnings">Auffällige Messreihen</option>
      <option value="missing">Fehlende Höhenangaben</option>
    </select></label>
    <label><input type="checkbox" checked={!!values.unreviewed}
      onChange={e=>set({...values,unreviewed:e.target.checked})}/> Nur ungeprüfte Auffälligkeiten</label>
  </div>
}
