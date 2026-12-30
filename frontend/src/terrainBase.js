import {tileUrl} from './basemaps.js'

export function rasterBackground(layer){
  return layer?{type:'raster',tiles:[tileUrl(layer)],tileSize:256,maxzoom:layer.zoom}:null
}
export const backgroundLayer={id:'image',type:'raster',source:'base'}

// Replace only the imagery. The elevation source, track, positions and
// camera remain intact, also when the user turns the background off.
export function replaceBackground(map,layer){
  if(map.getLayer('image'))map.removeLayer('image')
  if(map.getSource('base'))map.removeSource('base')
  if(layer){
    map.addSource('base',rasterBackground(layer))
    map.addLayer(backgroundLayer,'outline')
  }
}
