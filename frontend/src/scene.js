import maplibregl from 'maplibre-gl'
import 'maplibre-gl/dist/maplibre-gl.css'
import {satellite} from './basemaps.js'

function raster(layer){
  const suffix=layer.url===satellite?'?key='+encodeURIComponent(layer.key):''
  return {type:'raster',tiles:[layer.url+suffix],tileSize:256,maxzoom:layer.zoom}
}

function elevations(key){
  return !key
    ?{type:'raster-dem',tiles:['https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'],encoding:'terrarium',tileSize:256,maxzoom:15}
    :{type:'raster-dem',url:'https://api.maptiler.com/tiles/terrain-rgb-v2/tiles.json?key='+encodeURIComponent(key),encoding:'mapbox'}
}

function point(coordinates,name,color){
  return {type:'Feature',geometry:{type:'Point',coordinates},properties:{name,color}}
}

export function createScene(container,segments,layer,key,notify,onReady=()=>{}){
  const bounds=new maplibregl.LngLatBounds()
  const lines=segments.map(segment=>segment.map(([lat,lon])=>{
    bounds.extend([lon,lat])
    return [lon,lat]
  }))
  const track={type:'Feature',properties:{},geometry:{type:'MultiLineString',coordinates:lines.filter(line=>line.length>1)}}
  const singles=lines.filter(line=>line.length===1).map(line=>point(line[0],'Trackpunkt','#075da8'))
  const camera={padding:48,maxZoom:16,pitch:55,bearing:-15}
  const map=new maplibregl.Map({
    container,attributionControl:false,pixelRatio:Math.min(devicePixelRatio,1.5),
    bounds,fitBoundsOptions:{...camera,pitch:0},pitch:0,bearing:-15,maxPitch:75,maxZoom:19,
    style:{
      version:8,
      sources:{
        base:raster(layer),dem:elevations(key),track:{type:'geojson',data:track},
        places:{type:'geojson',data:{type:'FeatureCollection',features:singles}}
      },
      layers:[
        {id:'background',type:'background',paint:{'background-color':'#e5eaf0'}},
        {id:'image',type:'raster',source:'base'},
        {id:'outline',type:'line',source:'track',paint:{'line-color':'white','line-width':7}},
        {id:'line',type:'line',source:'track',paint:{'line-color':'#075da8','line-width':4}},
        {id:'places',type:'circle',source:'places',paint:{'circle-radius':6,'circle-color':['get','color'],'circle-stroke-width':2,'circle-stroke-color':'white'}}
      ]
    }
  })
  let failed=false,styleReady=false,loaded=false,relief=true
  let features=singles
  let baseReceived=false,demReceived=false,demFailed=false,demTimedOut=false,demTimer
  const hasTerrainProblem=()=>relief&&(demFailed||demTimedOut)
  const report=()=>notify(hasTerrainProblem()?'Höhendaten fehlen oder konnten nicht vollständig geladen werden. Gelände kann vorübergehend ausgeschaltet werden.':
    !baseReceived?'Hintergrundkarte nicht verfügbar. Bitte Kartendienst prüfen.':
    failed?'Kartendaten konnten nicht vollständig geladen werden.':'',hasTerrainProblem())
  let switchTimer
  const baseTimer=setTimeout(report,12000)
  map.on('error',e=>{
    if(e.sourceId==='dem'){
      demFailed=true
      if(relief)report()
    }else{
      failed=true
      notify('Kartendaten konnten nicht vollständig geladen werden. Bitte Verbindung und Kartendienst prüfen.',hasTerrainProblem())
    }
  })
  map.on('sourcedata',e=>{
    if(!e.tile)return
    if(e.sourceId==='base'){baseReceived=true;clearTimeout(baseTimer);clearTimeout(switchTimer)}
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
  map.addControl(new maplibregl.NavigationControl({visualizePitch:true}))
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
  const resize=new ResizeObserver(()=>map.resize())
  resize.observe(container)
  return {
    setPoints(points=[],sights=[]){
      features=[...singles,...points.map(p=>point([p.longitude,p.latitude],p.name,'#6434ac')),
        ...sights.map(p=>point([p.lon,p.lat],p.name,'#a14309'))]
      if(styleReady)updatePoints()
    },
    change(next){
      failed=false
      baseReceived=false
      notify('Hintergrundkarte wird geladen …')
      map.removeLayer('image')
      map.removeSource('base')
      map.addSource('base',raster(next))
      map.addLayer({id:'image',type:'raster',source:'base'},'outline')
      clearTimeout(switchTimer)
      switchTimer=setTimeout(report,12000)
    },
    setRelief(enabled){
      relief=enabled
      if(enabled){demFailed=false;demTimedOut=false;demReceived=false}
      if(loaded)applyRelief()
      report()
    },
    fit:()=>map.fitBounds(bounds,{...camera,duration:450}),
    tilt:delta=>map.easeTo({pitch:Math.max(0,Math.min(75,map.getPitch()+delta))}),
    remove(){
      clearTimeout(baseTimer)
      clearTimeout(demTimer)
      clearTimeout(switchTimer)
      resize.disconnect()
      map.remove()
    }
  }
}
