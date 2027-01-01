export const qualityLabels={
  outlier:'GPS-Ausreißer',distance:'Großer Punktabstand',pause:'Zeitlücke',
  speed:'Hohe Geschwindigkeit',change:'Geschwindigkeitswechsel',duration:'Lange Aufzeichnung'
}

export const durationOptions=[6,8,12,16,24]
export const hoursFor=filter=>Number(filter?.split(':')[1])||12
// Apply the current activity at display time, also after bulk metadata edits.
export function findings(track,filter){
  const quality=track.height_check?.quality
  if(!quality||track.height_check.failed)return []
  const limit=track.max_speed
  const result=[]
  for(const kind of Object.keys(qualityLabels)){
    const item=quality[kind]
    if(!item)continue
    if(kind==='change'){
      if(limit==null)continue
      const first=item.candidates.find(candidate=>candidate.value>limit)
      if(first)result.push({...first,kind,reviewed:item.reviewed})
      continue
    }
    if(kind==='duration'&&item.value<=hoursFor(filter)*3600)continue
    if(kind==='speed'&&(limit==null||item.value<=limit))continue
    result.push({...item,kind})
  }
  return result
}

export function measurement({kind,value}){
  if(kind==='speed'||kind==='change')return value.toLocaleString('de-DE',{maximumFractionDigits:1})+' km/h'
  if(kind==='distance'||kind==='outlier')return Math.round(value)+' m'
  if(kind==='duration')return Math.floor(value/3600)+' h '+Math.floor(value%3600/60)+' min'
  return Math.floor(value/60)+' min '+Math.floor(value%60)+' s'
}

// Distance findings store the end of the edge. The gap tool starts at its first point.
export function editorPosition({kind,segment,point},segments){
  if(!Number.isInteger(segment)||!Number.isInteger(point)||!segments[segment]?.[point])return null
  const start=kind==='distance'?point-1:point
  return segments[segment]?.[start]?{segment,point:start}:null
}
