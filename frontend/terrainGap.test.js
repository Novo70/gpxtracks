import test from 'node:test'
import assert from 'node:assert/strict'
import {terrainGap,terrainReader,terrainRange,terrainExtension} from './src/terrainGap.js'
import {distance,fillGap,extensionPoint} from './src/points.js'

const left={ref:0,part:0,lat:0,lon:0,ele:320,time:'2026-01-01T10:00:00Z'}
const right={...left,ref:1,lon:.001,ele:380,time:'2026-01-01T10:02:00Z'}
const signal=new AbortController().signal

test('Gelände folgt der gezeichneten Strecke mit gleitendem Randabgleich und Zeitverteilung',async()=>{
  const path=fillGap([left,right],0,0,.0001,.0005)
  const {segment,last}=await terrainGap(path,0,1,async points=>{
    assert.equal(points.length,7)
    return [305,320,350,400,390,380,370]
  },signal)
  assert.equal(last,5)
  assert.equal(segment[0],left)
  assert.equal(segment.at(-1),right)
  assert.equal(segment[3].ele,412.5)
  assert.equal(segment[3].time,'2026-01-01T10:01:00.000Z')
  assert.equal(segment[3].lat,.0001)
  assert.ok(segment.slice(1,-1).every(p=>p.estimated&&p.terrain&&p.ref===null))
  for(let i=1;i<segment.length;i++)assert.ok(distance(segment[i-1],segment[i])<=.025001)
  assert.equal(path[1].ele,350)
})

test('Eine Randhöhe ist ein fester Bezug, ohne Randhöhen gilt das Modell',async()=>{
  for(const [a,b,expected] of [[320,null,335],[null,380,330],[null,null,320]]){
    const path=[{...left,ele:a,time:null},{...right,ele:b}]
    const {segment}=await terrainGap(path,0,0,async()=>[305,320,330,340,350,370],signal)
    assert.equal(segment[1].ele,expected)
    assert.equal(segment[1].time,null)
    assert.equal(segment[0].ele,a)
    assert.equal(segment.at(-1).ele,b)
  }
})

test('Unvollständige Höhen oder abgebrochener Abruf lassen den linearen Entwurf unverändert',async()=>{
  const path=fillGap([left,right],0,0,.0001,.0005)
  const before=structuredClone(path)
  for(const read of [async()=>[1,2],async()=>{throw Error('offline')},async p=>p.map(()=>NaN)]){
    await assert.rejects(terrainGap(path,0,1,read,signal))
    assert.deepEqual(path,before)
  }
  await assert.rejects(terrainGap([left,right,right],0,1,async()=>[],signal),/Ungültige/)
})

test('Terrarium dekodiert Höhen über vier Kacheln und verwendet geladene Kacheln erneut',async()=>{
  const calls=[]
  const read=terrainReader(async key=>{
    calls.push(key)
    const pixels=new Uint8ClampedArray(256*256*4)
    for(let i=0;i<pixels.length;i+=4)pixels.set([128,10*calls.length,128,255],i)
    return pixels
  })
  assert.deepEqual(await read([left,left],signal),[25.5,25.5])
  assert.deepEqual(await read([left],signal),[25.5])
  assert.equal(calls.length,4)
  await assert.rejects(read([{lat:90,lon:0}],signal))
})

test('Datumsgrenze wird auf dem kurzen Weg überquert',async()=>{
  const path=[{...left,lon:179.9995},{...right,lon:-179.9995}]
  const {segment}=await terrainGap(path,0,0,async points=>points.map(()=>100),signal)
  assert.ok(segment.every(p=>Math.abs(p.lon)>179.99))
})

test('Abbruch und fehlende Pixel liefern keine Teilwerte',async()=>{
  const read=terrainReader(async()=>new Uint8ClampedArray(256*256*4))
  await assert.rejects(read([left],signal),/Fehlende Höhenwerte/)
  const controller=new AbortController()
  controller.abort()
  await assert.rejects(read([left],controller.signal),{name:'AbortError'})
})

test('Bereich korrigiert nur ausgewählte Höhen, auch nach linearer Reparatur',async()=>{
  const path=fillGap([left,right],0,0,0,.00025)
  const updated=await terrainRange(path,1,1,async()=>[300,350,370],signal)
  assert.deepEqual(updated,[left,{...path[1],ele:367.5,terrain:true},right])
  assert.equal(path[1].ele,335)
  assert.equal(updated[0],left)
  assert.equal(updated[2],right)
})

test('Am Segmentrand zählt nur die äußere Randhöhe, im ganzen Segment keine',async()=>{
  const path=[left,right]
  const read=async()=>[300,370]
  assert.deepEqual((await terrainRange(path,0,0,read,signal)).map(p=>p.ele),[310,380])
  assert.deepEqual((await terrainRange(path,1,1,read,signal)).map(p=>p.ele),[320,390])
  assert.deepEqual(await terrainRange(path,0,1,read,signal),
    [{...left,ele:300,terrain:true},{...right,ele:370,terrain:true}])
  await assert.rejects(terrainRange(path,0,1,async()=>[300,NaN],signal))
  assert.deepEqual(path.map(p=>p.ele),[320,380])
})

test('Ergänzen mit fester oder leerer Höhe übernimmt das Segment und lässt die Zeit frei',()=>{
  const anchor={...left,part:3}
  assert.deepEqual(extensionPoint(anchor,0,.001,'-12,5'),{lat:0,lon:.001,part:3,ref:null,time:null,ele:-12.5})
  assert.equal(extensionPoint(anchor,0,.001,null).ele,null)
  for(const h of ['','   ','x','100001'])assert.throws(()=>extensionPoint(anchor,0,.001,h))
  assert.throws(()=>extensionPoint(anchor,0,0,null))
})

test('Verlängerung beider Enden folgt dem Gelände vom unveränderten Rand nach außen',async()=>{
  for(const end of [true,false]){
    const segment=[left,right].map(p=>({...p,part:2}))
    const anchor=segment.at(end?-1:0)
    const point=extensionPoint(anchor,0,end ? .002 : -.001,null)
    const updated=await terrainExtension(segment,end,point,async path=>{
      assert.equal(path[0],anchor)
      assert.equal(path.length,6)
      return [300,310,305,290,295,280]
    },signal)
    assert.deepEqual(end?updated.slice(0,2):updated.slice(-2),segment)
    const added=end?updated.slice(2):updated.slice(0,-2).reverse()
    assert.deepEqual(added.map(p=>p.ele),[10,5,-10,-5,-20].map(d=>anchor.ele+d))
    assert.ok(added.every(p=>p.terrain&&p.ref===null&&p.part===2&&p.time===null))
    assert.equal(added.at(-1).lon,point.lon)
    assert.ok(added.every((p,i)=>distance(i?added[i-1]:anchor,p)<=.025001))
  }
})

test('Ohne Randhöhe gilt das Modell direkt, Fehler lassen den bisherigen Abschnitt intakt',async()=>{
  const segment=[{...left,ele:null}]
  const point=extensionPoint(left,0,.0001,null)
  const updated=await terrainExtension(segment,true,point,async()=>[330,340],signal)
  assert.equal(updated[1].ele,340)
  await assert.rejects(terrainExtension(segment,true,point,async()=>[0,NaN],signal))
  assert.deepEqual(segment,[{...left,ele:null}])
})

test('Ergänzen bietet nur Segmentenden und die jeweils passenden Höhenoptionen',async()=>{
  const {createServer}=await import('vite')
  const {createElement}=await import('react')
  const {renderToStaticMarkup}=await import('react-dom/server')
  const server=await createServer({configFile:false,server:{middlewareMode:true,hmr:false,ws:false,watch:null},
    optimizeDeps:{noDiscovery:true}})
  try{
    const {ExtensionOptions,RangeTerrainNotice}=await server.ssrLoadModule('/src/GapRepair.jsx')
    const render=(method,count)=>renderToStaticMarkup(createElement(ExtensionOptions,
      {count,index:0,end:true,method,height:'20',setHeight:()=>{}}))
    const html=render('none',1)
    assert.doesNotMatch(html,/Segment 1|Nach der Auswahl|<input|AWS/)
    for(const text of ['Vor dem Start','Am Ende','Ohne Höhenangaben','Feste Höhe vorgeben','Höhenmodell verwenden'])
      assert.ok(html.includes(text))
    assert.match(render('fixed',2),/Segment 2 von 2/)
    assert.match(render('fixed',2),/<input/)
    assert.match(render('terrain',1),/AWS/)
    const notice=renderToStaticMarkup(createElement(RangeTerrainNotice,{first:2,last:4}))
    for(const text of ['Punkt 3 bis 5','Auch gemessene Höhen werden ersetzt','AWS','Diesen Hinweis zukünftig nicht mehr anzeigen','Abbrechen','Höhen übernehmen'])
      assert.ok(notice.includes(text),text)
    assert.match(notice,/<dialog/)
    assert.match(notice,/type="checkbox"/)
    assert.doesNotMatch(notice,/checked=""/)
  }finally{await server.close()}
})
