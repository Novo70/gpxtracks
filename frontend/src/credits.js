export const osmUrl='https://www.openstreetmap.org/copyright'
export const osmLabel='© OpenStreetMap-Mitwirkende'
const link='<a href="'+osmUrl+'">'+osmLabel+'</a>'
const osmNotice=/(?:©\s*)?OpenStreetMap(?:[- ]Mitwirkende| contributors)(?:\s*[-–·|,]?\s*(?:https?:\/\/)?(?:www\.)?openstreetmap\.org\/copyright\/?)?/i

export function credits(settings,active){
  if(!settings)return {map:''}
  const tiles=settings.tiles_enabled==='1'&&active?.url
  const source=tiles?active.credit.trim():''
  // Leaflet renders HTML. Only the fixed attribution link may contain markup.
  const safe=source.replaceAll('&','&amp;').replaceAll('<','&lt;').replaceAll('>','&gt;')
    .replace('© OpenTopoMap (CC-BY-SA)','<a href="https://opentopomap.org/about">© OpenTopoMap (CC-BY-SA)</a>')
  const data=!!(settings.osm_mode!=='online'||settings.geocoder||settings.reverse||settings.overpass)
  const osmTiles=tiles&&/^https:\/\/(?:[a-z]\.|\{s\}\.)?tile\.openstreetmap\.org\//i.test(tiles)
  if(osmNotice.test(safe))return {map:safe.replace(osmNotice,link)}
  if(/^(?:©\s*)?OpenStreetMap$/i.test(safe))return {map:link}
  return {map:[safe,(data||osmTiles)&&link].filter(Boolean).join(' · ')}
}
