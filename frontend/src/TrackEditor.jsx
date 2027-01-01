import React,{useEffect,useLayoutEffect,useMemo,useRef,useState} from 'react'
import L from 'leaflet'
import {Marker,MapContainer,TileLayer,Polyline,CircleMarker,useMapEvents} from './MapLayers'
import TrackDirection from './TrackDirection'
import AppHeader from './AppHeader'
import {ProfileAxes,ProfileGuide,useProfileWidth} from './Elevation'
import {profileLayout} from './profileLayout'
import {positionPin} from './Position'
import {indexTrack,nearest as nearestOnTrack} from './trackPosition'
import {MapPicker} from './Basemaps'
import {fillGap,extensionPoint,distance,interpolate,cut,extension,estimate,withTime,sameTrack,smooth} from './points'
import {summarize,shortcut} from './editorModel'
import {GapRepair,useEditorTerrain,ExtensionOptions,RangeTerrainNotice} from './GapRepair'
import SplitTrack from './SplitTrack'
import './trackEditor.css'

const xy=p=>[p.lat,p.lon]

// Remembers which editor sections the viewer keeps open or closed.
const OPEN_KEY='gpxtracks.editor.open'
function useOpen(name,initial){
  const [open,setOpen]=useState(()=>{
    try{return JSON.parse(localStorage.getItem(OPEN_KEY)||'{}')[name]??initial}catch{return initial}
  })
  function onToggle(e){
    const next=e.currentTarget.open
    if(next===open)return
    setOpen(next)
    try{localStorage.setItem(OPEN_KEY,JSON.stringify({...JSON.parse(localStorage.getItem(OPEN_KEY)||'{}'),[name]:next}))}catch{}
  }
  return {open,onToggle}
}
const fmt=(n,d=2)=>n==null?'–':n.toLocaleString('de-DE',{maximumFractionDigits:d})
const coords=parts=>parts.map(s=>s.map(xy))
const single=(s,a)=>({s,a,b:a})

const handle=L.divIcon({className:'te-handle',iconSize:[22,22]})
const moved=(p,q)=>p.lat!==q.lat||p.lon!==q.lon
const typing=t=>t?.closest?.('input,select,textarea,dialog[open]')

const ICONS={
  select:'M5 3l13 7-6 1.5L9.5 18z',
  range:'M3 12h18M7 8l-4 4 4 4M17 8l4 4-4 4',
  add:'M12 5v14M5 12h14',
  gap:'M4 17c3-8 5-8 8 0s5 8 8 0M4 17h.01M20 17h.01',
  undo:'M9 14L4 9l5-5M4 9h10a6 6 0 010 12h-3',
  redo:'M15 14l5-5-5-5M20 9H10a6 6 0 000 12h3',
  prev:'M15 18l-6-6 6-6',next:'M9 18l6-6-6-6',
  erase:'M4 7h16M10 11v6M14 11v6M9 7V4h6v3M6 7l1 13h10l1-13'
}
function Icon({name}){
  return <svg className={"te-icon"+(name==="select"?" te-filled":"")} viewBox="0 0 24 24" aria-hidden="true"><path d={ICONS[name]}/></svg>
}

const TOOLS=[
  ['select','Auswählen','Punkt anklicken. Mit Umschalt-Klick die Auswahl erweitern.'],
  ['range','Bereich','Ersten Punkt anklicken, dann das Ende des Bereichs.'],
  ['add','Ergänzen','Neue Punkte per Kartenklick anfügen.'],
  ['erase','Entfernen','Einzelklick entfernt einen Punkt, Doppelklick zoomt. Darunter Auswahl entfernen und Track kürzen.'],
  ['gap','Lücke schließen','Fehlenden Weg zwischen zwei Messpunkten nachzeichnen.']
]
// Below this zoom points lie too close together for single clicks.
const ERASE_ZOOM=17

function Dots({parts,source,s,a,b}){
  const [view,refresh]=useState(0)
  const map=useMapEvents({moveend:()=>refresh(n=>n+1),resize:()=>refresh(n=>n+1)})
  useEffect(()=>{
    const zoom=map.getZoom()
    if(zoom<17)return
    const bounds=map.getBounds()
    const layer=L.layerGroup().addTo(map)
    const dot=(p,fillColor,radius)=>L.circleMarker(xy(p),{interactive:false,radius,color:'white',weight:1,fillColor,fillOpacity:1}).addTo(layer)
    parts.forEach((seg,j)=>seg.forEach((p,i)=>{
      const orig=source[p.part][p.ref]
      if(orig&&moved(p,orig)&&bounds.contains(xy(orig)))dot(orig,'#808a98',5)
      if(!bounds.contains(xy(p))||j===s&&(i===a||i===b))return
      const color=j===s&&i>a&&i<b?'#cf5000':!orig?'#16805a':moved(p,orig)||p.ele!==orig.ele?'#8239ac':'#086cc4'
      dot(p,color,zoom>=19?5:3)
    }))
    return ()=>layer.remove()
  },[map,view,parts,source,s,a,b])
  return null
}

function TimeEditor({segment,end,apply}){
  const label=end?'Zielzeit':'Startzeit'
  const extra=useMemo(()=>extension(segment,end),[segment,end])
  const suggestion=useMemo(()=>estimate(segment,end),[segment,end])
  const [stamp,write]=useState(''),[automatic,mark]=useState(false)
  useEffect(()=>{write('');mark(false)},[segment])
  if(!extra)return null
  const outer=extra.points[0]
  function suggest(){
    const d=new Date(suggestion.stamp)
    write(new Date(+d-d.getTimezoneOffset()*60000).toISOString().slice(0,19))
    mark(true)
  }
  return <details className="te-card te-time"><summary>{label} ergänzen <span>{fmt(extra.km*1000,0)} m neue Strecke</span></summary>
    <small>{outer.time?(outer.estimated?'Geschätzt':'Ergänzt')+' · '+new Date(outer.time).toLocaleString('de-DE'):'Ohne Zeitangabe bleiben Dauer und Tempo offen.'}</small>
    {suggestion?<><button onClick={suggest}>{label} schätzen</button>
      {automatic&&<small>Schätzung · {fmt(suggestion.speed,1)} km/h · {Math.floor(suggestion.seconds/60)} min {suggestion.seconds%60} s</small>}</>:
      <small>Zu wenige geeignete Messwerte für eine Schätzung.</small>}
    <label>{label} in Gerätezeit<input type="datetime-local" step="1" value={stamp} onChange={e=>{write(e.target.value);mark(false)}}/></label>
    <small>{Number.isFinite(Date.parse(extra.points[extra.anchor].time))?'Die Zeiten der neuen Punkte bis zur Aufzeichnung werden nach Wegstrecke verteilt.':'Am angrenzenden Messpunkt fehlt die Zeit. Nur der äußere Punkt erhält die eingegebene Zeit.'}</small>
    <div className="te-buttons"><button disabled={!stamp} onClick={()=>apply(automatic?suggestion.stamp:stamp,automatic)}>{label} übernehmen</button>
    {extra.points.slice(0,extra.anchor).some(p=>p.time)&&<button onClick={()=>apply(null,false)}>Zeiten entfernen</button>}</div>
  </details>
}

function MapInput({parts,choose,insert,erase,target,onZoom,point,last,focus,zoomTo,hover,onHover,dragged}){
  // Allow Leaflet to handle double-click zoom before changing the track.
  // Keep the point itself: earlier clicks can shift its index in the meantime.
  const timers=useRef(new Set())
  const current=useRef()
  useLayoutEffect(()=>{current.current={parts,erase}})
  function cancelErase(){
    for(const timer of timers.current)clearTimeout(timer)
    timers.current.clear()
  }
  const erasing=!!erase
  useLayoutEffect(()=>cancelErase,[erasing])
  function queueErase(p){
    const timer=setTimeout(()=>{
      timers.current.delete(timer)
      const {parts,erase}=current.current
      if(!erase)return
      for(const [j,segment] of parts.entries()){
        const i=segment.indexOf(p)
        if(i!==-1)return erase(j,i)
      }
    },500)
    timers.current.add(timer)
  }
  function nearest(e){
    let best=28,hit
    parts.forEach((part,s)=>part.forEach((p,i)=>{
      const d=map.latLngToContainerPoint(xy(p)).distanceTo(e.containerPoint)
      if(d<best){best=d;hit=[s,i]}
    }))
    return hit
  }
  const track=useMemo(()=>indexTrack(coords(parts)),[parts])
  const pixels=useRef(null)
  function clearHover(){onHover(null);target(null)}
  function trackHover(e){
    if(!pixels.current)pixels.current=track.map(line=>line.map(p=>({...p,...map.latLngToLayerPoint(p)})))
    const previous=hover&&track[hover[0]]?.[hover[1]]
    const hit=nearestOnTrack(pixels.current,e.layerPoint,previous)
    return hit?[hit.s,hit.i]:null
  }
  useLayoutEffect(()=>{pixels.current=null;clearHover()},[parts,erasing])
  const map=useMapEvents({
    click:e=>{
      if(insert)return insert(e.latlng.wrap())
      const hit=nearest(e),extend=e.originalEvent.shiftKey
      if(erase&&!extend){
        if(e.originalEvent.detail>1)return cancelErase()
        // Too far out: the click only zooms in on the spot.
        if(map.getZoom()<ERASE_ZOOM)return map.setView(e.latlng,ERASE_ZOOM)
        return hit&&queueErase(parts[hit[0]][hit[1]])
      }
      if(hit)choose(...hit,extend)
    },
    mousedown:e=>{if(erase&&e.originalEvent.detail>1)cancelErase()},
    dblclick:cancelErase,
    zoomstart:()=>{cancelErase();clearHover()},
    movestart:clearHover,
    moveend:()=>{pixels.current=null},
    viewreset:()=>{pixels.current=null},
    mousemove:e=>{
      if(dragged||e.originalEvent.buttons)return clearHover()
      const deleting=erase&&map.getZoom()>=ERASE_ZOOM
      const hit=deleting?nearest(e)??null:trackHover(e)
      target(deleting?hit:null)
      onHover(hit)
    },
    mouseout:clearHover,
    zoomend:()=>onZoom(map.getZoom())
  })
  useEffect(()=>{onZoom(map.getZoom())},[map])
  const overview=useRef(!focus)
  const initialParts=useRef(parts)
  useEffect(()=>{
    if(parts!==initialParts.current)overview.current=false
  },[parts])
  useEffect(()=>{
    if(focus)map.fitBounds([xy(point),xy(last)],{padding:[35,35],maxZoom:17,animate:false})
    // Resize the initial overview until navigation or editing takes over.
    const leaveOverview=()=>{overview.current=false}
    const bounds=L.latLngBounds(parts.flatMap(segment=>segment.map(xy)))
    const observer=new ResizeObserver(()=>{
      const fit=overview.current
      map.invalidateSize({animate:false})
      if(fit)map.fitBounds(bounds,{padding:[32,32],maxZoom:16,animate:false})
      overview.current=fit
    })
    map.on('movestart',leaveOverview)
    observer.observe(map.getContainer())
    return ()=>{
      map.off('movestart',leaveOverview)
      observer.disconnect()
    }
  },[map])
  useEffect(()=>{
    const visible=map.getBounds().pad(-.08)
    if(!visible.contains(xy(point))||!visible.contains(xy(last))){
      if(point===last)map.panTo(xy(point),{animate:false})
      else map.fitBounds([xy(point),xy(last)],{padding:[35,35],maxZoom:17,animate:false})
    }
  },[map,point,last])
  // Explicit request from the panel: frame the whole selection.
  useEffect(()=>{
    if(!zoomTo)return
    if(point===last)map.setView(xy(point),Math.max(map.getZoom(),18))
    else map.fitBounds(zoomTo.map(xy),{padding:[40,40],maxZoom:19})
  },[zoomTo])
  return null
}

function chart(parts){
  let km=0,lo=Infinity,hi=-Infinity
  const points=parts.map(seg=>seg.map((p,i)=>{
    if(i)km+=distance(seg[i-1],p)
    if(p.ele!=null){lo=Math.min(lo,p.ele);hi=Math.max(hi,p.ele)}
    return {km,h:p.ele}
  }))
  return {points,km,lo,hi}
}

function Plot({graph,s,a,b,choose,selectRange,hover,setHover}){
  const {points,km,lo,hi}=graph
  const {element,width}=useProfileWidth()
  const layout=useMemo(()=>profileLayout(width,km,lo,hi),[width,km,lo,hi])
  const {x,y,left,right,top,bottom}=layout
  const curves=useMemo(()=>points.flatMap(seg=>{
    const runs=[]
    let run=[]
    for(const p of seg){
      if(p.h==null){if(run.length)runs.push(run);run=[]}
      else run.push(p)
    }
    if(run.length)runs.push(run)
    return runs
  }).map((run,i)=>run.length===1?<circle key={i} cx={x(run[0].km)} cy={y(run[0].h)} r="3" fill="#0b60af"/>:
    <polyline key={i} points={run.map(p=>x(p.km)+','+y(p.h)).join(' ')} fill="none" stroke="#0b60af" strokeWidth="2"/>),[points,layout])
  const start=points[s][a],end=points[s][b]
  const drag=useRef(null)
  function hitAt(e,limit){
    const box=e.currentTarget.getBoundingClientRect()
    const pos=Math.max(0,Math.min(1,(e.clientX-box.left-left)/(right-left)))*km
    let best=Infinity,hit
    points.forEach((seg,j)=>(limit==null||j===limit)&&seg.forEach((p,i)=>{
      const d=Math.abs(p.km-pos)
      if(d<best){hit=[j,i];best=d}
    }))
    return hit
  }
  function down(e){
    if(e.button!==0||!e.isPrimary)return
    const offset=e.clientX-e.currentTarget.getBoundingClientRect().left
    if(offset<left-1||offset>right+1)return
    e.currentTarget.setPointerCapture(e.pointerId)
    drag.current={id:e.pointerId,x:e.clientX,from:hitAt(e)}
  }
  function move(e,finish=false){
    if(e.pointerType==='mouse'&&!finish){
      const offset=e.clientX-e.currentTarget.getBoundingClientRect().left
      setHover(offset>=left-1&&offset<=right+1?hitAt(e):null)
    }
    const d=drag.current
    if(!d||e.pointerId!==d.id)return
    if(Math.abs(e.clientX-d.x)>3)d.dragged=true
    if(d.dragged){
      const [j,i]=d.from
      const [,n]=hitAt(e,j)
      selectRange(j,Math.min(i,n),Math.max(i,n))
    }else if(finish)choose(...d.from)
    if(finish)drag.current=null
  }
  const h=hover&&points[hover[0]]?.[hover[1]]
  const panel=useOpen('profile',true)
  return <details className="te-plot profile-panel" open={panel.open} onToggle={e=>{if(!e.currentTarget.open)setHover(null);panel.onToggle(e)}}>
    <summary className="te-plot-head">Höhenprofil</summary>
    {h&&<span className="position-label">{fmt(h.km,2)} km · {h.h==null?'–':fmt(h.h,0)+' m'} · Punkt {hover[1]+1}</span>}
    <div className="te-plot-area elevation">
      <svg ref={element} height={bottom+28} role="img" aria-label="Höhenprofil des Arbeitsstands in Metern über der Strecke in Kilometern"
        onPointerDown={down} onPointerMove={e=>move(e)}
        onPointerUp={e=>move(e,true)} onPointerLeave={()=>setHover(null)} onLostPointerCapture={()=>{drag.current=null}}>
        <rect x={Math.min(x(start.km),right-2)} y={top} width={Math.max(2,x(end.km)-x(start.km))} height={bottom-top} fill="#ffe3c2"/>
        <ProfileAxes layout={layout}/>
        {curves}
        {[start,end].map((p,i)=><g key={i}>
          <line x1={x(p.km)} x2={x(p.km)} y1={top} y2={bottom} stroke="#bc4600" strokeWidth="2"/>
          {p.h!=null&&<circle cx={x(p.km)} cy={y(p.h)} r="4" fill="#bc4600" stroke="white" strokeWidth="1.5"/>}
        </g>)}
        {h&&<ProfileGuide {...{x,y,top,bottom}} km={h.km} height={h.h}/>}
      </svg>
    </div>
    <small className="te-plot-help">{Number.isFinite(lo)?'Werte vor Glättung.':'Keine Höhenangaben.'} Klicken wählt einen Punkt, Ziehen einen Bereich.</small>
  </details>
}

function duration(v){
  const secs=(Date.parse(v.finish)-Date.parse(v.start))/1000
  return secs>0?Math.floor(secs/3600)+' h '+Math.floor(secs/60%60)+' min '+Math.floor(secs%60)+' s':'–'
}
const clock=value=>Number.isFinite(Date.parse(value))?new Date(value).toLocaleString('de-DE'):'–'
const stats=[
  ['Trackpunkte',v=>v.count],['Länge',v=>fmt(v.km,3)+' km'],['Dauer',duration],
  ['Startzeit',v=>clock(v.start)],['Zielzeit',v=>clock(v.finish)],
  ['Anstieg',v=>v.up==null?'–':fmt(v.up,0)+' m'],['Abstieg',v=>v.down==null?'–':fmt(v.down,0)+' m'],
  ['Als Rundtour erkannt',v=>v.loop?'Ja':'Nein']
]
const titles={save:'Änderungen speichern',undo:'Letzte Speicherung rückgängig machen',reset:'Original wiederherstellen'}

export default function TrackEditor({maps,page,api,lock,busy,activities,saved}){
  const [data,setData]=useState(),[error,fail]=useState('')
  const {id,range,revision}=page.start||{}
  const url='tracks/'+id+'/editor'
  useEffect(()=>{
    if(!id)return
    const controller=new AbortController()
    api(url,{signal:controller.signal}).then(setData).catch(e=>{if(!controller.signal.aborted)fail(e.message)})
    return ()=>controller.abort()
  },[id])
  if(!data)return <><AppHeader title="Track-Editor"><button onClick={page.back}>← Zurück</button></AppHeader>
    <div className="imports" role="status">{error||(id?'Track wird geladen …':'Bitte zuerst einen Track wählen.')}</div></>
  return <Work {...{page,data,api,url,maps,lock,busy,activities,saved}} range={revision===data.revision?range:null}/>
}

function Work({page,data,api,url,maps,lock,busy,activities,saved,range}){
  const [state,set]=useState(()=>({
    parts:data.segments,...(range?.first!=null?{s:range.segment,a:range.first+1,b:range.last-1}:single(range?.segment??0,range?.point??0))
  }))
  const {parts,s,a,b}=state
  const part=parts[s],point=part[a],dirty=useMemo(()=>!sameTrack(parts,data.segments),[parts,data])
  const pending=useMemo(()=>dirty?summarize(data.segments,parts):'',[dirty,parts,data])
  const [past,back]=useState([]),[future,forward]=useState([])
  const [mode,tool]=useState('select'),[end,setEnd]=useState(true)
  const [method,setMethod]=useState('none')
  const [value,input]=useState(''),[height,setHeight]=useState('')
  const [error,fail]=useState(''),[preview,show]=useState(null)
  const [dragged,drag]=useState(null),[hover,writeHover]=useState(null),[zoomTo,frame]=useState(null)
  function setHover(next){
    writeHover(prev=>prev?.[0]===next?.[0]&&prev?.[1]===next?.[1]?prev:next)
  }
  const [anchor,setAnchor]=useState(false)
  const [zoom,setZoom]=useState(0),[target,setTarget]=useState(null)
  const heightPanel=useOpen('height',true),historyPanel=useOpen('history',false),keysPanel=useOpen('keys',false),exactPanel=useOpen('exact',false)
  const origin=data.original[point.part][point.ref]
  const dialog=useRef(null)
  const graph=useMemo(()=>chart(parts),[parts])
  const original=useMemo(()=>coords(data.original),[data])
  const lines=useMemo(()=>coords(parts),[parts])
  const repairing=mode==='gap'
  const gapRepair=useEditorTerrain({part,start:state.gap,first:a,last:b,lock,fail,close:()=>tool('select'),
    applyRange:segment=>commit(parts.map((p,k)=>s===k?segment:p)),
    apply:result=>commit(parts.map((p,k)=>s===k?result.segment:p),single(s,result.last))})
  const {useTerrain,setUseTerrain}=gapRepair
  const finishGap=repairing?gapRepair.finishGap:()=>tool('select')
  const adding=mode==='add'||repairing
  const canGap=a+1<part.length&&b<=a+1
  useLayoutEffect(()=>{page.dirty.current=dirty},[dirty])
  function attempt(fn){
    fail('')
    try{fn()}catch(e){fail(e.message)}
  }
  function selectEndpoint(j,atEnd){
    fail('')
    setEnd(atEnd)
    set({parts,...single(j,atEnd?parts[j].length-1:0)})
  }
  function switchTool(next){
    fail('')
    if(next==='add'){
      setMethod('none')
      selectEndpoint(s,end)
    }
    if(next==='gap'){
      if(!canGap)return fail('Zum Schließen einer Lücke bitte den letzten Punkt vor der Lücke wählen.')
      setUseTerrain(false)
      set({parts,s,a,b:a,gap:a})
    }
    setAnchor(next==='range')
    tool(next)
  }
  function choose(j,i,extend=false){
    fail('')
    if(mode==='range'&&anchor){
      // First click of the range tool sets its start.
      setAnchor(false)
      return set({...state,...single(j,i)})
    }
    if((mode==='range'||extend)&&s===j){
      // Grow or shrink the selection towards the clicked point.
      set({...state,a:Math.min(a,i),b:i<a?b:Math.max(i,a)})
    }else set({...state,...single(j,i)})
    if(mode!=='select'&&mode!=='erase')tool('select')
  }
  function selectRange(s,a,b){
    set({...state,s,a,b})
    if(mode!=='erase')tool('select')
    fail('')
  }
  function movePoint(to){
    drag(null)
    if(!to||!Number.isFinite(to.lat)||Math.abs(to.lat)>90)return
    replace(part.map((p,i)=>i===a?{...p,lat:to.lat,lon:to.lon}:p))
  }
  function step(from,pop,to,push){
    if(!from.length)return
    const previous=from.at(-1)
    pop(from.slice(0,-1))
    push([...to,{state,repairing}])
    set(previous.state)
    tool(previous.repairing?'gap':'select')
    fail('')
  }
  const undo=()=>step(past,back,future,forward),redo=()=>step(future,forward,past,back)
  function commit(next,pos={s,a,b}){
    if(sameTrack(next,parts))
      return fail('Die Auswahl bleibt unverändert.')
    back([...past.slice(-39),{state,repairing}]);forward([]);set({parts:next,...pos})
    if(mode!=='erase'&&(!adding||repairing&&pos.gap==null))tool('select')
  }
  function replace(seg){
    const updated=seg.map((p,i)=>{
      if(!p.terrain||p.ele===part[i].ele&&p.lat===part[i].lat&&p.lon===part[i].lon)return p
      const copy={...p}
      delete copy.terrain
      return copy
    })
    commit(parts.map((p,i)=>i===s?updated:p))
  }
  function adjust(kind){
    attempt(()=>{
      if(kind==='interpolate')return replace(interpolate(part,a,b))
      if(kind==='smooth')return replace(smooth(part,a,b))
      const n=Number(value.replace(',','.'))
      if(kind!=='restore'&&(!value.trim()||!Number.isFinite(n)))throw Error('Bitte Höhe oder Versatz eingeben.')
      replace(part.map((p,i)=>{
        if(i<a||i>b)return p
        if(kind==='shift'&&p.ele==null)throw Error('Für Punkte ohne Höhe bitte einen Wert setzen.')
        const ele=kind==='restore'?(p.ref==null?null:data.original[p.part][p.ref].ele):kind==='shift'?p.ele+n:n
        if(Math.abs(ele)>100000)throw Error('Höhe außerhalb des zulässigen Bereichs.')
        return {...p,ele}
      }))
    })
  }
  function remove(kind){
    attempt(()=>{
      const next=cut(parts,s,a,b,kind)
      const j=kind==='start'?0:Math.min(s,next.length-1)
      commit(next,single(j,kind==='start'?0:Math.min(a,next[j].length-1)))
    })
  }
  function erasePoint(j,i){
    setTarget(null)
    attempt(()=>{
      const next=cut(parts,j,i,i,'delete')
      const k=Math.min(j,next.length-1)
      commit(next,single(k,Math.min(i,next[k].length-1)))
    })
  }
  function insert({lat,lng}){
    attempt(()=>{
      if(repairing){
        const segment=fillGap(part,state.gap,b,lat,lng)
        return commit(parts.map((p,k)=>s===k?segment:p),{...single(s,b+1),gap:state.gap})
      }
      const next=extensionPoint(part.at(end?-1:0),lat,lng,method==='fixed'?height:null)
      const apply=segment=>commit(parts.map((p,k)=>k===s?segment:p),single(s,end?segment.length-1:0))
      if(method==='terrain')return gapRepair.extend(end,next,apply)
      apply(end?[...part,next]:[next,...part])
    })
  }
  async function submit(action,confirm=false,split=null){
    lock(true);fail('')
    const location=action==='split'?(confirm?{segment:preview.segment,point:preview.point}:{segment:s,point:a}):null
    const body=JSON.stringify({...location,...split,revision:data.revision,action,segments:action==='save'?parts:undefined})
    try{
      const result=await api(url+(confirm?'?save=true':''),{method:'POST',body})
      if(confirm){
        page.dirty.current=false
        await saved(result.geometry_changed,result.second_id)
      }else{
        show({...result,...location,action})
        dialog.current.showModal()
      }
    }catch(e){fail(e.message)}finally{lock(false)}
  }
  const focusSelection=()=>frame(part.slice(a,b+1))
  // Keyboard: the latest closure handles each key press.
  const keys=useRef()
  keys.current=e=>{
    if(busy||typing(e.target))return
    const command=shortcut(e)
    if(!command)return
    e.preventDefault()
    if(command==='undo')undo()
    else if(command==='redo')redo()
    else if(command==='previous'&&!repairing)a>0&&choose(s,a-1)
    else if(command==='next'&&!repairing)b<part.length-1&&choose(s,b+1)
    else if(command==='extendLeft'&&!repairing)a>0&&set({...state,a:a-1})
    else if(command==='extendRight'&&!repairing)b<part.length-1&&set({...state,b:b+1})
    else if(command==='delete')remove('delete')
    else if(command==='escape'){fail('');if(mode!=='select')tool('select');else if(a!==b)set({...state,b:a})}
    else if(command==='focus')focusSelection()
  }
  useEffect(()=>{
    const listener=e=>keys.current(e)
    window.addEventListener('keydown',listener)
    return ()=>window.removeEventListener('keydown',listener)
  },[])
  const selection=useMemo(()=>{
    const heights=part.slice(a,b+1).map(p=>p.ele).filter(h=>h!=null)
    if(!heights.length)return 'ohne Höhe'
    const lo=Math.min(...heights),hi=Math.max(...heights)
    return lo===hi?fmt(lo)+' m':fmt(lo,0)+' bis '+fmt(hi,0)+' m'
  },[part,a,b])
  const km=i=>fmt(graph.points[s][i].km,2)
  const many=a!==b
  const hint=mode==='range'?(anchor?'Ersten Punkt des Bereichs anklicken.':'Jetzt das Ende des Bereichs anklicken.'):mode==='add'?(!end?'Vom bisherigen Start aus rückwärts klicken.':'Vom bisherigen Ende aus weiterzeichnen.'):
    repairing?'Fehlenden Weg in Laufrichtung anklicken.':
    mode==='erase'?(zoom<ERASE_ZOOM?'Zum Entfernen näher heranzoomen. Ein Klick zoomt auf die Stelle.':'Angeklickter Punkt wird entfernt.'):null
  const hovered=hover&&lines[hover[0]]?.[hover[1]]
  return <div className="te">
    <AppHeader title="Track-Editor">
      <span className="te-history">
        <button title="Rückgängig (Strg+Z)" aria-label="Rückgängig" disabled={busy||!past.length} onClick={undo}><Icon name="undo"/></button>
        <button title="Wiederholen (Strg+Y)" aria-label="Wiederholen" disabled={busy||!future.length} onClick={redo}><Icon name="redo"/></button>
      </span>
      <button disabled={busy} onClick={page.back}>Abbrechen</button>
      <button disabled={busy||!dirty||repairing&&useTerrain} className="primary" onClick={()=>submit('save')}>Speichern …</button>
    </AppHeader>
    {error&&<p role="alert">{error}<button aria-label="Hinweis schließen" onClick={()=>fail('')}>×</button></p>}
    {busy&&<small role="status" className="te-busy">Track wird verarbeitet …</small>}
    <div className="te-grid" inert={busy?'':undefined}>
      <div className="te-view">
        <div className="maphead">
          <h2>{data.title}</h2>
          <div className="te-key"><span>Original</span><span>Arbeitsstand</span><span>Auswahl</span><span className="te-new">Neu</span><span className="te-edited">Geändert</span></div>
        </div>
        <div className={'te-map-frame te-mode-'+mode}>
          <MapContainer trackResize={false} maxZoom={21} className="te-map" bounds={lines.flat()} boundsOptions={{padding:[32,32],maxZoom:16}} preferCanvas>
            {maps.active&&<TileLayer key={maps.url+':'+maps.active.zoom+maps.credit} maxZoom={21} maxNativeZoom={maps.active.zoom} url={maps.url} attribution={maps.credit}/>}
            <TrackDirection lines={lines}/>
            <MapInput parts={parts} point={point} last={part[b]} choose={choose} insert={adding?insert:null}
              erase={mode==='erase'&&!busy&&!preview?erasePoint:null} target={setTarget} hover={hover} onHover={setHover} dragged={dragged} onZoom={setZoom} focus={!!range} zoomTo={zoomTo}/>
            <Polyline interactive={false} positions={original} pathOptions={{weight:7,color:'#85909c',opacity:.65}}/>
            <Polyline interactive={false} positions={dragged?lines.map((seg,j)=>j===s?seg.map((q,i)=>i===a?xy(dragged):q):seg):lines} pathOptions={{weight:3,color:'#086cc4'}}/>
            <Polyline interactive={false} positions={lines[s].slice(a,b+1)} pathOptions={{weight:6,color:'#cf5000'}}/>
            {repairing&&<Polyline interactive={false} positions={lines[s].slice(state.gap,b+2)}
              pathOptions={{color:'#cf5000',weight:5,dashArray:'8 6'}}/>}
            {repairing&&<CircleMarker center={lines[s][b+1]} interactive={false} radius={7} pathOptions={{color:'#bf4600',fillOpacity:1,fillColor:'white'}}/>}
            <Dots parts={parts} source={data.original} {...{s,a,b}}/>
            {!many&&!adding&&mode!=='erase'?<Marker position={lines[s][a]} draggable icon={handle} title="Ziehen, um den Punkt zu verschieben" eventHandlers={{
              drag:e=>{setHover(null);const p=e.target.getLatLng().wrap();drag({lat:p.lat,lon:p.lng})},
              dragend:e=>{const p=e.target.getLatLng().wrap();movePoint({lat:p.lat,lon:p.lng})}
            }}/>: [a,...(many?[b]:[])].map(i=><CircleMarker key={i} interactive={false} center={lines[s][i]} radius={7} pathOptions={{color:'#bf4600',fillOpacity:1,fillColor:'white'}}/>)}
            {mode==='erase'&&target&&lines[target[0]]?.[target[1]]&&<CircleMarker center={lines[target[0]][target[1]]} interactive={false} radius={9}
              pathOptions={{color:'white',weight:2,fillColor:'#c0392b',fillOpacity:1}}/>}
            {hovered&&!target&&!dragged&&<Marker position={hovered} icon={positionPin} interactive={false} keyboard={false} zIndexOffset={1500}/>}
          </MapContainer>
          {!!maps.options.length&&<div className="map-tools"><MapPicker maps={maps}/></div>}
          {(hint||dragged)&&<div className="te-map-hint" role="status">
            {dragged?'Verschiebung · '+fmt(distance(point,dragged)*1000,1)+' m':hint}
            {!dragged&&<button onClick={finishGap}>{repairing&&useTerrain?'Höhen laden':'Fertig'}</button>}
          </div>}
        </div>
        <Plot {...{graph,s,a,b,choose,selectRange,hover,setHover}}/>
      </div>
      <div className="te-tools">
        <div className="te-sticky">
          <div className="te-toolbar" role="toolbar" aria-label="Werkzeug für Kartenklicks">
            {TOOLS.map(([key,label,help])=><button key={key} data-tool={key} title={help} aria-pressed={mode===key}
              disabled={key==='gap'&&!canGap&&mode!=='gap'} onClick={()=>mode===key&&key!=='select'?finishGap():switchTool(key)}>
              <Icon name={key}/>{label}</button>)}
          </div>
          <div className={'te-pending'+(dirty?' te-dirty':'')} role="status">
            {dirty?<><strong>Nicht gespeichert</strong> · {pending}</>:'Keine ungespeicherten Änderungen'}
          </div>
        </div>
        {mode==='add'&&<ExtensionOptions count={parts.length} index={s}
          selectSegment={j=>selectEndpoint(j,end)} setEnd={value=>selectEndpoint(s,value)}
          {...{end,method,setMethod,height,setHeight}}/>}
        {mode==='erase'&&<div className="te-card te-mode te-erase">
          <p>Ein Einzelklick entfernt den Punkt nach kurzer Verzögerung. Ein Doppelklick zoomt nur. Für mehrere Punkte einen Bereich im Höhenprofil ziehen und hier entfernen.</p>
          <div className="te-buttons">
            <button className="te-danger" onClick={()=>remove('delete')} title="Entf">{many?`${b-a+1} ausgewählte Punkte entfernen`:`Punkt ${a+1} entfernen`}</button>
            <button onClick={()=>remove('start')}>Track ab Punkt {a+1} beginnen</button>
            <button onClick={()=>remove('end')}>Track bei Punkt {b+1} beenden</button>
          </div>
          <small>Beim Kürzen entfallen auch alle Segmente vor dem neuen Start oder nach dem neuen Ziel. Strg+Z macht jeden Schritt rückgängig.</small>
        </div>}
        {repairing&&<GapRepair part={part} start={state.gap} last={b} {...gapRepair}/>}

        <div className="te-card te-selection" role="group" aria-label="Auswahl">
          <div className="te-selection-head">
            <button aria-label="Voriger Punkt (←)" title="Voriger Punkt (←)" disabled={repairing||!a} onClick={()=>choose(s,a-1)}><Icon name="prev"/></button>
            <div>
              <h2>{many?`Punkte ${a+1}–${b+1}`:`Punkt ${a+1}`} <span>von {part.length}{parts.length>1?' · Segment '+(s+1):''}</span></h2>
              <small>{many?`km ${km(a)} – ${km(b)} · ${fmt((graph.points[s][b].km-graph.points[s][a].km)*1000,0)} m`:`km ${km(a)}`}</small>
            </div>
            <button aria-label="Nächster Punkt (→)" title="Nächster Punkt (→)" disabled={repairing||b===part.length-1} onClick={()=>choose(s,b+1)}><Icon name="next"/></button>
          </div>
          <dl className="te-facts">
            <div><dt>Höhe</dt><dd>{many?selection:fmt(point.ele)+' m'}</dd></div>
            {many?<div><dt>Punkte</dt><dd>{b-a+1}</dd></div>:
              <div><dt>Zeit</dt><dd>{point.time?new Date(point.time).toLocaleString('de-DE'):'ohne Zeit'}</dd></div>}
            {!many&&<div className="te-wide"><dt>Position</dt><dd>{fmt(point.lat,6)}, {fmt(point.lon,6)}</dd></div>}
          </dl>
          {!many&&point.terrain&&<small>Höhe aus Geländemodell · Mapzen Terrain Tiles</small>}
          {!many&&point.ref==null&&<small className="te-tag te-tag-new">Neu ergänzter Punkt</small>}
          {!many&&point.ref!=null&&point.ele!==origin.ele&&<small className="te-tag">Originalhöhe {fmt(origin.ele)} m</small>}
          {!many&&origin&&moved(point,origin)&&<div className="te-moved">
            <small className="te-tag">Um {fmt(distance(point,origin)*1000,1)} m verschoben</small>
            <button onClick={()=>movePoint(origin)}>Zurück an Originalposition</button>
          </div>}
          {!many&&dirty&&!repairing&&<small>Vor dem Teilen bitte Änderungen speichern.</small>}
          {!many&&!adding&&mode!=='erase'&&<small className="te-help">Zum Verschieben den orangefarbenen Griff in der Karte ziehen.</small>}
          <div className="te-buttons">
            <button onClick={focusSelection} title="Auswahl in der Karte zeigen (F)">In Karte zeigen</button>
            {many&&<button onClick={()=>set({...state,b:a})}>Nur ersten Punkt</button>}
            {!repairing&&(a>0||b<part.length-1)&&<button onClick={()=>set({...state,a:0,b:part.length-1})}>{parts.length>1?'Ganzes Segment':'Alle Punkte'}</button>}
            {!many&&<button disabled={dirty||(!s&&!a)||(s===parts.length-1&&a===part.length-1)}
              onClick={()=>submit('split')}>Track teilen</button>}
          </div>
          <details className="te-exact" {...exactPanel}>
            <summary>Punkte genau wählen</summary>
            {parts.length>1&&<label>Segment<select value={s} onChange={e=>choose(+e.target.value,0)}>{parts.map((p,i)=><option key={i} value={i}>{i+1} · {p.length} Punkte</option>)}</select></label>}
            <div className="te-row">
              {['Von Punkt','Bis Punkt'].map((label,i)=><label key={label}>{label}<input type="number" disabled={repairing} min="1" max={part.length} key={(i?b:a)+'-'+s} defaultValue={(i?b:a)+1}
                onKeyDown={e=>{if(e.key==='Enter')e.target.blur()}} onBlur={e=>{
                  const n=Number(e.target.value)-1
                  if(Number.isInteger(n)&&n>=0&&n<part.length)set({...state,a:i?Math.min(a,n):n,b:i?n:Math.max(b,n)})
                  else e.target.value=(i?b:a)+1
                }}/></label>)}
            </div>
          </details>
        </div>

        <details className="te-card" {...heightPanel}>
          <summary>Höhe {many?`der ${b-a+1} Punkte`:'des Punkts'}</summary>
          <div className="te-inline">
            <input inputMode="decimal" aria-label="Höhe oder Versatz in Metern" value={value} placeholder={'z. B. '+fmt(point.ele,0)} onChange={e=>input(e.target.value)}
              onKeyDown={e=>{if(e.key==='Enter')adjust('set')}}/>
            <span>m</span>
            <button onClick={()=>adjust('set')}>Setzen</button>
            <button onClick={()=>adjust('shift')} title="Den Wert zu jeder Höhe addieren, z. B. -12">Addieren</button>
          </div>
          <div className="te-buttons">
            <button onClick={()=>adjust('interpolate')} title="Verbindet die beiden Nachbarhöhen über die Strecke">Interpolieren</button>
            <button disabled={b-a<2} onClick={()=>adjust('smooth')} title="Gleitender Mittelwert über je fünf Punkte">Glätten</button>
            <button onClick={()=>adjust('restore')}>Originalhöhe</button>
          </div>
          {!adding&&<div className="te-buttons">
            <button onClick={gapRepair.updateRange}>Höhenmodell anwenden</button>
          </div>}
          <small>Interpolieren verbindet die Höhen vor und nach der Auswahl. Glätten mittelt jede Höhe mit ihren Nachbarn.</small>
        </details>

        {[false,true].map(end=>{
          const j=end?parts.length-1:0,seg=parts[j]
          return seg.at(end?-1:0).ref==null&&<TimeEditor key={String(end)} segment={seg} end={end}
            apply={(stamp,automatic)=>attempt(()=>commit(parts.map((p,k)=>j===k?withTime(p,end,stamp,automatic):p)))}/>
        })}

        <details className="te-card" {...historyPanel}><summary>Gespeicherte Änderungen <span>{data.history.length||'keine'}</span></summary>
          <small>Die Originaldatei bleibt unverändert. Zurücksetzen löscht den Bearbeitungsverlauf.</small>
          <ol className="te-log">{data.history.map((v,i)=><li key={i}><time>{new Date(v.stamp.replace(' ','T')+'Z').toLocaleString('de-DE')}</time>{v.summary}</li>)}</ol>
          {data.history.length>0&&<div className="te-buttons">{['undo','reset'].map(action=><button key={action} disabled={dirty} onClick={()=>submit(action)}>{titles[action]}</button>)}</div>}
          {data.history.length>0&&dirty&&<small>Vorher die aktuellen Änderungen speichern oder verwerfen.</small>}
        </details>

        <details className="te-card te-keys" {...keysPanel}><summary>Tastenkürzel</summary>
          <dl>
            <div><dt>← →</dt><dd>Voriger / nächster Punkt</dd></div>
            <div><dt>Umschalt + ← →</dt><dd>Auswahl erweitern</dd></div>
            <div><dt>Umschalt + Klick</dt><dd>Auswahl bis zum Punkt erweitern</dd></div>
            <div><dt>Entf</dt><dd>Auswahl entfernen</dd></div>
            <div><dt>F</dt><dd>Auswahl in der Karte zeigen</dd></div>
            <div><dt>Esc</dt><dd>Werkzeug beenden / Auswahl verkleinern</dd></div>
            <div><dt>Strg + Z / Strg + Y</dt><dd>Rückgängig / Wiederholen</dd></div>
          </dl>
        </details>
      </div>
    </div>
    <RangeTerrainNotice dialog={gapRepair.rangeDialog} first={a} last={b} confirm={gapRepair.confirmRange}/>
    <dialog className="settings-dialog" ref={page.dialog}>
      <h2>Ungespeicherte Änderungen verwerfen?</h2>
      {pending&&<p>{pending}</p>}
      <button onClick={()=>page.dialog.current.close()}>Weiter bearbeiten</button>
      <button onClick={()=>page.close(page.pending.current)}>Verwerfen</button>
    </dialog>
    <dialog className="settings-dialog te-preview" ref={dialog} onClose={()=>show(null)}>
      {preview?.action==='split'?<SplitTrack {...{preview,activities,duration}} title={data.title}
        close={()=>dialog.current.close()} confirm={fields=>{dialog.current.close();submit('split',true,fields)}}/>:preview&&<>
        <h2>{preview.action==='save'?'Änderungen prüfen':titles[preview.action]}</h2>
        <p className="te-summary">{preview.summary}</p>
        <table><thead><tr><th>Track</th><th>Bisher</th><th>Danach</th></tr></thead>
          <tbody>{stats.map(([label,read])=>{
            const before=read(preview.before),after=read(preview.after)
            return <tr key={label} className={before!==after?'te-changed':undefined}><th>{label}</th><td>{before}</td><td>{after}</td></tr>
          })}</tbody>
        </table>
        {preview.split_warning&&<p className="te-warn">Teil 2 bleibt als eigener Track erhalten. Der wiederhergestellte Abschnitt kann dadurch doppelt vorliegen. Namen, Aktivitäten, Ortsangaben und Wegpunktzuordnungen bleiben unverändert.</p>}
        {preview.warn&&<p className="te-warn">Start oder Ziel hat sich verschoben. Bitte die beibehaltenen manuellen Ortsangaben prüfen.</p>}
        <p><small>{preview.action==='reset'?'Alle gespeicherten Trackänderungen werden gelöscht.':'Die Originaldatei bleibt unverändert.'}</small></p>
        <div><button onClick={()=>dialog.current.close()}>Zurück zum Editor</button>
        <button className="primary" onClick={()=>{dialog.current.close();submit(preview.action,true)}}>{titles[preview.action]}</button></div>
      </>}
    </dialog>
  </div>
}
