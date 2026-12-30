import test from 'node:test'
import assert from 'node:assert/strict'
import {rasterBackground,replaceBackground} from './src/terrainBase.js'

test('Wechsel zwischen Standardkarte, eigener Karte und ohne Hintergrund lässt Gelände und Track unverändert',()=>{
  const osm={url:'https://tile.openstreetmap.org/{z}/{x}/{y}.png',zoom:19}
  const custom={url:'https://own.test/{z}/{x}/{y}.png',zoom:17}
  const dem={type:'raster-dem'},track={type:'geojson'}
  const sources={dem,track},layers={outline:{source:'track'}}
  const map={
    getLayer:id=>layers[id],getSource:id=>sources[id],
    removeLayer:id=>{delete layers[id]},removeSource:id=>{delete sources[id]},
    addSource:(id,value)=>{sources[id]=value},
    addLayer:(value,before)=>{assert.equal(before,'outline');layers[value.id]=value}
  }
  for(const layer of [osm,custom,null,osm]){
    replaceBackground(map,layer)
    assert.equal(sources.dem,dem)
    assert.equal(sources.track,track)
    assert.deepEqual(sources.base,layer?rasterBackground(layer):undefined)
    assert.equal(!!layers.image,!!layer)
  }
  assert.equal(rasterBackground(null),null)
  assert.equal(rasterBackground(custom).maxzoom,17)
})
