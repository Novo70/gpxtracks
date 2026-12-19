export const osmUrl='https://www.openstreetmap.org/copyright'
export const osmLabel='© OpenStreetMap-Mitwirkende'
const link='<a href="'+osmUrl+'">'+osmLabel+'</a>'
const osmNotice=/(?:©\s*)?OpenStreetMap(?:[- ]Mitwirkende| contributors)(?:\s*[-–·|,]?\s*(?:https?:\/\/)?(?:www\.)?openstreetmap\.org\/copyright\/?)?/i

export function credits(settings){
  if(!settings)return {map:'',list:false}
  const tiles=settings.tiles_enabled==='1'&&settings.tiles
  const source=tiles?settings.attribution.trim():''
  // Leaflet renders HTML. Only the fixed attribution link may contain markup.
  const safe=source.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
  const data=!!(settings.osm_mode!=='online'||settings.geocoder||settings.reverse||settings.overpass)
  const osmTiles=tiles&&/^https:\/\/(?:[a-z]\.|\{s\}\.)?tile\.openstreetmap\.org\//i.test(tiles)
  if(osmNotice.test(safe))return {map:safe.replace(osmNotice,link),list:data}
  if(/^(?:©\s*)?OpenStreetMap$/i.test(safe))return {map:link,list:data}
  return {map:[safe,(data||osmTiles)&&link].filter(Boolean).join(' · '),list:data}
}
