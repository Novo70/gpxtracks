import test from 'node:test'
import assert from 'node:assert/strict'
import {sources,selection,presets,satellite} from './src/basemaps.js'

const settings={tiles_enabled:'1',basemaps:JSON.stringify([{...presets[0],credit:'Bisherige Quelle'},presets[1]])}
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
