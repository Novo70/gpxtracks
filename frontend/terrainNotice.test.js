import test from 'node:test'
import assert from 'node:assert/strict'
import {noticeSignature,savedNotice,noticeAccepted,rememberNotice,resetNotice} from './src/terrainNotice.js'

function storage(){
  const data=new Map()
  return {getItem:k=>data.get(k),setItem:(k,v)=>data.set(k,v),removeItem:k=>data.delete(k)}
}

test('Hinweis je Browser nur für die bestätigten Kartendienste ausblenden',()=>{
  const browser=storage()
  const topo=noticeSignature(true,false),both=noticeSignature(true,true),sat=noticeSignature(false,true)
  assert.equal(noticeAccepted(topo,browser),false)
  assert.equal(rememberNotice(topo,browser),true)
  assert.equal(noticeAccepted(topo,browser),true)
  assert.equal(noticeAccepted(both,browser),false)
  assert.equal(noticeAccepted(sat,browser),false)
  assert.equal(noticeAccepted(topo,storage()),false)
  assert.equal(noticeAccepted(noticeSignature(false,false),browser),false)
  assert.equal(rememberNotice(both,browser),true)
  assert.equal(noticeAccepted(topo,browser),false)
  assert.equal(noticeAccepted(both,browser),true)
  assert.equal(resetNotice(browser),true)
  assert.equal(savedNotice(browser),'')
  assert.equal(noticeAccepted(both,browser),false)
})

test('Bei gesperrtem Browserspeicher Hinweis weiter anzeigen',()=>{
  const blocked={getItem(){throw Error()},setItem(){throw Error()},removeItem(){throw Error()}}
  assert.equal(noticeAccepted(noticeSignature(true,false),blocked),false)
  assert.equal(rememberNotice(noticeSignature(true,false),blocked),false)
  assert.equal(resetNotice(blocked),false)
})
