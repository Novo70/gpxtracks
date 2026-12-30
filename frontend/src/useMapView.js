import {useState,useEffect} from 'react'
import {usePanel} from './Panel'
import {useDetailWidth} from './DetailSplit'

export default function useMapView(){
  const [expanded,expand]=useState(false)
  const [beside,setBeside]=usePanel('detailsBeside',false)
  const [widthShare,setWidthShare]=useDetailWidth()
  const [terrain,setTerrain]=useState(false)
  const [full,setFull]=useState(false),[side,setSide]=useState(true)
  const [arrows,setArrows]=useState(true),[pois,setPois]=useState(true)
  useEffect(()=>{
    if(!full)return
    const exit=e=>{if(e.key==='Escape'&&!document.querySelector('dialog[open]'))setFull(false)}
    window.addEventListener('keydown',exit)
    return ()=>window.removeEventListener('keydown',exit)
  },[full])
  return {expanded,expand,beside,setBeside,widthShare,setWidthShare,terrain,setTerrain,
    full,setFull,side,setSide,arrows,setArrows,pois,setPois}
}
