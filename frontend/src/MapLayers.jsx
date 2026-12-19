import React,{createContext,useContext,useLayoutEffect,useRef,useState} from 'react'
import {createPortal} from 'react-dom'
import L from 'leaflet'

const MapContext=createContext(null)
const Feature=createContext(null)
export const useMap=()=>useContext(MapContext)

function useEvents(target,handlers){
  useLayoutEffect(()=>{
    if(!handlers)return
    target.on(handlers)
    return ()=>{target.off(handlers)}
  },[target,handlers])
}

export function useMapEvents(handlers){
  const map=useMap()
  useEvents(map,handlers)
  return map
}

export function MapContainer({children,className,bounds,boundsOptions,...options}){
  const node=useRef(null)
  const [map,setMap]=useState(null)
  // Fit once. Subsequent camera changes belong to the view or editor.
  useLayoutEffect(()=>{
    const instance=L.map(node.current,options)
    if(bounds)instance.fitBounds(bounds,boundsOptions)
    setMap(instance)
    return ()=>{instance.remove()}
  },[])
  return <div ref={node} className={className}>
    {map&&<MapContext.Provider value={map}>{children}</MapContext.Provider>}
  </div>
}

function useLayer(create,handlers){
  const map=useMap()
  const [layer]=useState(create)
  useLayoutEffect(()=>{
    layer.addTo(map)
    return ()=>{map.removeLayer(layer)}
  },[map,layer])
  useEvents(layer,handlers)
  return layer
}

export function TileLayer({url,...options}){
  useLayer(()=>L.tileLayer(url,options))
  return null
}

export function Marker({position,eventHandlers,...options}){
  const marker=useLayer(()=>L.marker(position,options),eventHandlers)
  // Do not snap a dragged marker back on a preview render.
  const [lat,lon]=position
  useLayoutEffect(()=>{marker.setLatLng([lat,lon])},[marker,lat,lon])
  return null
}

function pathComponent(factory){
  return function Path({positions,center,radius,pathOptions,eventHandlers,children,front=false,...options}){
    const layer=useLayer(()=>factory(positions??center,{...options,...pathOptions,radius}),eventHandlers)
    useLayoutEffect(()=>{
      if(positions)layer.setLatLngs(positions)
      else layer.setLatLng(center)
    },[layer,positions,center])
    useLayoutEffect(()=>{if(radius!=null)layer.setRadius(radius)},[layer,radius])
    useLayoutEffect(()=>{if(pathOptions)layer.setStyle(pathOptions)},[layer,pathOptions])
    useLayoutEffect(()=>{if(front)layer.bringToFront()},[layer,front])
    return children?<Feature.Provider value={layer}>{children}</Feature.Provider>:null
  }
}

export const Polyline=pathComponent(L.polyline)
export const CircleMarker=pathComponent(L.circleMarker)
export const Circle=pathComponent(L.circle)

// Leaflet accepts strings as HTML. Render user and OSM labels as React text instead.
function Label({popup,sticky,children}){
  const layer=useContext(Feature)
  const [host]=useState(()=>document.createElement('span'))
  useLayoutEffect(()=>{
    if(popup)layer.bindPopup(host)
    else layer.bindTooltip(host,{sticky})
    return ()=>{if(popup)layer.unbindPopup();else layer.unbindTooltip()}
  },[layer,host,popup,sticky])
  return createPortal(children,host)
}

export const Popup=props=><Label {...props} popup/>
export const Tooltip=props=><Label {...props}/>
