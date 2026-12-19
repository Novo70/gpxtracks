// Client copy of track_editor.changes: same counting, same wording.
function index(parts){
  const points=new Map(),counts=new Map()
  for(const segment of parts)for(const p of segment){
    let key=p.part+'|'+p.ref
    if(p.ref==null){
      key+='|'+p.lat+'|'+p.lon
      const n=(counts.get(key)||0)+1
      counts.set(key,n)
      key+='|'+n
    }
    points.set(key,{ele:p.ele,time:p.time+'|'+(p.estimated??''),pos:p.lat+'|'+p.lon})
  }
  return points
}

export function summarize(before,after){
  const a=index(before),b=index(after)
  let removed=0,added=0,moved=0,heights=0,times=0
  for(const [k,v] of a){
    const w=b.get(k)
    if(!w){removed++;continue}
    if(v.pos!==w.pos)moved++
    if(v.ele!==w.ele)heights++
    if(v.time!==w.time)times++
  }
  for(const k of b.keys())if(!a.has(k))added++
  const label=(n,one,many)=>n+' '+(n===1?one:many)
  return [
    removed&&label(removed,'entfernt','entfernt'),added&&label(added,'ergänzt','ergänzt'),
    moved&&label(moved,'Punkt verschoben','Punkte verschoben'),heights&&label(heights,'Höhe geändert','Höhen geändert'),
    times&&label(times,'Zeit geändert','Zeiten geändert')
  ].filter(Boolean).join(' · ')
}

// Keyboard shortcuts of the editor. Returns a command name or null.
export function shortcut(e){
  const mod=e.ctrlKey||e.metaKey
  const key=e.key.length===1?e.key.toLowerCase():e.key
  if(mod&&key==='z')return e.shiftKey?'redo':'undo'
  if(mod&&key==='y')return 'redo'
  if(mod||e.altKey)return null
  return {ArrowLeft:e.shiftKey?'extendLeft':'previous',ArrowRight:e.shiftKey?'extendRight':'next',
    Delete:'delete',Backspace:'delete',Escape:'escape',f:'focus'}[key]??null
}
