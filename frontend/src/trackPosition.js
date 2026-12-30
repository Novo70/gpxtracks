import {distance} from './points.js'

// Distances accumulate inside segments only. An equal kilometre at a break
// belongs to two distinct positions; keep the segment for reverse lookup.
export function indexTrack(segments){
  let km=0
  return segments.map((segment,s)=>segment.map(([lat,lon],i)=>{
    if(i)km+=distance({lat,lon},{lat:segment[i-1][0],lon:segment[i-1][1]})
    return {lat,lon,s,i,km}
  }))
}
function upper(items,k,read){
  let l=0,r=items.length
  while(l<r){
    const m=(l+r)>>1
    if(read(items[m])<=k)l=m+1
    else r=m
  }
  return l
}
function between(a,b,t){
  return {s:a.s,i:t<.5?a.i:b.i,km:a.km+(b.km-a.km)*t,
    center:[a.lat+(b.lat-a.lat)*t,a.lon+(b.lon-a.lon)*t]}
}
export function atDistance(lines,k){
  const line=lines.find(l=>l.length&&l.at(-1).km>=k)||lines.at(-1)
  if(!line?.length)return null
  const i=upper(line,k,p=>p.km)
  const a=line[Math.max(0,i-1)],b=line[Math.min(i,line.length-1)]
  return between(a,b,b.km===a.km?0:(k-a.km)/(b.km-a.km))
}
export function heightAt(profile,pos){
  if(!profile?.runs)return null
  const {km,s}=pos
  const runs=(profile.enabled?profile:profile.comparison).runs
  const run=runs.find((r,i)=>(!profile.run_segments||profile.run_segments[i]===s)&&
    r[0][0]<=km+1e-7&&r.at(-1)[0]>=km-1e-7)
  if(!run)return null
  const i=upper(run,km,p=>p[0])
  if(!i)return run[0][1]
  if(i===run.length)return run.at(-1)[1]
  const [x,y]=run[i-1],[u,v]=run[i]
  return y+(v-y)*(km-x)/(u-x)
}
export function nearest(lines,mouse,previous){
  let best=null,score=Infinity
  for(const line of lines)for(let i=0;i<line.length;i++){
    const a=line[i],b=line[i+1]||a
    const dx=b.x-a.x,dy=b.y-a.y
    const t=Math.max(0,Math.min(1,((mouse.x-a.x)*dx+(mouse.y-a.y)*dy)/(dx*dx+dy*dy||1)))
    const d=Math.hypot(a.x+dx*t-mouse.x,a.y+dy*t-mouse.y)
    if(d>12)continue
    const p=between(a,b,t)
    const cost=d+(previous?Math.min(2,Math.abs(p.km-previous.km)*8):0)
    if(cost<score){score=cost;best=p}
  }
  return best
}

export function positionStore(segments){
  const lines=indexTrack(segments),listeners=new Set()
  let state={pos:null,fixed:false},zoomTo
  function update(pos,fixed=false){
    state={pos,fixed:!!pos&&fixed}
    listeners.forEach(f=>f())
  }
  return {
    lines,subscribe:f=>{listeners.add(f);return ()=>listeners.delete(f)},read:()=>state,
    attach:fn=>{zoomTo=fn},clear:()=>update(null),
    show(pos,fix=false){if(fix||!state.fixed)update(pos,fix)},
    profile(k,fix,zoom){
      const p=atDistance(lines,k)
      this.show(p,fix)
      if(p&&zoom)zoomTo?.(p.center)
    }
  }
}
