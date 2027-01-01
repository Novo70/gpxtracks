import React,{useEffect,useId,useRef,useState} from 'react'
import {rangeNoticeAccepted,rememberRangeNotice} from './terrainNotice.js'

export function useEditorTerrain({part,start,first,last,lock,fail,apply,close,applyRange}){
  const [useTerrain,setUseTerrain]=useState(false)
  const reader=useRef(null),request=useRef(null),rangeDialog=useRef(null)
  useEffect(()=>()=>request.current?.abort(),[])
  function finishGap(){
    if(!useTerrain)return close()
    return load(({terrainGap},read,signal)=>terrainGap(part,start,last,read,signal),result=>{
      apply(result)
      close()
    })
  }
  function extend(end,point,accept){
    return load(({terrainExtension},read,signal)=>terrainExtension(part,end,point,read,signal),accept)
  }
  function updateRange(){
    if(rangeNoticeAccepted())return applyModelRange()
    rangeDialog.current.showModal()
  }
  function applyModelRange(){
    return load(({terrainRange},read,signal)=>terrainRange(part,first,last,read,signal),applyRange)
  }
  function confirmRange(remember){
    rangeDialog.current.close()
    if(remember)rememberRangeNotice()
    return applyModelRange()
  }
  async function load(calculate,accept){
    if(request.current)return
    const controller=new AbortController()
    request.current=controller
    const timer=setTimeout(()=>controller.abort(),20000)
    lock(true);fail('')
    try{
      const terrain=await import('./terrainGap.js')
      if(controller.signal.aborted)throw Error('Zeitüberschreitung.')
      reader.current??=terrain.terrainReader()
      const result=await calculate(terrain,reader.current,controller.signal)
      if(!controller.signal.aborted)accept(result)
    }catch(e){
      fail((controller.signal.aborted?'Zeitüberschreitung.':e.message)+' Höhenmodell nicht übernommen. Bitte erneut versuchen oder ein anderes Verfahren wählen.')
    }finally{
      clearTimeout(timer)
      controller.abort()
      request.current=null
      lock(false)
    }
  }
  return {useTerrain,finishGap,updateRange,extend,rangeDialog,confirmRange,setUseTerrain:value=>{setUseTerrain(value);fail('')}}
}

export function RangeTerrainNotice({dialog,first,last,confirm}){
  const [remember,setRemember]=useState(false)
  const title=useId()
  return <dialog className="settings-dialog te-range-notice" ref={dialog} aria-labelledby={title}
    onClose={()=>setRemember(false)}>
    <h2 id={title}>Höhenmodell anwenden</h2>
    <p>{first===last?`Höhe für Punkt ${first+1}`:`Höhen für Punkt ${first+1} bis ${last+1}`} aus dem Höhenmodell übernehmen? Auch gemessene Höhen werden ersetzt. Positionen und Zeiten bleiben erhalten.</p>
    <p>Der Browser lädt Mapzen Terrain Tiles von AWS für dieses Gebiet. Bei Brücken und Tunneln können die Höhen stark abweichen.</p>
    <label><input type="checkbox" checked={remember} onChange={e=>setRemember(e.target.checked)}/> Diesen Hinweis zukünftig nicht mehr anzeigen</label>
    <div>
      <button onClick={()=>dialog.current.close()}>Abbrechen</button>
      <button className="primary" onClick={()=>confirm(remember)}>Höhen übernehmen</button>
    </div>
  </dialog>
}

export function GapRepair({part,start,last,useTerrain,setUseTerrain,finishGap}){
  return <div className="te-card te-mode">
    <strong>Lücke von Punkt {start+1} bis {last+2}</strong>
    <p>Den fehlenden Weg in Laufrichtung anklicken. Der nächste aufgezeichnete Punkt bleibt das Ende der Lücke.</p>
    <label>Höhenberechnung
      <select value={useTerrain?'terrain':'linear'} onChange={e=>setUseTerrain(e.target.value==='terrain')}>
        <option value="linear">Linear interpolieren</option>
        <option value="terrain">Höhenmodell verwenden</option>
      </select>
    </label>
    <small>{last-start} ergänzt · Zeiten werden nach Wegstrecke interpoliert.</small>
    {useTerrain&&<small>Beim Abschluss lädt der Browser <a href="https://github.com/tilezen/joerd/blob/master/docs/attribution.md" target="_blank" rel="noreferrer">Mapzen Terrain Tiles</a> von AWS für diesen Bereich. Der Abstand zwischen Punkten beträgt dann höchstens 25 m. Bei Brücken und Tunneln besser linear interpolieren.</small>}
    {(part[start].ele==null||part[last+1].ele==null)&&<small>{useTerrain?'Abgleich nur an vorhandenen Randhöhen.':'Eine Randhöhe fehlt. Neue Höhen bleiben leer.'}</small>}
    {!(Date.parse(part[last+1].time)>Date.parse(part[start].time))&&<small>Gültige, aufsteigende Randzeiten fehlen. Neue Zeiten bleiben leer.</small>}
    <button onClick={finishGap}>{useTerrain?'Höhen laden und Lücke abschließen':'Lücke fertig'}</button>
  </div>
}

export function ExtensionOptions({count,index,selectSegment,end,setEnd,method,setMethod,height,setHeight}){
  return <div className="te-card te-mode">
    {count>1&&<label>Segment
      <select value={index} onChange={e=>selectSegment(Number(e.target.value))}>
        {Array.from({length:count},(_,i)=><option key={i} value={i}>Segment {i+1} von {count}</option>)}
      </select>
    </label>}
    <div className="te-segmented" role="radiogroup" aria-label="Neue Punkte einfügen">
      <button role="radio" aria-checked={!end} onClick={()=>setEnd(false)}>Vor dem Start</button>
      <button role="radio" aria-checked={end} onClick={()=>setEnd(true)}>Am Ende</button>
    </div>
    <label>Höhenberechnung
      <select value={method} onChange={e=>setMethod(e.target.value)}>
        <option value="none">Ohne Höhenangaben</option>
        <option value="fixed">Feste Höhe vorgeben</option>
        <option value="terrain">Höhenmodell verwenden</option>
      </select>
    </label>
    {method==='fixed'&&<label>Höhe neuer Punkte (m)<input inputMode="decimal" value={height} onChange={e=>setHeight(e.target.value)}/></label>}
    {method==='terrain'&&<small>Beim Kartenklick lädt der Browser Mapzen Terrain Tiles von AWS für dieses Gebiet. Punktabstand höchstens 25 m. Bei Brücken und Tunneln können die Höhen abweichen.</small>}
    <small>{end?'Vom Ende aus weiterzeichnen.':'Vom Start aus rückwärts zeichnen.'} Mit Esc oder „Fertig“ beenden.</small>
  </div>
}
