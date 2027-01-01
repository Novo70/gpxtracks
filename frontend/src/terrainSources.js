export const terrainTiles='https://s3.amazonaws.com/elevation-tiles-prod/terrarium/{z}/{x}/{y}.png'

export function elevations(key){
  return !key
    ?{type:'raster-dem',tiles:[terrainTiles],encoding:'terrarium',tileSize:256,maxzoom:15}
    :{type:'raster-dem',url:'https://api.maptiler.com/tiles/terrain-rgb-v2/tiles.json?key='+encodeURIComponent(key),encoding:'mapbox'}
}
