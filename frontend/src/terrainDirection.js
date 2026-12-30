// One reusable image, placed by MapLibre along the existing track geometry.
// The shape and colours match the blue, white-bordered Leaflet arrows.
const id='track-direction'
export function addTrackDirection(map){
  const canvas=document.createElement('canvas')
  canvas.width=canvas.height=40
  const ctx=canvas.getContext('2d')
  ctx.scale(2,2)
  ctx.beginPath()
  ctx.moveTo(3,2)
  ctx.lineTo(18,10)
  ctx.lineTo(3,18)
  ctx.lineTo(7,10)
  ctx.closePath()
  ctx.lineJoin='round'
  ctx.strokeStyle='white'
  ctx.lineWidth=2
  ctx.stroke()
  ctx.fillStyle='#075cae'
  ctx.fill()
  map.addImage(id,ctx.getImageData(0,0,40,40),{pixelRatio:2})
  map.addLayer({
    id,type:'symbol',source:'track',
    layout:{
      visibility:'none',
      'symbol-placement':'line',
      'symbol-spacing':112,
      'icon-image':id,
      'icon-rotation-alignment':'map',
      'icon-pitch-alignment':'map',
      // Never flip a direction arrow on westbound tracks.
      'icon-keep-upright':false,
      'icon-padding':12
    }
  },'places')
}

export function showTrackDirection(map,visible){
  if(map.getLayer(id))map.setLayoutProperty(id,'visibility',visible?'visible':'none')
}
