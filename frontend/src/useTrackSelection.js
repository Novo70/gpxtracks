import {useState,useEffect} from 'react'
import {selectedTrack} from './trackEdit'

const empty=[]

function useTrackResource(api,active,resource,say,fallback){
  const [result,setResult]=useState(null)
  const id=active?.id,revision=active?.revision
  useEffect(()=>{
    if(!id){setResult(null);return}
    const controller=new AbortController()
    const {signal}=controller
    api('tracks/'+id+'/'+resource,{signal}).then(value=>{
      if(!signal.aborted)setResult({id,revision,value})
    }).catch(error=>{if(!signal.aborted)say(error.message)})
    return ()=>controller.abort()
  },[api,id,revision,resource,say])
  return result&&result.id===id&&result.revision===revision?result.value:fallback
}

export default function useTrackSelection(list,results,editor,api,say){
  const [selected,select]=useState('')
  const active=selectedTrack(list,results,selected,!!editor)
  // Background height results may change a filtered list while editing. Keep the form open.
  useEffect(()=>{if(selected&&!active&&!editor)select('')},[selected,!!active,editor])
  const segments=useTrackResource(api,active,'geometry',say,empty)
  const details=useTrackResource(api,active,'details',say,null)
  return {active,selected,select,segments,details}
}
