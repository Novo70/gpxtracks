import React,{useEffect,useRef,useState} from 'react'
import Icon from './Icon'
import Panel from './Panel'
import {detailLimits,dragShare,limitShare} from './detailLayout'

const keys={height:'gpx.view.detailShare',width:'gpx.view.detailWidth'}
function preference(axis){
  const {min,max,initial}=detailLimits[axis]
  try{
    const n=Number(localStorage.getItem(keys[axis]))
    return n>=min&&n<=max?n:initial
  }catch{return initial}
}
export function useDetailWidth(){
  return useState(()=>preference('width'))
}

function Divider({section,share,setShare,axis='height'}){
  const drag=useRef(null)
  const width=axis==='width'
  const {min,max,initial}=detailLimits[axis]
  const coordinate=e=>width?e.clientX:e.clientY
  function measure(){
    const root=section.current
    const dimension=width?'offsetWidth':'offsetHeight'
    const map=root.querySelector('.map-frame')[dimension]
    const details=root.querySelector('.trackdetails')[dimension]
    return {details,total:map+details}
  }
  function change(n,save=true){
    const value=n==null?initial:limitShare(n,axis)
    setShare(value)
    if(save)try{
      if(value===initial)localStorage.removeItem(keys[axis])
      else localStorage.setItem(keys[axis],String(value))
    }catch{}
  }
  function move(e,save){
    const start=drag.current
    if(!start||start.id!==e.pointerId)return
    if(coordinate(e)!==start.position||start.changed){
      start.changed=true
      change(dragShare(start.details,start.total,start.position,coordinate(e),axis),save)
    }
  }
  const increase=width?'ArrowLeft':'ArrowUp',decrease=width?'ArrowRight':'ArrowDown'
  return <div className={width?'detail-width-divider':'detail-divider'} role="separator" aria-label={(width?'Breite':'Höhe')+' der Trackdetails'}
    aria-orientation={width?'vertical':'horizontal'} aria-controls="tour-details" aria-valuemin={min} aria-valuemax={max}
    aria-valuenow={share??44} tabIndex={0} title="Ziehen zum Anpassen · Doppelklick für Standardaufteilung"
    onPointerDown={e=>{
      if(!e.isPrimary||e.button!==0)return
      const size=measure()
      if(!size.total)return
      e.currentTarget.setPointerCapture(e.pointerId)
      drag.current={id:e.pointerId,position:coordinate(e),original:share,...size}
    }}
    onPointerMove={e=>move(e,false)} onPointerUp={e=>{move(e,true);drag.current=null}}
    onLostPointerCapture={()=>{if(drag.current)setShare(drag.current.original);drag.current=null}}
    onDoubleClick={()=>change(null)} onKeyDown={e=>{
      if(![increase,decrease,'Home','End','Enter'].includes(e.key))return
      e.preventDefault()
      const {details,total}=measure()
      if(e.key==='Enter')change(null)
      else if(e.key==='Home'||e.key==='End')change(e.key==='Home'?min:max)
      else if(total)change(details*100/total+(e.key===increase?5:-5))
    }}/>
}

export default function DetailSplit({section,expanded,expand,dirty,beside,setBeside,widthShare,setWidthShare,children}){
  const [share,setShare]=useState(()=>preference('height'))
  useEffect(()=>{
    if(!expanded)return
    const exit=e=>{if(e.key==='Escape'&&!document.querySelector('dialog[open]'))expand(false)}
    window.addEventListener('keydown',exit)
    return ()=>window.removeEventListener('keydown',exit)
  },[expanded,expand])
  const label=expanded?'Aufteilung wiederherstellen':'Trackdetails maximieren'
  const splitLabel=beside&&!expanded?'Untereinander anzeigen':'Nebeneinander anzeigen'
  return <>
    <Divider {...{section,share,setShare}}/>
    <Divider section={section} share={widthShare} setShare={setWidthShare} axis="width"/>
    <Panel name="details" id="tour-details" style={share==null?undefined:{'--detail-grow':share/(100-share)}} initial className="trackdetails"
      onChange={open=>{if(!open)expand(false)}} title={<>
        Trackdetails{dirty&&' · Ungespeicherte Änderungen'}
        <button type="button" className="split-details" aria-pressed={beside&&!expanded} aria-label={splitLabel} title={splitLabel}
          onClick={e=>{e.preventDefault();setBeside(expanded||!beside);expand(false)}}>
          <Icon name="split"/>
        </button>
        <button type="button" className="maximize-details" aria-label={label} title={label}
          onClick={e=>{e.preventDefault();expand(!expanded)}}>
          <Icon name={expanded?'shrink':'full'}/>
        </button>
      </>}>
      {children}
    </Panel>
  </>
}
