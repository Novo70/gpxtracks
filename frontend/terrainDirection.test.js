import test from 'node:test'
import assert from 'node:assert/strict'
import {validateStyleMin} from '@maplibre/maplibre-gl-style-spec'
import {addTrackDirection,showTrackDirection} from './src/terrainDirection.js'

test('3D-Richtungspfeile verwenden eine einzige gültige Symbolebene entlang des Tracks',t=>{
  const drawing={scale(){},beginPath(){},moveTo(){},lineTo(){},closePath(){},stroke(){},fill(){},getImageData(){return {width:40,height:40,data:new Uint8ClampedArray(40*40*4)}}}
  const previous=globalThis.document
  globalThis.document={createElement:()=>({getContext:()=>drawing})}
  t.after(()=>{if(previous===undefined)delete globalThis.document;else globalThis.document=previous})
  let image,layer,before
  const map={
    addImage(id,data,options){image={id,data,options}},
    addLayer(value,next){layer=value;before=next},
    getLayer:id=>layer?.id===id?layer:undefined,
    setLayoutProperty(id,key,value){this.getLayer(id).layout[key]=value}
  }
  showTrackDirection(map,true) // before the style is loaded: harmless
  addTrackDirection(map)
  assert.equal(image.options.pixelRatio,2)
  assert.equal(layer.source,'track')
  assert.equal(layer.layout['icon-image'],image.id)
  assert.equal(layer.layout['symbol-placement'],'line')
  assert.equal(layer.layout['icon-rotation-alignment'],'map')
  assert.equal(layer.layout['icon-pitch-alignment'],'map')
  assert.equal(layer.layout['icon-keep-upright'],false)
  assert.equal(layer.layout['symbol-spacing'],112)
  assert.equal(before,'places')
  assert.deepEqual(validateStyleMin({version:8,sources:{track:{type:'geojson',data:{type:'Feature',properties:{},geometry:{type:'MultiLineString',coordinates:[[[9,51],[10,51]],[[10,52],[9,52]]]}}}},layers:[layer]}),[])
  assert.equal(layer.layout.visibility,'none')
  showTrackDirection(map,true)
  assert.equal(layer.layout.visibility,'visible')
  showTrackDirection(map,false)
  assert.equal(layer.layout.visibility,'none')
})
