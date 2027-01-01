import React from 'react'
import Panel from './Panel'
import {findings,measurement,qualityLabels,editorPosition} from './trackQuality.js'

export function QualityBadges({track,filter}){
  const items=findings(track,filter)
  if(!items.length)return null
  return <small className="height-badge">{items.map(({kind,reviewed})=>
    <span key={kind} className={reviewed?'height-done':'height-alert'}>
      {reviewed?'✓ ':''}{qualityLabels[kind]}
    </span>)}</small>
}

export function QualityReview({track,filter,segments,openEditor,review,busy}){
  const items=findings(track,filter)
  if(!items.length)return null
  return <Panel name="quality" title="Trackprüfung" initial>
    <small>Bei Geschwindigkeitswechseln wird der erste passende Abschnitt angezeigt. Die Prüfung ändert keine Trackpunkte.</small>
    {items.map(item=>{
      const {kind,reviewed}=item
      const position=editorPosition(item,segments)
      return <div key={kind} className="height-review">
        <strong>{reviewed?'✓ Geprüft · ':''}{qualityLabels[kind]} · {measurement(item)}</strong>
        {position&&<button type="button" disabled={busy}
          onClick={()=>openEditor(position)}>Segment {position.segment+1}, Punkt {position.point+1} im Editor</button>}
        <button type="button" disabled={busy} onClick={()=>review(!reviewed,kind)}>
          {reviewed?'Prüfstatus zurücksetzen':'Als geprüft markieren'}
        </button>
      </div>
    })}
  </Panel>
}
