const same=(a,b)=>a.trim().toLowerCase()===b.trim().toLowerCase()
export const tags=value=>(value||'').split(/[,;]/).map(x=>x.trim()).filter(Boolean)
export const names=['Trackart','Schwierigkeit','Verkehrsmittel','Tags']
const fields=['Trackname',...names,'Wetter']

export const hasFindings=c=>!!(c&&!c.failed&&(c.warnings||c.spikes||c.missing))

export const heightFilterActive=f=>Boolean(f.height||f.unreviewed)

export function matches(t,f,gain){
  if((f.gainMin||f.gainMax)&&(gain==null||f.gainMin&&gain<+f.gainMin||f.gainMax&&gain>+f.gainMax))return false
  const check=t.height_check
  if(heightFilterActive(f)){
    if(!hasFindings(check)||f.unreviewed&&check.reviewed)return false
    if(f.height&&f.height!=='all'&&!check[f.height])return false
  }
  const day=t.start?.slice(0,10)
  if(f.from && (!day || day<f.from) || f.to && (!day || day>f.to))return false
  if(f.min && t.km<Number(f.min) || f.max && t.km>Number(f.max))return false
  if(f.missing && !fields.some(k=>!t.meta[k]?.trim()))return false
  return names.every(k=>!f[k] || (k==='Tags'
    ? tags(t.meta.Tags).some(tag=>same(tag,f.Tags))
    : same(t.meta[k]||'',f[k])))
}

export function duration(t){
  const ms=Date.parse(t.finish)-Date.parse(t.start)
  return ms>=0?Math.round(ms/60000):null
}
export function timeLabel(minutes){
  return minutes==null?'–':Math.floor(minutes/60)+':'+String(minutes%60).padStart(2,'0')+' h'
}
export function sortTracks(rows,by,gains){
  const value={recent:t=>Date.parse(t.start),old:t=>Date.parse(t.start),km:t=>t.km,
    duration,distance:t=>t.distance_km,gain:t=>gains[t.id]}[by]
  return [...rows].sort((a,b)=>{
    if(by==='name')return (a.meta.Trackname||a.title).localeCompare(b.meta.Trackname||b.title,'de',{numeric:true})
    const x=value(a),y=value(b)
    if(!Number.isFinite(x)||!Number.isFinite(y))return Number.isFinite(y)-Number.isFinite(x)
    return by==='old'||by==='distance'?x-y:y-x
  })
}

export function invalidRange(f){
  if(f.from&&f.to&&f.from>f.to)return true
  return [['min','max'],['gainMin','gainMax']].some(([lo,hi])=>
    +f[lo]<0||+f[hi]<0||Boolean(f[lo]&&f[hi]&&+f[lo]>+f[hi]))
}

export function searchParams(query,center,radius){
  const params=new URLSearchParams()
  if(query.trim())params.set('q',query.trim())
  if(center){
    params.set('lat',center[0])
    params.set('lon',center[1])
    params.set('radius',radius)
  }
  return params.toString()
}
