import {useLayoutEffect,useRef,useState} from 'react'

export const pages={import:'Importieren',wegpunkte:'Wegpunkte',dienste:'Dienste & Regionen',sicherung:'Sicherung',protokoll:'Protokoll',einstellungen:'Einstellungen'}
function current(){
  const key=location.hash.slice(1)
  return (key==='editor'||Object.hasOwn(pages,key))?key:''
}

export default function usePages(busy,guard){
  const [name,setName]=useState(current)
  const [start,setStart]=useState('')
  const dialog=useRef(null)
  const dirty=useRef(false),leaving=useRef(false),origin=useRef(null)
  const position=useRef(0),pending=useRef(-1),restoring=useRef(null)
  function remember(){
    origin.current={y:window.scrollY,element:document.activeElement}
  }
  function show(key,group=''){
    if(!name)remember()
    history.pushState({page:key,group,index:++position.current},'','#'+key)
    setStart(group)
    setName(key)
  }
  function close(delta=-1){
    leaving.current=true
    history.go(delta)
  }
  useLayoutEffect(()=>{
    // Give direct links a return destination, including after a reload.
    const key=current()
    if(Number.isInteger(history.state?.index)&&history.state.page===key){
      position.current=history.state.index
      setStart(history.state.group||'')
    }else{
      history.replaceState({page:'',index:0},'',location.pathname+location.search)
      if(key)history.pushState({page:key,index:++position.current},'','#'+key)
    }
    const previous=history.scrollRestoration
    history.scrollRestoration='manual'
    return ()=>{history.scrollRestoration=previous}
  },[])
  useLayoutEffect(()=>{
    if(name)window.scrollTo(0,0)
    else if(origin.current){
      origin.current.element?.focus({preventScroll:true})
      window.scrollTo(0,origin.current.y)
      origin.current=null
    }
  },[name])
  useLayoutEffect(()=>{
    function navigate(){
      const target=current()
      // A manually entered fragment creates a new entry without our state.
      if(!Number.isInteger(history.state?.index)||history.state.page!==target)
        history.replaceState({page:target,index:position.current+1},'',location.href)
      const delta=history.state.index-position.current
      if(restoring.current){
        if(!delta){
          const ready=restoring.current
          restoring.current=null
          ready()
        }
        return
      }
      if(target===name){
        position.current=history.state.index
        return
      }
      // Restore the original URL before asking. Replay exactly this move only
      // after discard or successful save, preserving Back and Forward history.
      if(!leaving.current&&(busy||dirty.current||(!name&&guard.dirty))){
        restoring.current=()=>{
          if(busy)return
          if(name){
            pending.current=delta
            dialog.current?.showModal()
          }else guard.run(()=>close(delta))
        }
        history.go(-delta)
        return
      }
      if(!name)remember()
      position.current=history.state.index
      dirty.current=leaving.current=false
      setStart(history.state.group||'')
      setName(target)
    }
    function unload(e){
      if(dirty.current){e.preventDefault();e.returnValue=''}
    }
    window.addEventListener('beforeunload',unload)
    window.addEventListener('popstate',navigate)
    return ()=>{
      window.removeEventListener('beforeunload',unload)
      window.removeEventListener('popstate',navigate)
    }
  },[name,busy,guard])
  function back(){
    if(dirty.current){
      pending.current=-1
      dialog.current.showModal()
    }else close()
  }
  return {name,start,show,dirty,dialog,close,home:()=>close(-position.current),back,pending}
}
