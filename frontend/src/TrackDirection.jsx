import React,{useEffect} from 'react'
import L from 'leaflet'
import {Marker,useMap} from './MapLayers'
import './trackDirection.css'

const start=L.divIcon({className:'te-endpoint te-start',iconSize:[40,18],iconAnchor:[20,26],html:'Start'})
const finish=L.divIcon({className:'te-endpoint te-finish',iconSize:[40,18],iconAnchor:[20,-8],html:'Ziel'})

// Clip before sampling. Even a very long jump at high zoom then costs only
// as many arrows as fit in the viewport. Never draw across a segment break.
function directions(map,lines,group){
  group.clearLayers()
  const bounds=L.bounds([0,0],map.getSize())
  const occupied=new Set()
  for(const line of lines){
    let previous=map.latLngToContainerPoint(line[0]),next=42
    for(let i=1;i<line.length;i++){
      const point=map.latLngToContainerPoint(line[i])
      const visible=L.LineUtil.clipSegment(previous,point,bounds)
      previous=point
      if(!visible){next=42;continue}
      const [from,to]=visible, length=from.distanceTo(to)
      if(!length)continue
      const delta=to.subtract(from)
      for(;next<length;next+=112){
        const p=from.add(delta.multiplyBy(next/length))
        const cell=Math.floor(p.x/45)+':'+Math.floor(p.y/45)
        if(occupied.has(cell))continue
        occupied.add(cell)
        const angle=Math.atan2(delta.y,delta.x)
        const icon=L.divIcon({className:'te-direction',iconSize:[16,16],
          html:'<i style="transform:rotate('+angle+'rad)"></i>'})
        L.marker(map.containerPointToLatLng(p),{icon,interactive:false,keyboard:false,zIndexOffset:-1000}).addTo(group)
      }
      next-=length
    }
  }
}

export default function TrackDirection({lines,arrows=true}){
  const map=useMap()
  useEffect(()=>{
    if(!arrows)return
    const group=L.layerGroup().addTo(map)
    const draw=()=>directions(map,lines,group)
    draw()
    map.on('moveend resize',draw)
    return ()=>{map.off('moveend resize',draw);group.remove()}
  },[map,lines,arrows])
  return <>
    <Marker position={lines[0][0]} icon={start} interactive={false} keyboard={false}/>
    <Marker position={lines.at(-1).at(-1)} icon={finish} interactive={false} keyboard={false}/>
  </>
}
