import {useState,useEffect} from 'react'
import L from 'leaflet'
import {invalidRange,searchParams,enteringCoverage} from './filters.js'

export function useTrackFilters(settings){
  const [query,setQ]=useState(''),[point,setPoint]=useState(''),[radius,setR]=useState(15),[pick,setPick]=useState(false),[filter,setFilter]=useState('')
  const [place,setPlace]=useState(''),[appliedRadius,setAppliedRadius]=useState(''),[focus,setFocus]=useState(null)
  const coords=point.trim().split(',').map(x=>x.trim()?Number(x):NaN)
  const valid=coords.length===2&&Number.isFinite(coords[0])&&Number.isFinite(coords[1])&&Math.abs(coords[0])<=90&&Math.abs(coords[1])<=180&&Number(radius)>=.1&&Number(radius)<=1000
  const [draft,setDraft]=useState({}),[applied,apply]=useState(draft)
  const [notesChanged,setNotesChanged]=useState(false)
  function invalidateNoteSearch(){
    if(new URLSearchParams(filter).has('q'))setNotesChanged(true)
  }
  function resetRadius(){
    setPlace('');setPoint('');setPick(false);setFocus(null);setAppliedRadius('')
    setR(settings?.radius||15)
  }
  return {query,setQ,point,setPoint,radius,setR,pick,setPick,filter,setFilter,place,setPlace,
    appliedRadius,focus,setFocus,coords,valid,draft,setDraft,applied,apply,
    invalidateNoteSearch,resetRadius,setNotesChanged,notesChanged,setAppliedRadius}
}

export default function useTrackSearch(filters,refresh,select,paused){
  const {filter,draft,applied,apply,query,valid,coords,radius,point,place,
    notesChanged,setNotesChanged,setFocus,setAppliedRadius}=filters
  const invalid=invalidRange(draft)
  const target=searchParams(query,valid?coords:null,radius)
  const [searching,setSearching]=useState(false)
  const [attempt,retry]=useState(0)
  const [searchError,setSearchError]=useState('')
  useEffect(()=>{
    setSearchError('');setSearching(false)
    if(paused||invalid)return
    const coverageChanged=enteringCoverage(draft,applied)
    if(target===filter&&!notesChanged&&!coverageChanged){
      if(draft!==applied){apply(draft);select('')}
      return
    }
    const controller=new AbortController()
    const {signal}=controller
    setSearching(true)
    const timer=setTimeout(async()=>{
      try{
        await refresh(target,draft,false,signal)
        if(signal.aborted)return
        setNotesChanged(false)
        if(target===filter){
          if(coverageChanged)select('')
          return
        }
        select('')
        setFocus(valid?{bounds:L.latLng(coords).toBounds(Number(radius)*2000)}:null)
        setAppliedRadius(valid?(place||point)+' · '+Number(radius).toLocaleString('de-DE')+' km':'')
      }catch(e){if(!signal.aborted)setSearchError(e.message)}
      finally{if(!signal.aborted)setSearching(false)}
    },300)
    return ()=>{clearTimeout(timer);controller.abort()}
  },[paused,target,filter,draft,applied,invalid,attempt,notesChanged])
  return {invalid,searching,searchError,retry}
}
