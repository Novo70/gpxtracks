export const satellite='https://api.maptiler.com/tiles/satellite-v2/{z}/{x}/{y}.jpg'
export const presets=[
  {id:'osm',name:'Standardkarte',url:'https://tile.openstreetmap.org/{z}/{x}/{y}.png',credit:'© OpenStreetMap-Mitwirkende',zoom:19},
  {id:'topo',name:'Topografisch',url:'https://a.tile.opentopomap.org/{z}/{x}/{y}.png',credit:'© OpenStreetMap-Mitwirkende, SRTM · © OpenTopoMap (CC-BY-SA)',zoom:17},
  {id:'sat',name:'Satellit',url:satellite,credit:'© MapTiler',zoom:22}
].map(item=>({...item,enabled:true,key:''}))

export function sources(s){
  return s?.basemaps?JSON.parse(s.basemaps):[]
}

export function selection(settings,id){
  const options=settings?.tiles_enabled==='1'?sources(settings).filter(p=>p.enabled):[]
  const active=id==='off'?null:options.find(p=>p.id===id)||options[0]
  return {options,active,url:active?.url===satellite?satellite+'?key='+encodeURIComponent(active.key):active?.url}
}
