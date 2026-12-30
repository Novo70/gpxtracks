export function preset(settings,item){
  return settings?.basemap_presets?.find(p=>p.source.url===item.url)
}

export function tileUrl(layer){
  const param=layer?.preset?.key_param
  if(!param||layer.url!==layer.preset.source.url)return layer?.url
  return layer.url+'?'+encodeURIComponent(param)+'='+encodeURIComponent(layer.key)
}

export function sources(s){
  return s?.basemaps?JSON.parse(s.basemaps):[]
}

export function selection(settings,id){
  const options=settings?.tiles_enabled==='1'?sources(settings).filter(p=>p.enabled).map(p=>({...p,preset:preset(settings,p)})):[]
  const active=id==='off'?null:options.find(p=>p.id===id)||options[0]
  return {options,active,url:tileUrl(active)}
}

// All configured XYZ sources can use a separate elevation model. A future
// preset can explicitly opt out. Custom servers must permit WebGL tile loads.
export function terrainSelection(maps){
  const options=maps.options.filter(p=>p.preset?.terrain!==false)
  const active=maps.active===null?null:options.find(p=>p.id===maps.active?.id)||options[0]
  const dem=options.find(p=>p.preset?.dem==='maptiler'&&p.key)
  return {options,active,dem}
}
