import {useEffect,useMemo,useState} from 'react'

export default function useTrackOverview(catalog,list,api,say){
  const [previewError,failPreview]=useState(false)
  const [geometry,setGeometry]=useState({})
  // Refreshing statistics or sorting a list must not reset a manually panned map.
  const visibleIds=useMemo(()=>JSON.stringify(list.map(t=>t.id).sort()),[list])
  const preview=useMemo(()=>JSON.parse(visibleIds).flatMap(id=>geometry[id]||[]),[visibleIds,geometry])
  useEffect(()=>{
    if(!catalog.some(t=>!geometry[t.id]))return
    failPreview(false)
    const controller=new AbortController()
    api('overview',{signal:controller.signal}).then(setGeometry).catch(e=>{
      if(!controller.signal.aborted){failPreview(true);say('Übersicht: '+e.message)}
    })
    return ()=>controller.abort()
  },[catalog])
  return {geometry,setGeometry,preview,previewError}
}
