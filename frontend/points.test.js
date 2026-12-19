import test from 'node:test'
import assert from 'node:assert/strict'
import {fillGap,estimate,cut,interpolate,withTime,sameTrack} from './src/points.js'

const part=[0,1,3].map((lon,i)=>({lat:0,lon,ele:[0,null,90][i],ref:i===2?0:null,time:i===2?'2025-01-01T10:03:00Z':null}))
test('Höhen nach Wegstrecke interpolieren, ohne die Vorlage anzutasten',()=>{
  assert.equal(interpolate(part,1,1)[1].ele,30)
  assert.equal(part[1].ele,null)
  assert.throws(()=>interpolate(part,0,1))
})
test('Zeiten nur bei vorgegebener Startzeit ergänzen',()=>{
  assert.equal(withTime(part,false,'2025-01-01T10:00:00Z')[1].time,'2025-01-01T10:01:00.000Z')
  assert.throws(()=>withTime(part,false,'2025-01-01T11:00:00Z'))
  assert.equal(part[0].time,null)
})
test('Kürzen lässt Segmentgrenzen intakt',()=>{
  assert.deepEqual(cut([part,part],1,1,1,'start'),[part.slice(1)])
  assert.deepEqual(cut([part,part],0,1,1,'end'),[part.slice(0,2)])
  assert.deepEqual(cut([part,part],0,0,2,'delete'),[part])
  assert.deepEqual(cut([part],0,1,1,'delete'),[[part[0],part[2]]])
  assert.throws(()=>cut([part],0,1,2,'delete'))
})
test('Zurückgesetzte Werte hinterlassen keine offenen Änderungen',()=>{
  const changed=interpolate(part,1,1)
  assert.equal(sameTrack([changed],[part]),false)
  assert.equal(sameTrack([changed],[part,part]),false)
  assert.equal(sameTrack([changed],[changed.map(p=>({...p}))]),true)
})
const sample=[0,1,2,3,4,5].map(i=>({lat:0,lon:i*.001,ref:i===0||i===5?null:i,time:i===0||i===5?null:new Date(Date.UTC(2026,0,1,10,i)).toISOString()}))
test('Schätzungen an beiden Enden werden erst bei Übernahme gesetzt',()=>{
  const start=estimate(sample,false),end=estimate(sample,true)
  assert.equal(start.seconds,60)
  assert.equal(end.stamp,'2026-01-01T10:05:00.000Z')
  const result=withTime(withTime(sample,false,start.stamp,true),true,end.stamp,true)
  assert.equal(result[0].estimated,true)
  assert.equal(result.at(-1).estimated,true)
  assert.deepEqual(result.slice(1,-1),sample.slice(1,-1))
  assert.equal(sample[0].time,null)
  assert.equal(withTime(result,true,null).at(-1).time,null)
  assert.throws(()=>withTime(sample,true,start.stamp))
})
test('Pausen auslassen und bei zu wenig Daten keine Schätzung liefern',()=>{
  const paused=sample.map((p,i)=>i===4?{...p,time:'2026-01-01T11:00:00Z'}:p)
  assert.equal(estimate(paused,false).seconds,60)
  assert.equal(estimate(sample.slice(0,3),false),null)
  const missing=sample.map((p,i)=>i===1?{...p,time:null}:p)
  assert.equal(estimate(missing,false),null)
  const manual=withTime(missing,false,'2026-01-01T09:00:00Z')
  assert.equal(manual[0].time,'2026-01-01T09:00:00.000Z')
  assert.equal(manual[1].time,null)
})
test('Neue Zielpunkte nach Entfernung mit Zeiten versehen',()=>{
  const extra={...sample.at(-1),lon:.007}
  const result=withTime([...sample,extra],true,'2026-01-01T10:07:00Z')
  assert.equal(result.at(-2).time,'2026-01-01T10:05:00.000Z')
  assert.equal(result.at(-1).time,'2026-01-01T10:07:00.000Z')
})

const edges=[
  {part:0,ref:2,lat:0,lon:0,time:'2025-01-01T23:59:00Z',ele:50},
  {part:0,ref:3,lat:0,lon:2,time:'2025-01-02T00:03:00Z',ele:90}
]
test('Lückenreparatur berechnet nach jedem Klick alle Zwischenwerte neu',()=>{
  const first=fillGap(edges,0,0,0,1)
  assert.equal(first[1].ele,70)
  const next=fillGap(first,0,1,1,1)
  assert.equal(next[0],edges[0])
  assert.equal(next.at(-1),edges[1])
  assert.equal(next[1].ele,61.72)
  assert.equal(next[2].ele,73.43)
  assert.equal(next[1].time,'2025-01-02T00:00:10.295Z')
  assert.equal(next[2].time,'2025-01-02T00:01:20.590Z')
  assert.ok(next.slice(1,-1).every(p=>p.ref===null&&p.estimated))
  assert.equal(first[1].ele,70)
})
test('Fehlende Höhen und ungültige Zeiten unabhängig behandeln',()=>{
  const noTime=fillGap([edges[0],{...edges[1],time:edges[0].time}],0,0,0,1)
  assert.equal(noTime[1].time,null)
  assert.equal(noTime[1].ele,70)
  const noHeight=fillGap([{...edges[0],ele:null},edges[1]],0,0,0,1)
  assert.equal(noHeight[1].time,'2025-01-02T00:01:00.000Z')
  assert.equal(noHeight[1].ele,null)
})
test('Keine Segmentgrenze, Messpunkte oder identische Nachbarposition überschreiben',()=>{
  assert.throws(()=>fillGap(edges,1,1,0,1))
  assert.throws(()=>fillGap([edges[0],{...edges[1],part:1}],0,0,0,1))
  assert.throws(()=>fillGap(edges,0,0,0,2))
  assert.throws(()=>fillGap([...edges,edges[1]],0,1,0,1))
})
