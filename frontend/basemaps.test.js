import test from 'node:test'
import assert from 'node:assert/strict'
import {sources,selection,terrainSelection} from './src/basemaps.js'

const satellite='https://tiles.test/sat'
const presets=[{id:'osm',url:'https://tiles.test/osm'},{id:'topo',url:'https://tiles.test/topo',zoom:17},
  {id:'sat',url:satellite}].map(p=>({...p,enabled:true}))
const settings={basemap_presets:presets.map(source=>({source,key_param:source.id==='sat'?'key':null})),tiles_enabled:'1',basemaps:JSON.stringify([{...presets[0],credit:'Bisherige Quelle'},presets[1]])}
test('Vorhandener Dienst bleibt Standard, ohne Einrichtung keine externe Karte',()=>{
  assert.equal(selection(settings,null).active.credit,'Bisherige Quelle')
  assert.equal(sources(settings).length,2)
  assert.equal(selection({...settings,basemaps:'[]'},null).url,undefined)
  assert.equal(selection({...settings,tiles_enabled:'0'},'topo').url,undefined)
  assert.equal(selection(settings,'off').url,undefined)
  assert.equal(selection(settings,'topo').active.zoom,17)
})
test('Inaktive oder gelöschte Auswahl fällt auf ersten aktiven Dienst zurück',()=>{
  const config={...settings,basemaps:JSON.stringify([{...presets[0],enabled:false},presets[1]])}
  for(const id of ['osm','deleted',null])assert.equal(selection(config,id).url,presets[1].url)
  assert.equal(selection({...settings,basemaps:'[]'},'osm').url,undefined)
})
test('Öffentlicher Schlüssel wird nur an den festen Satellitendienst gesendet',()=>{
  const config={...settings,basemaps:JSON.stringify([presets[0],{...presets[2],key:'demo'}])}
  assert.equal(selection(config,'sat').url,satellite+'?key=demo')
  assert.equal(selection(config,'osm').url,presets[0].url)
})

test('Eigene URL übernimmt keine Berechtigung aus ID oder gespeicherten Feldern',()=>{
  const url='https://other.test/map'
  const fake={...presets[2],url,key:'demo',preset:{key_param:'key',terrain:true}}
  const result=selection({...settings,basemaps:JSON.stringify([fake])},'sat')
  assert.equal(result.url,url)
  assert.equal(result.active.preset,undefined)
})

test('3D übernimmt die aktive Karte einschließlich eigener Dienste oder ausgeschalteter Hintergrundkarte',()=>{
  const own={id:'own',name:'Eigene Karte',url:'https://own.test/{z}/{x}/{y}',enabled:true}
  const items=[...presets,{...own}]
  items[2]={...items[2],key:'demo'}
  const config={...settings,basemap_presets:settings.basemap_presets.map(p=>({...p,terrain:true,...(p.source.id==='sat'?{dem:'maptiler'}:{})})),basemaps:JSON.stringify(items)}
  for(const id of ['osm','topo','sat','own','off']){
    const maps=selection(config,id),terrain=terrainSelection(maps)
    assert.deepEqual(terrain.options,maps.options)
    assert.equal(terrain.active,maps.active)
    assert.equal(terrain.dem.id,'sat')
  }
  assert.equal(terrainSelection(selection({...config,tiles_enabled:'0'},'own')).options.length,0)
  assert.equal(terrainSelection(selection({...config,basemaps:JSON.stringify([own])},'own')).dem,undefined)
  const blocked={...config,basemap_presets:config.basemap_presets.map(p=>({...p,terrain:p.source.id!=='osm'}))}
  assert.equal(terrainSelection(selection(blocked,'osm')).active.id,'topo')
})
