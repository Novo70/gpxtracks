import test from 'node:test'
import assert from 'node:assert/strict'
import {noticeSignature,noticeProviders,savedNotice,noticeAccepted,rememberNotice,resetNotice} from './src/terrainNotice.js'

function storage(){
  const data=new Map()
  return {getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)}
}

const topoMap={url:'https://topo.test/{z}/{x}/{y}',preset:{provider:'OpenTopoMap'}}
const satMap={url:'https://sat.test/{z}/{x}/{y}',key:'demo',preset:{provider:'MapTiler'}}
const custom={url:'https://private.test/internal-path/{z}/{x}/{y}',name:'Eigene Karte'}

test('Hinweis je Browser nur für die bestätigten Kartendienste ausblenden',()=>{
  const browser=storage()
  const topo=noticeSignature([topoMap],false),both=noticeSignature([topoMap,satMap],true),sat=noticeSignature([satMap],true)
  assert.equal(noticeAccepted(topo,browser),false)
  assert.equal(rememberNotice(topo,browser),true)
  assert.equal(noticeAccepted(topo,browser),true)
  assert.equal(noticeAccepted(both,browser),false)
  assert.equal(noticeAccepted(sat,browser),false)
  assert.equal(noticeAccepted(topo,storage()),false)
  assert.equal(noticeAccepted(noticeSignature([],false),browser),false)
  assert.equal(rememberNotice(both,browser),true)
  assert.equal(noticeAccepted(topo,browser),false)
  assert.equal(noticeAccepted(both,browser),true)
  assert.equal(resetNotice(browser),true)
  assert.equal(savedNotice(browser),'')
  assert.equal(noticeAccepted(both,browser),false)
})

test('Bei gesperrtem Browserspeicher Hinweis weiter anzeigen',()=>{
  const blocked={getItem(){throw Error()},setItem(){throw Error()},removeItem(){throw Error()}}
  assert.equal(noticeAccepted(noticeSignature([topoMap],false),blocked),false)
  assert.equal(rememberNotice(noticeSignature([topoMap],false),blocked),false)
  assert.equal(resetNotice(blocked),false)
})

test('Neue Anbieter oder Höhendienste erfordern eine neue Bestätigung, ohne Schlüssel zu speichern',()=>{
  const layers=[topoMap,satMap,custom]
  const signature=noticeSignature(layers,true)
  assert.equal(signature,noticeSignature([...layers].reverse(),true))
  assert.equal(signature,noticeSignature([topoMap,{...satMap,key:'other'},custom],true))
  assert.notEqual(signature,noticeSignature(layers,false))
  assert.notEqual(signature,noticeSignature([topoMap,satMap],true))
  assert.notEqual(signature,noticeSignature([topoMap,satMap,{...custom,url:'https://other.test/{z}/{x}/{y}'}],true))
  assert.ok(!signature.includes('demo')&&!signature.includes('internal-path'))
  assert.deepEqual(noticeProviders(layers),['OpenTopoMap','MapTiler','private.test'])
})
