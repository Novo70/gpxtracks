export function distance(a,b){
  const rad=Math.PI/180
  const h=Math.sin((a.lat-b.lat)*rad/2)**2+Math.cos(a.lat*rad)*Math.cos(b.lat*rad)*Math.sin((a.lon-b.lon)*rad/2)**2
  return 12742.0176*Math.asin(Math.min(1,Math.sqrt(h)))
}

export function interpolate(segment,a,b){
  const left=segment[a-1],right=segment[b+1]
  if(left?.ele==null||right?.ele==null)throw Error('Auf beiden Seiten muss ein Wert vorhanden sein.')
  const start=left.ele,end=right.ele
  let total=0
  const lengths=segment.slice(a,b+2).map((p,i)=>total+=distance(segment[a+i-1],p))
  return segment.map((p,i)=>{
    if(i<a||i>b)return p
    const ratio=total?lengths[i-a]/total:(i-a+1)/(b-a+2)
    const value=start+(end-start)*ratio
    return {...p,ele:Number(value.toFixed(2))}
  })
}

export function extensionPoint(anchor,lat,lon,height){
  const ele=height==null?null:Number(height.replace(',','.'))
  if(height!=null&&(!height.trim()||!(Math.abs(ele)<=100000)))
    throw Error('Bitte eine Höhe in Metern eingeben.')
  const point={part:anchor.part,ref:null,lat,lon,ele,time:null}
  if(!distance(anchor,point))throw Error('Der neue Punkt liegt auf dem bisherigen Endpunkt.')
  return point
}

// Work from the outer point towards the recording on either end.
export function extension(segment,end){
  const points=end?[...segment].reverse():segment
  const anchor=points.findIndex(p=>p.ref!=null)
  if(anchor<1)return null
  let km=0
  for(let i=1;i<=anchor;i++)km+=distance(points[i-1],points[i])
  return {points,anchor,km}
}

export function estimate(segment,end){
  const extra=extension(segment,end)
  if(!extra||!extra.km)return null
  const {points,anchor,km}=extra
  const base=Date.parse(points[anchor].time)
  if(!Number.isFinite(base))return null
  const samples=[]
  let covered=0,previous=points[anchor]
  for(let i=anchor+1;i<points.length&&covered<.5;i++){
    const p=points[i]
    if(p.ref==null)continue
    const length=distance(previous,p)
    const seconds=(Date.parse(p.time)-Date.parse(previous.time))*(end?-1:1)/1000
    previous=p
    const speed=3600*length/seconds
    const weight=Math.min(length,.5-covered)
    covered+=length
    if(seconds>0&&seconds<=120&&speed>=.5&&speed<=180)samples.push({speed,weight})
  }
  if(samples.length<2)return null
  const sorted=samples.map(v=>v.speed).sort((a,b)=>a-b)
  const median=sorted[Math.floor((sorted.length-1)/2)]
  const valid=samples.filter(v=>v.speed>=median/3&&v.speed<=median*3)
  if(valid.length<2)return null
  const speed=valid.reduce((sum,v)=>sum+v.weight,0)/valid.reduce((sum,v)=>sum+v.weight/v.speed,0)
  const seconds=Math.max(1,Math.round(km*3600/speed))
  return {speed,seconds,stamp:new Date(base+(end?1:-1)*seconds*1000).toISOString()}
}

export function withTime(segment,end,stamp,estimated=false){
  const extra=extension(segment,end)
  if(!extra)throw Error('Kein angrenzender Messpunkt in diesem Segment.')
  const {points,anchor,km}=extra
  const start=Date.parse(stamp),finish=Date.parse(points[anchor].time)
  if(!Number.isFinite(finish)){
    const neighbor=points.slice(anchor).find(p=>Number.isFinite(Date.parse(p.time)))
    const bound=Date.parse(neighbor?.time)
    if(stamp&&(!Number.isFinite(start)||(end?start<=bound:start>=bound)))throw Error('Zeit passt nicht zur Aufzeichnung.')
    const result=points.map((p,i)=>{
      if(i>=anchor)return p
      const copy={...p,time:i===0&&stamp?new Date(start).toISOString():null}
      delete copy.estimated
      return copy
    })
    return end?result.reverse():result
  }
  if(stamp&&(!Number.isFinite(start)||(end?start<=finish:start>=finish)))
    throw Error(end?'Die Zielzeit muss nach dem letzten Messzeitpunkt liegen.':'Die Startzeit muss vor dem ersten Messzeitpunkt liegen.')
  let length=0
  const result=points.map((p,i)=>{
    if(i>=anchor)return p
    if(i)length+=distance(points[i-1],p)
    const t=start+(finish-start)*(km?length/km:i/anchor)
    const copy={...p,time:stamp?new Date(t).toISOString():null}
    if(stamp&&estimated)copy.estimated=true
    else delete copy.estimated
    return copy
  })
  return end?result.reverse():result
}
export function cut(parts,s,a,b,mode){
  const current=parts[s]
  const result=mode==='start'?[current.slice(a),...parts.slice(s+1)]:
    mode==='end'?[...parts.slice(0,s),current.slice(0,b+1)]:
      parts.map((part,i)=>i===s?[...part.slice(0,a),...part.slice(b+1)]:part).filter(part=>part.length)
  if(result.reduce((sum,p)=>sum+p.length,0)<2)throw Error('Mindestens zwei Punkte müssen erhalten bleiben.')
  return result
}

export function sameTrack(left,right){
  return left.length===right.length&&left.every((segment,j)=>{
    const other=right[j]
    return segment===other||(segment.length===other.length&&segment.every((p,i)=>{
      const q=other[i]
      return p===q||(p.part===q.part&&p.ref===q.ref&&p.lat===q.lat&&p.lon===q.lon&&p.ele===q.ele&&p.time===q.time&&p.estimated===q.estimated&&p.terrain===q.terrain)
    }))
  })
}

// Recompute all points drawn in this repair, keeping the two anchors fixed.
export function fillGap(segment,start,last,lat,lon){
  const left=segment[start],right=segment[last+1]
  if(!left||!right||start>last||left.part!==right.part||
     segment.slice(start+1,last+1).some(p=>p.ref!=null))
    throw Error('Bitte zwei benachbarte Punkte im selben Segment wählen.')
  const point={part:left.part,ref:null,lat,lon}
  if(!distance(segment[last],point)||!distance(point,right))
    throw Error('Der neue Punkt liegt auf einem Nachbarpunkt.')
  const path=[...segment.slice(start,last+1),point,right]
  return [...segment.slice(0,start+1),...gapPoints(path),...segment.slice(last+1)]
}

// A measured neighbour on either side anchors the correction along the path.
function fractions(path){
  let length=0
  const offsets=path.map((p,i)=>i?length+=distance(path[i-1],p):0)
  return offsets.map((d,i)=>length?d/length:i/Math.max(1,path.length-1))
}

export function modelHeights(path,model,from,to,ratios=fractions(path)){
  if(model.length!==path.length||!model.every(Number.isFinite))throw Error('Unvollständige Höhenwerte.')
  const start=from>0&&path[0].ele!=null?path[0].ele-model[0]:null
  const end=to<path.length-1&&path.at(-1).ele!=null?path.at(-1).ele-model.at(-1):null
  return path.map((p,i)=>{
    if(i<from||i>to)return p
    const offset=start!=null&&end!=null?start+(end-start)*ratios[i]:start??end??0
    const ele=Number((model[i]+offset).toFixed(2))
    return ele===p.ele?p:{...p,ele,terrain:true}
  })
}

export function gapPoints(path,model=null){
  const left=path[0],right=path.at(-1)
  const ratios=fractions(path)
  const points=model?modelHeights(path,model,1,path.length-2,ratios):path
  const t0=Date.parse(left.time),t1=Date.parse(right.time)
  const heights=left.ele!=null&&right.ele!=null
  return points.slice(1,-1).map((p,i)=>{
    const ratio=ratios[i+1]
    const ele=model?p.ele:heights?Number((left.ele+(right.ele-left.ele)*ratio).toFixed(2)):null
    const time=t1>t0?new Date(Math.round(t0+(t1-t0)*ratio)).toISOString():null
    return {...p,ele,time,...(time?{estimated:true}:{})}
  })
}

// Moving average over the selection. Neighbours outside the selection feed
// the window, but only selected points change. Missing heights stay missing.
export function smooth(segment,a,b,radius=2){
  if(b-a<2)throw Error('Zum Glätten bitte mindestens drei Punkte auswählen.')
  if(!segment.slice(a,b+1).some(p=>p.ele!=null))throw Error('Die Auswahl enthält keine Höhen.')
  return segment.map((p,i)=>{
    if(i<a||i>b||p.ele==null)return p
    const values=segment.slice(Math.max(0,i-radius),i+radius+1).map(q=>q.ele).filter(h=>h!=null)
    return {...p,ele:Number((values.reduce((x,y)=>x+y,0)/values.length).toFixed(2))}
  })
}
