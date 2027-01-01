import React,{useEffect,useState} from 'react'
import {hasFindings} from './filters.js'

export function HeightBadge({check}){
  if(check?.failed)return <small className="height-alert">Trackprüfung fehlgeschlagen</small>
  if(!hasFindings(check))return check?.quality_failed?<small>Zusatzprüfung fehlgeschlagen</small>:null
  return <small className="height-badge">
    {check.warnings>0&&<span className="height-alert">{check.warnings} {check.warnings===1?'auffällige Messreihe':'auffällige Messreihen'}</span>}
    {check.spikes>0&&<span>{check.spikes} {check.spikes===1?'korrigierter Einzelwert':'korrigierte Einzelwerte'}</span>}
    {check.missing>0&&<span className="height-alert">{check.empty?'Keine Höhenangaben':'Höhenangaben lückenhaft'}</span>}
    {check.reviewed&&<span className="height-done">✓ Geprüft</span>}
  </small>
}

export function HeightReview({check,review,busy,editing}){
  if(!check)return <small>Trackprüfung läuft …</small>
  if(check.failed)return <small>Trackprüfung fehlgeschlagen. Siehe Protokoll.</small>
  if(!hasFindings(check))return null
  return <div className="height-review">
    <strong>{check.reviewed?'✓ Geprüft':'Noch nicht geprüft'}</strong>
    <button type="button" disabled={busy||editing} onClick={()=>review(!check.reviewed)}>
      {check.reviewed?'Prüfstatus zurücksetzen':'Als geprüft markieren'}
    </button>
    {editing&&<small>Beende zuerst die Bearbeitung des Tracks.</small>}
  </div>
}

export function useHeightProgress(results,setList,api){
  const [error,setError]=useState(false)
  const pending=results.filter(t=>!t.height_check||t.height_check.quality_pending).length
  const failed=results.filter(t=>t.height_check?.failed||t.height_check?.quality_failed).length
  useEffect(()=>{
    if(!pending)return
    const controller=new AbortController()
    const {signal}=controller
    let timer
    async function poll(){
      try{
        const checks=await api('height-checks',{signal})
        if(signal.aborted)return
        setError(false)
        // Apply only newly computed results. A late response must not undo a review.
        setList(rows=>rows.map(t=>{
          const next=checks[t.id],current=t.height_check
          if(!next||current&&!current.quality_pending)return t
          return {...t,height_check:current?{...next,reviewed:current.reviewed}:next}
        }))
      }catch{if(!signal.aborted)setError(true)}
      if(!signal.aborted)timer=setTimeout(poll,2500)
    }
    timer=setTimeout(poll,1200)
    return ()=>{controller.abort();clearTimeout(timer)}
  },[pending,api,setList])
  return <>
    {pending>0&&<small role="status">{error?'Trackprüfung nicht erreichbar. Neuer Versuch folgt.':
      'Trackprüfung läuft · '+(results.length-pending)+' von '+results.length+' ausgewertet'}</small>}
    {failed>0&&<small role="alert">Trackprüfung bei {failed} {failed===1?'Track':'Tracks'} fehlgeschlagen. Siehe Protokoll.</small>}
  </>
}
