import WaypointLibrary from './WaypointLibrary'
import BackupPanel from './Backup'
import TrackEditor from './TrackEditor'
import TrackDirection from './TrackDirection'
import {useBasemap} from './Basemaps'
import {HeightReview,useHeightProgress} from './HeightCheck'
import Services from './Services'
import RadiusFilter from './RadiusFilter'
import AppHeader,{Navigation} from './AppHeader'
import usePages,{pages} from './usePages'
import {ManualSearch,AlongRoute,Sights,useRoute} from './AlongRoute'
import Events from './Events'
import TrackLocations from './TrackLocations'
import {PositionLayer,positionStore} from './Position'
import Elevation,{Profile,useElevation,pointLabel} from './Elevation'
import {TrackSummary,Description,GpxExtra} from './TrackSummary'
import Settings from './Settings'
import {Filters} from './Filters.jsx'
import Icon from './Icon'
import Panel,{usePanel} from './Panel'
import ImportPanel from './ImportPanel'
import DetailSplit,{useDetailWidth} from './DetailSplit'
import Terrain from './Terrain'
import MapTools from './MapTools'
import {TourList,Chips,useGains} from './TourList'
import {matches,sortTracks,invalidRange,searchParams,heightFilterActive} from './filters.js'
import {Overview,colors,kind,createHighlight,trackBlue} from './Overview'
import L from 'leaflet'
import React,{useEffect,useState,useMemo,useRef} from 'react'
import {MapContainer,TileLayer,Marker,Polyline,Circle,CircleMarker,Popup,useMap,useMapEvents} from './MapLayers'
import {PersonalForm,PersonalView,Bulk} from './Personal'
import {useWaypoints} from './Waypoints'
import {tags} from './filters'
import {hasChanges,selectedTrack} from './trackEdit'
async function api(url,opts={}) {
  let r
  try{
    r=await fetch('/api/'+url,{...opts,headers:{'X-GPX-Action':'1'}})
  }catch(error){
    if(error.name==='AbortError')throw error
    throw Error('Server nicht erreichbar. Bitte Netzwerkverbindung prüfen und erneut versuchen.')
  }
  const data=await r.json()
  if(!r.ok)throw Object.assign(Error(data.detail?.message||data.detail||r.statusText),{status:r.status,confirmMove:data.detail?.confirm_move})
  return data
}
const heightIcon=L.divIcon({className:'height-pin',iconSize:[18,18]})
function View({full,reset,segments,single,choose,focus,pane,credit,highlight}){
  const map=useMap()
  useEffect(()=>{
    const narrow=window.matchMedia('(max-width:720px)')
    function gestures(){
      const scroll=single&&narrow.matches&&!full
      for(const handler of [map.dragging,map.scrollWheelZoom]){
        if(scroll)handler.disable()
        else handler.enable()
      }
    }
    gestures()
    narrow.addEventListener('change',gestures)
    return ()=>narrow.removeEventListener('change',gestures)
  },[map,full,single])
  useEffect(()=>{
    if(!credit)return
    const control=map.attributionControl
    control.addAttribution(credit)
    return ()=>control.removeAttribution(credit)
  },[map,credit])
  useEffect(()=>{
    // Refit on layout changes only until the user pans or zooms.
    let fit=true
    const manual=()=>{fit=false}
    function resize(){
      if(!map.getContainer().clientWidth)return
      const auto=fit
      map.invalidateSize({animate:false})
      if(!auto)return
      if(highlight){
        map.closePopup()
        if(highlight.path)map.fitBounds(highlight.path,{paddingTopLeft:[32,30],paddingBottomRight:[50,70],maxZoom:18,animate:false})
        else map.setView(highlight.center,Math.max(map.getZoom(),highlight.zoom||17),{animate:false})
      }else if(segments.length){
        map.fitBounds(segments.flat(),{paddingTopLeft:single?[52,35]:[28,28],
          paddingBottomRight:single?[66,42]:[52,30],maxZoom:16,animate:false})
      }else if(focus)map.fitBounds(focus.bounds,{maxZoom:15,padding:[16,16],animate:false})
      fit=true
    }
    resize()
    map.on('movestart',manual)
    const observer=new ResizeObserver(resize)
    observer.observe(map.getContainer())
    return ()=>{observer.disconnect();map.off('movestart',manual)}
  },[segments,single,map,pane,focus,highlight,reset])

  useMapEvents({click:e=>choose(e.latlng)})
  return null
}
function distance(km){
  return km<1?Math.round(km*1000)+' m':km.toLocaleString('de-DE',{maximumFractionDigits:2})+' km'
}

function WaypointDownload({track,hasNotes}){
  const [includeNotes,setIncludeNotes]=useState(false)
  const notes=hasNotes&&includeNotes
  const filename=track.filename.replace(/\.gpx$/i,'')+(notes?'_mit_Wegpunkten_und_Besuchsnotizen.gpx':'_mit_Wegpunkten.gpx')
  return <div className="waypoint-export">
    {hasNotes&&<label><input type="checkbox" role="switch" checked={notes} onChange={e=>setIncludeNotes(e.target.checked)}/> Besuchsnotizen einschließen</label>}
    <a href={'/api/tracks/'+track.id+'/with-waypoints'+(notes?'?notes=true':'')} download={filename}><Icon name="import"/> Aktuelle GPX mit persönlichen Wegpunkten</a>
    <small>Enthält persönliche Beschreibungen{notes?' und Besuchsnotizen':''}. Bitte vor der Weitergabe prüfen.</small>
  </div>
}

function Details({deleteTrack,searching,waypoints,waypointItems,catalog,profile,t,openEditor,locate,review,manual,save,busy,segments,info,route,focus,settings,editor,setEditor,dirty}){
  const items=settings.activities.items
  const hasNotes=waypointItems.some(p=>!!p.note)
  if(editor)return <>
    <h2>Angaben bearbeiten</h2>
    <form onSubmit={e=>{e.preventDefault();if(dirty&&!busy)save()}}>
      <PersonalForm track={t} tracks={catalog} items={items} meta={editor.meta} set={meta=>setEditor({...editor,meta})}/>
      <TrackLocations track={t} info={info} segments={segments} editing edits={editor.location_edits}
        change={location_edits=>setEditor({...editor,location_edits})}/>
      <div className="edit-actions">
        <button type="button" disabled={busy} onClick={()=>setEditor(null)}>Abbrechen</button>
        <button className="primary" disabled={!dirty||busy}>Änderungen speichern</button>
      </div>
    </form>
  </>
  return <>
  <Panel name="summary" title="Grunddaten" initial>
    <TrackSummary track={t} profile={profile}/>
    {t.time_note&&<small>{t.time_note}</small>}
    {(t.gap_m!=null||t.distance_km!=null)&&<div className="track-kind">
      {t.gap_m!=null&&<span>Abstand zwischen Start und Ziel: {distance(t.gap_m/1000)}</span>}
      {t.distance_km!=null&&<span>Abstand zum Suchpunkt: {distance(t.distance_km)}</span>}
    </div>}
  </Panel>
  <Panel name="metadata" title="Eigene Angaben"><PersonalView track={t} items={items}/></Panel>
  <Panel name="places" title="Start, Ziel und Streckenverlauf" initial>
    <TrackLocations track={t} info={info} segments={segments} edits={t.location_edits}/>
    <AlongRoute data={route} focus={focus} settings={settings}/>
  </Panel>
  {waypoints}
  <AlongRoute pois data={route} focus={focus} settings={settings}/>
  <Elevation edited={!!t.edited} openEditor={openEditor} onLocate={locate} canLocate={segments.length>0} data={profile} towns={route?.towns}>
    <HeightReview check={t.height_check} review={review} busy={busy}/>
  </Elevation>
  {t.description&&<Description text={t.description}/>}
  <GpxExtra text={t.gpx_extra}/>
  <Panel name="export" title="GPX-Dateien und Export">
  <div className="track-download"><a href={'/api/tracks/'+t.id+'/original'} download={t.filename}><Icon name="import"/> Original-GPX herunterladen</a>
  {!!t.edited&&<a href={'/api/tracks/'+t.id+'/edited'} download={t.filename.replace(/\.gpx$/i,'')+settings.backup_suffix+'.gpx'}><Icon name="import"/> Bearbeitete GPX herunterladen</a>}
  {!!waypointItems.length&&<WaypointDownload key={String(hasNotes)} track={t} hasNotes={hasNotes}/>}
  <a href={'/api/tracks/'+t.id+'/kml'} download={t.filename.replace(/\.gpx$/i,'')+'.kml'}><Icon name="import"/> KML für Google Earth</a>
  {!!waypointItems.length&&<a href={'/api/tracks/'+t.id+'/kml?include_waypoints=true'} download={t.filename.replace(/\.gpx$/i,'')+'-Wegpunkte.kml'}><Icon name="import"/> KML mit persönlichen Wegpunkten</a>}
  <small className="track-file">{t.filename}</small></div>
  </Panel>
  {manual}
  <Panel name="management" title="Verwaltung">
    <p>Beim Löschen gehen die eigenen Angaben, Bearbeitungen, Besuchsnotizen und nur diesem Track zugeordnete Wegpunkte verloren.</p>
    <button className="danger" disabled={busy||searching} onClick={deleteTrack}><Icon name="trash"/> Track löschen</button>
  </Panel></>
}
export default function App(){
  const searchInput=useRef(null)
  const [report,setReport]=useState({rows:[],total:0})
  const [importIds,setImportIds]=useState(null)
  const [results,setList]=useState([]),[selected,select]=useState(''),[segments,setSeg]=useState([]),[busy,lock]=useState(false),[msg,say]=useState('')
  const [query,setQ]=useState(''),[point,setPoint]=useState(''),[radius,setR]=useState(15),[pick,setPick]=useState(false),[filter,setFilter]=useState('')
  const [place,setPlace]=useState(''),[radiusOpen,showRadius]=usePanel('radius'),[appliedRadius,setAppliedRadius]=useState(''),[focus,setFocus]=useState(null)
  const section=useRef(null)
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
  const [pane,setPane]=useState('list')
  const coords=point.trim().split(',').map(x=>x.trim()?Number(x):NaN)
  const valid=coords.length===2&&Number.isFinite(coords[0])&&Number.isFinite(coords[1])&&Math.abs(coords[0])<=90&&Math.abs(coords[1])<=180&&Number(radius)>=.1&&Number(radius)<=1000
  const [settings,configure]=useState(null)
  const [draft,setDraft]=useState({}),[applied,apply]=useState(draft)
  const [previewError,failPreview]=useState(false)
  const [catalog,setCatalog]=useState([]),[geometry,setGeometry]=useState({})
  const [gains,gainError]=useGains(api,results,settings)
  const [filtersOpen,showFilters]=usePanel('filters')
  const [sorting,sort]=useState('')
  const link=useMemo(createHighlight,[])
  const nearby=new URLSearchParams(filter).has('lat')
  const order=sorting==='distance'&&!nearby?'recent':sorting||(nearby?'distance':'recent')
  function removeFilter(key){
    if(key==='radius')return resetRadius()
    if(key==='q')return setQ('')
    if(key==='Letzter Import')return setImportIds(null)
    if(key==='Tags')return setDraft(old=>({...old,Tags:'',anyTag:false}))
    setDraft(old=>({...old,[key]:''}))
  }
  const heightProgress=useHeightProgress(results,setList,api)
  const list=useMemo(()=>sortTracks(results.filter(t=>(!importIds||importIds.has(t.id))&&matches(t,applied,gains[t.id])),order,gains),[results,applied,gains,order,importIds])
  const legend=useMemo(()=>colors(settings?.activities.items||[]),[settings])
  // Refreshing statistics or sorting a list must not reset a manually panned map.
  const visibleIds=useMemo(()=>JSON.stringify(list.map(t=>t.id).sort()),[list])
  const preview=useMemo(()=>JSON.parse(visibleIds).flatMap(id=>geometry[id]||[]),[visibleIds,geometry])
  function open(t){
    if(searching)return
    if(t.id===selected)setPane('map')
    else guard(()=>{select(t.id);setPane('map')})
  }
  const [updates,setUpdates]=useState({})
  const current=t=>updates[t.id]||t.locations
  const pending=settings&&(settings.reverse||settings.osm_mode!=='online')&&catalog.some(t=>Object.values(current(t)).some(p=>
    ['In Bearbeitung','Dienst pausiert'].includes(p.state)))
  useEffect(()=>{
    if(!pending)return
    const controller=new AbortController()
    let timer
    async function poll(){
      try{
        const data=await api('locations/tracks',{signal:controller.signal})
        if(!controller.signal.aborted)setUpdates(data)
      }catch(e){
        if(!controller.signal.aborted)say('Ortsdaten konnten nicht aktualisiert werden: '+e.message)
      }finally{
        if(!controller.signal.aborted)timer=setTimeout(poll,5000)
      }
    }
    timer=setTimeout(poll,5000)
    return ()=>{clearTimeout(timer);controller.abort()}
  },[pending,settings,catalog])
  const [version,reloadRoute]=useState(0)
  const route=useRoute(selected,settings,api,version,setUpdates)
  const [sight,setSight]=useState(null)
  const [heightMark,highlightHeight]=useState(null)
  useEffect(()=>{setSight(null);highlightHeight(null)},[selected])
  function locateHeight(point){
    const segment=segments[point.segment]
    if(!segment?.[point.point])return
    expand(false);cursor.clear();setSight(null)
    setPick(false)
    highlightHeight({id:selected,center:segment[point.point],label:pointLabel(point),
      path:point.first==null?null:segment.slice(point.first,point.last+1)})
    document.querySelector('.map')?.scrollIntoView({block:'center'})
  }
  function focusSight(p){
    expand(false);cursor.clear();setPois(true)
    highlightHeight(null)
    setSight(p)
    document.querySelector('.map')?.scrollIntoView({block:'center'})
  }
  const maps=useBasemap(settings)
  const [editor,setEditor]=useState(null)
  const active=selectedTrack(list,results,selected,!!editor)
  // Background height results may change a filtered list while editing. Keep the form open.
  useEffect(()=>{if(selected&&!active&&!editor)select('')},[selected,!!active,editor])
  const profile=useElevation(active?.id,api,settings||{},active?.revision)
  const cursor=useMemo(()=>positionStore(segments),[segments])
  const [reset,refit]=useState(0)
  function fitTrack(){
    cursor.clear();setSight(null);highlightHeight(null);refit(v=>v+1)
  }
  // A visit note may be the only reason a track matches the current search.
  const [notesChanged,setNotesChanged]=useState(false)
  function invalidateNoteSearch(){
    if(new URLSearchParams(filter).has('q'))setNotesChanged(true)
  }
  const [wpVersion,refreshPoints]=useState(0)
  const wp=useWaypoints(active?.id,api,()=>{
    expand(false);setPick(false);setSight(null);highlightHeight(null);setPane('map');cursor.clear()
  },p=>{
    expand(false);cursor.clear();setSight(null);setPane('map')
    highlightHeight({id:selected,center:[p.latitude,p.longitude],label:p.name,waypoint:p.id})
    requestAnimationFrame(()=>document.querySelector('.map')?.scrollIntoView({block:'center'}))
  },[settings?.waypoint_categories?.version,settings?.waypoint_radius,settings?.waypoint_duplicate,active?.revision,wpVersion].join(':'),invalidateNoteSearch)
  const correction=useMemo(()=>wp.correction?{center:[wp.correction.latitude,wp.correction.longitude],zoom:18}:null,[wp.correction])
  const mark=active&&heightMark?.id===selected&&(!heightMark.waypoint||wp.focused(heightMark))?heightMark:null
  const [mapHint,showHint]=useState(true)
  const confirmTrack=useRef(null),continuation=useRef(null)
  const dirty=hasChanges(editor,active)
  useEffect(()=>{
    if(!dirty)return
    function prevent(e){e.preventDefault();e.returnValue=''}
    window.addEventListener('beforeunload',prevent)
    return ()=>window.removeEventListener('beforeunload',prevent)
  },[dirty])
  function guard(next){
    if(busy)return
    if(dirty){
      continuation.current=next
      confirmTrack.current.showModal()
    }else{
      setEditor(null)
      next()
    }
  }
  const page=usePages(busy,{dirty,run:guard})
  useEffect(()=>{if(!active||pick||page.name)expand(false)},[!!active,pick,page.name])
  useEffect(()=>{say('')},[page.name])
  function visit(key,group){
    guard(()=>{
      if(key==='einstellungen')run(async()=>{
        configure(await api('settings'))
        page.show(key,group)
      })
      else page.show(key,group)
    })
  }
  function reviewHeight(reviewed){
    if(busy||editor||!active)return
    run(async()=>{
      await api('tracks/'+active.id+'/height-review',{method:'POST',body:JSON.stringify(reviewed)})
      const updated={...active,height_check:{...active.height_check,reviewed}}
      setList(rows=>rows.map(t=>t.id===updated.id?updated:t))
      if(!matches(updated,applied,gains[updated.id])){
        select('')
        setPane('list')
      }
    })
  }
  function saveTrack(next){
    run(async()=>{
      await api('tracks/'+active.id,{method:'PUT',body:JSON.stringify({...editor,revision:active.revision})})
      setEditor(null)
      await refresh(filter,applied,true)
      next?.()
    })
  }
  async function refresh(q=filter,filters=applied,reload=false,signal){
    const items=await api('tracks?'+q,{signal})
    if(signal?.aborted)return
    const all=q && reload?await api('tracks'):items
    if(!q||reload)setCatalog(all)
    link.set(null);setUpdates({});setList(items);setFilter(q);apply(filters)
    select(old=>items.some(t=>t.id===old&&matches(t,filters,gains[t.id]))?old:'')
  }
  useEffect(()=>{run(async()=>{
    const initial=await api('settings')
    configure(initial);setR(initial.radius)
    await refresh('')
  })},[])
  useEffect(()=>{
    if(!catalog.some(t=>!geometry[t.id]))return
    failPreview(false)
    const controller=new AbortController()
    api('overview',{signal:controller.signal}).then(setGeometry).catch(e=>{
      if(!controller.signal.aborted){failPreview(true);say('Übersicht: '+e.message)}
    })
    return ()=>controller.abort()
  },[catalog])
  useEffect(()=>{let live=true;setSeg([]);if(selected)api('tracks/'+selected+'/geometry').then(x=>{if(live)setSeg(x)}).catch(e=>{if(live)say(e.message)});return ()=>{live=false}},[selected,active?.revision])
  async function run(fn){lock(true);say('');try{await fn()}catch(e){say(e.message)}finally{lock(false)}}
  function deleteTrack(){
    if(!active||busy||searching||editor)return
    const t=active
    if(!window.confirm(`„${t.meta.Trackname||t.title}“ endgültig aus gpxTracks löschen? Eigene Angaben, Bearbeitungen, Besuchsnotizen und nur diesem Track zugeordnete Wegpunkte werden gelöscht. GPX-Dateien außerhalb der Datenbank bleiben erhalten. Ein erneuter Import erfordert eine Bestätigung.`))return
    run(async()=>{
      await api('tracks/'+t.id+'?'+new URLSearchParams({revision:t.revision}),{method:'DELETE'})
      select('');setPane('list');setFocus(null)
      setGeometry(old=>Object.fromEntries(Object.entries(old).filter(([id])=>id!==t.id)))
      await refresh(filter,applied,true)
      say('Track gelöscht.')
    })
  }
  async function reimport(index){
    const row=report.rows[index]
    if(busy||row?.status!=='zuvor gelöscht'||!row.file)return
    if(!window.confirm(`„${row.name}“ wurde früher gelöscht. Jetzt als neuen Track importieren? Frühere Angaben und Bearbeitungen werden nicht wiederhergestellt.`))return
    run(async()=>{
      const result=await api('import?'+new URLSearchParams({name:row.name,reimport:'true'}),{method:'POST',body:row.file})
      setReport(old=>({...old,rows:old.rows.map((r,i)=>i===index?{name:r.name,...result}:r)}))
      await refresh(filter,applied,true)
    })
  }
  async function upload(files){
    const rows=[]
    setReport({total:files.length,rows:[]})
    for(const f of files){
      try{
        const result=await api('import?'+new URLSearchParams({name:f.name}),{method:'POST',body:f})
        rows.push({name:f.name,...result,...(result.status==='zuvor gelöscht'?{file:f}:{})})
      }catch(e){rows.push({name:f.name,error:e.message})}
      setReport({total:files.length,rows:[...rows]})
    }
    await refresh(filter,applied,true)
  }
  function showImport(id,ids){
    resetSearch()
    setImportIds(ids);setList(catalog);setFilter('')
    select(id);setPane(id?'map':'list');setSide(true)
    page.home()
  }
  function resetRadius(){
    setPlace('');setPoint('');setPick(false);setFocus(null);setAppliedRadius('')
    setR(settings?.radius||15)
  }
  function resetSearch(){
    const empty={}
    setNotesChanged(false);resetRadius();setQ('');setDraft(empty);apply(empty);setImportIds(null);select('');sort('')
  }
  const hasSearch=!!(query||point||place||importIds||Object.values(draft).some(Boolean))
  const invalid=invalidRange(draft)
  const target=searchParams(query,valid?coords:null,radius)
  const [searching,setSearching]=useState(false)
  const [attempt,retry]=useState(0)
  const [searchError,setSearchError]=useState('')
  useEffect(()=>{
    setSearchError('');setSearching(false)
    if(!settings||busy||editor||page.name||invalid)return
    if(target===filter&&!notesChanged){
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
        if(target===filter)return
        select('')
        setFocus(valid?{bounds:L.latLng(coords).toBounds(Number(radius)*2000)}:null)
        setAppliedRadius(valid?(place||point)+' · '+Number(radius).toLocaleString('de-DE')+' km':'')
      }catch(e){if(!signal.aborted)setSearchError(e.message)}
      finally{if(!signal.aborted)setSearching(false)}
    },300)
    return ()=>{clearTimeout(timer);controller.abort()}
  },[settings,busy,editor,page.name,target,filter,draft,applied,invalid,attempt,notesChanged])
  useEffect(()=>{
    function shortcut(e){
      if(page.name||busy||editor||document.querySelector('dialog[open]'))return
      if((e.ctrlKey||e.metaKey)&&e.key.toLowerCase()==='k'){
        e.preventDefault();setFull(false);setSide(true);setPane('list')
        requestAnimationFrame(()=>{searchInput.current?.focus();searchInput.current?.select()})
      }
    }
    window.addEventListener('keydown',shortcut)
    return ()=>window.removeEventListener('keydown',shortcut)
  },[page.name,busy,editor])
  function editDetails(){
    wp.stop()
    setPick(false)
    setEditor({meta:active.meta,location_edits:active.location_edits})
    const details=section.current.querySelector('.trackdetails')
    details.open=true
    requestAnimationFrame(()=>{
      details.scrollTop=0
      details.scrollIntoView({block:'nearest'})
      details.querySelector('input')?.focus({preventScroll:true})
    })
  }
  return <>
  {page.name==='editor'&&settings&&<TrackEditor maps={maps} page={page} api={api} lock={lock} busy={busy} saved={async geometryChanged=>{
    setSight(null);highlightHeight(null)
    if(geometryChanged)setGeometry({})
    try{
      await refresh(filter,applied,true)
      if(geometryChanged)reloadRoute(v=>v+1)
    }catch(e){
      window.alert('Track gespeichert. Die Ansicht konnte nicht aktualisiert werden. Bitte Seite neu laden.')
      window.location.reload()
      return
    }
    page.close()
  }}/>}
  {page.name==='einstellungen'&&settings&&<Settings tracks={catalog} api={api} page={page} message={msg} initial={settings} busy={busy} save={(values,delta)=>run(async()=>{
    const updated=await api('settings',{method:'PUT',body:JSON.stringify(values)})
    if(updated.activities.version!==settings.activities.version||values.api_key||JSON.stringify(updated.categories)!==JSON.stringify(settings.categories)||['osm_mode','osm_m','loop_m','reverse','route_places','sample_m','overpass'].some(k=>updated[k]!==settings[k]))await refresh(filter,applied,true)
    if(applied.Aktivität&&!updated.activities.items.some(a=>a.id===applied.Aktivität))removeFilter('Aktivität')
    configure(updated);if(!point.trim()&&updated.radius!==settings.radius)setR(updated.radius)
    page.close(delta)
  })}/>}
  <dialog ref={confirmTrack} className="settings-dialog" aria-labelledby="track-question">
    <h2 id="track-question">Ungespeicherte Änderungen</h2>
    <p>Möchtest du die Änderungen an diesem Track speichern?</p>
    <div>
      <button onClick={()=>confirmTrack.current.close()}>Abbrechen</button>
      <button onClick={()=>{confirmTrack.current.close();setEditor(null);continuation.current()}}>Verwerfen</button>
      <button className="primary" onClick={()=>{confirmTrack.current.close();saveTrack(continuation.current)}}>Speichern</button>
    </div>
  </dialog>
  {page.name&&page.name!=='editor'&&page.name!=='einstellungen'&&settings&&<div className="admin-page">
    <div className="settings-top"><AppHeader title={page.name==='import'?'Import':pages[page.name]}>
      <button disabled={busy} onClick={page.back}>← Zurück</button>
    </AppHeader></div>
    <div className="settings-content">
      <p role="status">{msg}</p>
      {page.name==='dienste'&&<Services configureGroup={group=>visit('einstellungen',group)} initial={settings} api={api} busy={busy}
        reload={()=>run(async()=>{await refresh(filter,applied,true);reloadRoute(v=>v+1);say('Trackansicht aktualisiert.')})}/>}
      {page.name==='wegpunkte'&&<WaypointLibrary tracks={catalog} api={api} show={showImport} busy={busy} lock={lock}
        changed={()=>{invalidateNoteSearch();refreshPoints(v=>v+1);highlightHeight(null)}}/>}
      {page.name==='protokoll'&&<Events api={api}/>}
      {page.name==='sicherung'&&<BackupPanel run={run} busy={busy} settings={settings} api={api} configure={()=>visit('einstellungen','backup')}/>}
      {page.name==='import'&&<ImportPanel {...{busy,report,catalog}} upload={files=>run(()=>upload(files))} reimport={reimport} show={showImport}/>}
    </div>
  </div>}
  <div hidden={!!page.name&&!!settings}><AppHeader>
    <Navigation pages={pages} disabled={!settings||busy} go={visit}/>
  </AppHeader>
  {results.some(t=>t.loop===null)&&<p className="imports">Trackdaten werden ergänzt. Nach Abschluss die Seite neu laden.</p>}
  <div className="feedback"><p role="status">{msg}</p></div>
  <nav aria-label="Ansicht">{[['list','Liste'],['map','Karte']].map(([key,title])=><button key={key} aria-pressed={pane===key} onClick={()=>setPane(key)}>{title}</button>)}</nav>
  <main data-pane={pane} data-side={side} data-full={full}><aside>
  <form onSubmit={e=>e.preventDefault()}>
  <fieldset disabled={busy||!!editor}>
  <h2><label htmlFor="track-query">Tracks suchen</label></h2>
  <div className="quick-search">
    <input id="track-query" ref={searchInput} placeholder="Name, Ort, Sehenswürdigkeit …" value={query}
      onChange={e=>setQ(e.target.value)} onKeyDown={e=>{if(e.key==='Escape'){e.preventDefault();setQ('')}}}/>
    {query&&<button type="button" aria-label="Suchtext löschen" onClick={()=>{setQ('');searchInput.current.focus()}}>×</button>}
  </div>
  <RadiusFilter key={settings?.osm_mode+':'+settings?.geocoder} settings={settings} api={api} place={place}
    setPlace={setPlace} point={point} setPoint={setPoint} radius={radius} setR={setR} busy={busy}
    pick={pick} togglePick={()=>{wp.stop();highlightHeight(null);setPick(!pick);if(!pick)setPane('map')}} clear={resetRadius}
    expanded={radiusOpen} show={showRadius} applied={appliedRadius}/>
  {point&&!valid&&<small role="alert">Koordinaten und Radius (0,1 bis 1000 km) prüfen.</small>}
  <button className="filter-toggle" type="button" aria-expanded={filtersOpen} aria-controls="filter-fields"
    onClick={()=>showFilters(!filtersOpen)}>Weitere Filter</button>
  <div id="filter-fields" hidden={!filtersOpen}><Filters items={settings?.activities.items||[]} tracks={catalog} values={draft} set={setDraft}/></div>
  {invalid&&<small role="alert">Bitte die Unter- und Obergrenzen prüfen.</small>}
  {hasSearch&&<button type="button" className="reset-search" onClick={resetSearch}>Zurücksetzen</button>}
  </fieldset>
  {editor&&<small>Zum Suchen die Bearbeitung abschließen.</small>}
  {searchError&&<small role="alert">{searchError} <button type="button" onClick={()=>retry(n=>n+1)}>Erneut versuchen</button></small>}
  </form>
  <Chips values={{q:new URLSearchParams(filter).get('q'),radius:appliedRadius,'Letzter Import':!!importIds,...applied,
    Aktivität:settings?.activities.items.find(a=>a.id===applied.Aktivität)?.name,Tags:tags(applied.Tags).join(', '),anyTag:tags(applied.Tags).length>1&&applied.anyTag}} busy={busy||!!editor} remove={removeFilter}/>
  <div className="list-heading"><h2>Tracks ({list.length})</h2>
    <select aria-label="Tracks sortieren" value={order} onChange={e=>sort(e.target.value)}>
      <option value="recent">Neueste zuerst</option><option value="old">Älteste zuerst</option>
      <option value="name">Name A–Z</option><option value="km">Längste zuerst</option>
      <option value="gain">Höchster Aufstieg</option><option value="duration">Längste Dauer</option>
      {nearby&&<option value="distance">Kürzester Abstand</option>}
    </select>
  {settings&&<Bulk list={list} tracks={catalog} items={settings.activities.items} disabled={busy||searching||!!editor}
    save={async body=>{
      lock(true)
      try{
        const result=await api('metadata',{method:'PUT',body:JSON.stringify(body)})
        try{await refresh(filter,applied,true);say(result.count+' Tracks aktualisiert.')}
        catch{say('Änderungen gespeichert. Bitte Seite neu laden.')}
      }finally{lock(false)}
    }}/>}
  </div>
  {heightProgress}
  {gainError?<small role="alert">Höhengewinne nicht erreichbar. Erneuter Versuch folgt.</small>:
    results.some(t=>!Object.hasOwn(gains,t.id))&&<small>Höhengewinne werden ergänzt …</small>}
  {!busy&&!searching&&!list.length&&hasSearch&&<div className="no-results">
    <p>Keine passenden Tracks gefunden.</p><button disabled={!!editor} onClick={resetSearch}>Suche zurücksetzen</button>
  </div>}
  <TourList {...{list,selected,open,current,legend,gains,link}} busy={busy||searching} showHeightBadges={heightFilterActive(applied)}/>
  </aside>
  <section ref={section} data-expanded={!!active&&expanded}
    data-split={!!active&&beside&&!expanded&&!full&&!pick}
    style={{'--detail-width':widthShare+'fr','--map-width':(100-widthShare)+'fr'}}><div className="maphead track-title">
  {active&&<button disabled={busy} title="Zur Übersicht" aria-label="Zur Übersicht" onClick={()=>guard(()=>select(''))}><Icon name="back"/></button>}
  <h2>{active?(active.meta.Trackname||active.title):'Übersicht · '+list.length}</h2>
  {active&&!editor&&<div className="te-actions">
    <button disabled={busy||searching} title="Angaben bearbeiten" aria-label="Angaben bearbeiten" onClick={editDetails}>
      <Icon name="edit"/><span>Angaben bearbeiten</span>
    </button>
    <button disabled={busy||searching} title="Track bearbeiten" aria-label="Track bearbeiten"
      onClick={()=>visit('editor',{id:active.id,revision:active.revision})}>
      <Icon name="route"/><span>Track bearbeiten</span>
    </button>
  </div>}
  </div>
  {!active&&<div className="legend">{[...new Set(list.map(kind))].map(k=><span key={k}><i style={{background:legend.get(k)}}/>{k}</span>)}</div>}{pick&&<p role="status">Für den Suchmittelpunkt in die Karte klicken.</p>}
  <div className="map-frame">
  {!editor&&wp.overlay}
  {terrain&&active&&segments.length>0&&<Terrain key={active.id} title={active.meta?.Trackname||active.title}
    segments={segments} maps={maps} points={wp.visibleAssigned} sights={pois?route?.pois:undefined} close={()=>setTerrain(false)}/>}
  <MapTools on3D={active&&segments.length&&!wp.moving&&!editor&&!pick?()=>setTerrain(true):null} {...{full,setFull,side,setSide,arrows,setArrows,pois,setPois,maps,active,fitTrack}}
    hasPois={!!route?.pois?.length}/>
  {mark&&!wp.moving&&<div className="height-focus">
    <strong role="status">{mark.label}</strong>
    <button type="button" aria-label="Markierung aufheben" onClick={fitTrack}>×</button>
  </div>}
  {!mark&&!wp.moving&&mapHint&&settings?.tiles_enabled==='1'&&!maps.options.length&&<div className="map-hint">
    <button disabled={busy} onClick={()=>visit('einstellungen','map')}>Hintergrundkarte einrichten</button>
    <button aria-label="Kartenhinweis schließen" onClick={()=>showHint(false)}>×</button>
  </div>}
  <MapContainer maxZoom={22} trackResize={false} center={[51.3,9.5]} zoom={6} preferCanvas className="map"><View full={full} reset={reset} single={!!active} highlight={correction||mark} credit={maps.credit} focus={focus} pane={pane} segments={active?segments:preview} choose={p=>{if(!editor&&wp.moving)wp.choose(p);else if(pick){setPlace('');showRadius(true);setPoint(p.lat.toFixed(6)+', '+p.lng.toFixed(6));setPick(false);setFull(false);setPane("list")}}}/>
  {maps.active&&<TileLayer key={maps.url+':'+maps.active.zoom} maxZoom={22} maxNativeZoom={maps.active.zoom} url={maps.url}/>}
  {!active&&<Overview link={link} tracks={list} geometry={geometry} legend={legend} open={open} pick={pick}/>}
  {valid&&<Circle interactive={false} center={coords} radius={Number(radius)*1000} pathOptions={{color:'#0b60af',dashArray:'5 5',fillOpacity:.07}}/>}
  {valid&&<CircleMarker center={coords} radius={4}><Popup>Suchmittelpunkt</Popup></CircleMarker>}
  {active&&segments.length>0&&<>
    <Polyline positions={segments} interactive={false} pathOptions={{color:trackBlue}}/>
    {!pick&&!wp.moving&&!page.name&&<PositionLayer cursor={cursor}/>}
    <TrackDirection lines={segments} arrows={arrows}/>
  </>}
  {active&&pois&&!pick&&!wp.moving&&<Sights data={route} focus={sight}/>}
  {mark?.path&&<Polyline positions={mark.path} interactive={false} pathOptions={{color:'#d14b00',weight:7,opacity:.9}}/>}
  {!pick&&!editor&&wp.markers}
  {mark&&!mark.waypoint&&<Marker position={mark.center} icon={heightIcon} interactive={false} keyboard={false} title={mark.label}/>}
  </MapContainer></div>
  {active&&<Profile data={profile} towns={route?.towns} cursor={cursor}/>}
  {active?<DetailSplit key={active.id} {...{section,expanded,expand,dirty,beside,setBeside,widthShare,setWidthShare}}>
    <Details deleteTrack={deleteTrack} searching={searching} waypoints={wp.panel} waypointItems={wp.assigned} catalog={catalog} profile={profile} openEditor={range=>visit('editor',{id:active.id,revision:active.revision,range})} locate={locateHeight} review={reviewHeight} manual={<ManualSearch key={active.id} id={active.id} settings={settings} data={route} api={api} reload={reloadRoute}/>} route={route} focus={focusSight} settings={settings} key={active.id+':'+active.revision} t={active} segments={segments} info={current(active)} busy={busy} editor={editor} dirty={dirty} setEditor={setEditor} save={()=>saveTrack()}/>
  </DetailSplit>:<p>{list.length?(preview.length?'Track auf der Karte oder in der Liste auswählen.':previewError?'Übersicht nicht verfügbar. Bitte Seite neu laden.':'Übersicht wird geladen …'):'Keine Tracks in der Auswahl.'}</p>}
  </section></main></div></>
}
