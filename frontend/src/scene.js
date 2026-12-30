import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import {nearest} from './trackPosition.js'
import {addTrackDirection,showTrackDirection} from './terrainDirection.js'
import {rasterBackground,backgroundLayer,replaceBackground} from './terrainBase.js'

function elevations(key){
  return !key
    ?{type:'raster-dem',tiles:['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'],encoding:'terrarium',tileSize:256,maxzoom:15}
    :{type:'raster-dem',url:'https://api.maptiler.com/tiles/terrain-rgb-v2/tiles.json?key='+encodeURIComponent(key),encoding:'mapbox'}
}

function point(coordinates,name,color){
  return {type:'Feature',geometry:{type:'Point',coordinates},properties:{name,color}}
}

function bindPosition(map,cursor){
  const element=document.createElement('span')
  element.className='position-pin'
  const pin=new maplibregl.Marker({element})
  function render(){
    const pos=cursor.read().pos
    if(!pos){if(element.isConnected)pin.remove();return}
    pin.setLngLat([pos.center[1],pos.center[0]])
    if(!element.isConnected)pin.addTo(map)
  }
  // Reproject only after camera or elevation changes, never on every pointer event.
  let pixels
  const invalidate=()=>{pixels=null}
  map.on('move',invalidate)
  map.on('resize',invalidate)
  map.on('terrain',invalidate)
  map.on('sourcedata',e=>{if(e.sourceId==='dem')invalidate()})
  function locate(e,fixed){
    if(!fixed&&(cursor.read().fixed||e.originalEvent.buttons||map.isMoving()))return
    pixels??=cursor.lines.map(line=>line.map(p=>({...p,...map.project([p.lon,p.lat])})))
    cursor.show(nearest(pixels,e.point,cursor.read().pos),fixed)
  }
  map.on('mousemove',e=>locate(e,false))
  map.on('click',e=>locate(e,true))
  map.on('mouseout',()=>cursor.show(null))
  cursor.attach(([lat,lon])=>map.easeTo({center:[lon,lat],zoom:Math.min(19,Math.max(17,map.getZoom()+1))}))
  const unsubscribe=cursor.subscribe(render)
  render()
  const escape=e=>{if(e.key==='Escape')cursor.clear()}
  window.addEventListener('keydown',escape)
  return ()=>{
    window.removeEventListener('keydown',escape)
    unsubscribe()
    cursor.attach(null)
    pin.remove()
  }
}

export function createScene(container,cursor,layer,key,notify,onReady=()=>{}){
  const bounds=new maplibregl.LngLatBounds()
  const lines=cursor.lines.map(segment=>segment.map(({lat,lon})=>{
    bounds.extend([lon,lat])
    return [lon,lat]
  }))
  const track={type:'Feature',properties:{},geometry:{type:'MultiLineString',coordinates:lines.filter(line=>line.length>1)}}
  const singles=lines.filter(line=>line.length===1).map(line=>point(line[0],'Trackpunkt','#075da8'))
  const camera={padding:Math.min(48,container.clientHeight/6,container.clientWidth/6),maxZoom:16,pitch:55,bearing:-15}
  const map=new maplibregl.Map({
    container,attributionControl:false,pixelRatio:Math.min(devicePixelRatio,1.5),
    bounds,fitBoundsOptions:{...camera,pitch:0},pitch:0,bearing:-15,maxPitch:75,maxZoom:19,
    style:{
      version:8,
      sources:{
        ...(layer?{base:rasterBackground(layer)}:{}),dem:elevations(key),track:{type:'geojson',data:track},
        places:{type:'geojson',data:{type:'FeatureCollection',features:singles}}
      },
      layers:[
        {id:'background',type:'background',paint:{'background-color':'#e5eaf0'}},
        ...(layer?[backgroundLayer]:[]),
        {id:'outline',type:'line',source:'track',paint:{'line-color':'white','line-width':7}},
        {id:'line',type:'line',source:'track',paint:{'line-color':'#075da8','line-width':4}},
        {id:'places',type:'circle',source:'places',paint:{'circle-radius':6,'circle-color':['get','color'],'circle-stroke-width':2,'circle-stroke-color':'white'}}
      ]
    }
  })
  let failed=false,styleReady=false,loaded=false,relief=true
  let features=singles
  let baseReceived=!layer,demReceived=false,demFailed=false,demTimedOut=false,demTimer
  const hasTerrainProblem=()=>relief&&(demFailed||demTimedOut)
  const report=()=>notify(hasTerrainProblem()?'Höhendaten fehlen oder konnten nicht vollständig geladen werden. Gelände kann vorübergehend ausgeschaltet werden.':
    !baseReceived?'Hintergrundkarte nicht verfügbar. Bitte Verbindung und Kartendienst (WebGL/CORS) prüfen oder andere Karte wählen.':
    failed?'Kartendaten konnten nicht vollständig geladen werden.':'',hasTerrainProblem())
  let baseTimer=layer?setTimeout(report,12000):undefined
  map.on('error',e=>{
    if(e.sourceId==='dem'){
      demFailed=true
      if(relief)report()
    }else if(e.sourceId==='base'&&!layer){
      return
    }else{
      failed=true
      if(e.sourceId==='base'&&!baseReceived){report();return}
      notify('Kartendaten konnten nicht vollständig geladen werden. Bitte Verbindung und Kartendienst prüfen.',hasTerrainProblem())
    }
  })
  map.on('sourcedata',e=>{
    if(!e.tile)return
    if(e.sourceId==='base'&&layer){baseReceived=true;clearTimeout(baseTimer)}
    if(e.sourceId==='dem'){demReceived=true;demTimedOut=false;clearTimeout(demTimer)}
    if(baseReceived&&(!relief||demReceived))report()
  })
  function updatePoints(){
    map.getSource('places')?.setData({type:'FeatureCollection',features})
  }
  function applyRelief(){
    clearTimeout(demTimer)
    if(relief){
      map.setTerrain({source:'dem',exaggeration:1})
      if(!demReceived)demTimer=setTimeout(()=>{demTimedOut=true;report()},12000)
    }else{
      map.setTerrain(null)
    }
  }
  map.once('style.load',()=>{
    addTrackDirection(map)
    styleReady=true
    updatePoints()
    onReady()
  })
  map.once('load',()=>{
    loaded=true
    applyRelief()
    map.fitBounds(bounds,{...camera,duration:0})
    if(baseReceived&&(!relief||demReceived))report()
  })
  map.addControl(new maplibregl.NavigationControl({visualizePitch:true}),'top-left')
  function marker(label,position,finish){
    const element=document.createElement('span')
    element.textContent=label
    element.className='terrain-marker'+(finish?' finish':'')
    new maplibregl.Marker({element,anchor:finish?'top':'bottom'}).setLngLat(position).addTo(map)
  }
  marker('Start',lines[0][0],false)
  marker('Ziel',lines.at(-1).at(-1),true)
  map.on('click','places',e=>{
    const f=e.features[0]
    new maplibregl.Popup().setLngLat(f.geometry.coordinates).setText(f.properties.name).addTo(map)
  })
  const unbind=bindPosition(map,cursor)
  const resize=new ResizeObserver(()=>map.resize())
  resize.observe(container)
  return {
    setArrows:visible=>showTrackDirection(map,visible),
    setPoints(points=[],sights=[]){
      features=[...singles,...points.map(p=>point([p.longitude,p.latitude],p.name,'#6434ac')),
        ...sights.map(p=>point([p.lon,p.lat],p.name,'#a14309'))]
      if(styleReady)updatePoints()
    },
    change(next){
      layer=next
      failed=false
      baseReceived=!next
      clearTimeout(baseTimer)
      replaceBackground(map,next)
      if(next){
        notify('Hintergrundkarte wird geladen …',hasTerrainProblem())
        baseTimer=setTimeout(report,12000)
      }else report()
    },
    setRelief(enabled){
      relief=enabled
      if(enabled){demFailed=false;demTimedOut=false;demReceived=false}
      if(loaded)applyRelief()
      report()
    },
    focus:p=>map.easeTo({center:[p.lon,p.lat],zoom:Math.max(map.getZoom(),15)}),
    fit:()=>map.fitBounds(bounds,{...camera,duration:450}),
    tilt:delta=>map.easeTo({pitch:Math.max(0,Math.min(75,map.getPitch()+delta))}),
    remove(){
      clearTimeout(baseTimer)
      clearTimeout(demTimer)
      unbind()
      resize.disconnect()
      map.remove()
    }
  }
}
