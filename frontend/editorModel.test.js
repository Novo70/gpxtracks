import test from 'node:test'
import assert from 'node:assert/strict'
import {summarize,shortcut} from './src/editorModel.js'
import {smooth} from './src/points.js'

const p=(ref,lat,ele=100,extra={})=>({part:0,ref,lat,lon:9,ele,time:null,...extra})
test('Änderungen wie das Backend zusammenfassen',()=>{
  const before=[[p(0,1),p(1,2),p(2,3)]]
  assert.equal(summarize(before,before),'')
  assert.equal(summarize(before,[[p(0,1),p(2,3,120)]]),'1 entfernt · 1 Höhe geändert')
  assert.equal(summarize(before,[[p(0,1.5),p(1,2.5),p(null,2.7),p(2,3)]]),'1 ergänzt · 2 Punkte verschoben')
  assert.equal(summarize(before,[[p(0,1,100,{time:'2025-01-01T10:00:00Z'}),p(1,2),p(2,3)]]),'1 Zeit geändert')
})
test('Tastenkürzel erkennen',()=>{
  assert.equal(shortcut({key:'z',ctrlKey:true}),'undo')
  assert.equal(shortcut({key:'Z',metaKey:true,shiftKey:true}),'redo')
  assert.equal(shortcut({key:'y',ctrlKey:true}),'redo')
  assert.equal(shortcut({key:'ArrowRight',shiftKey:true}),'extendRight')
  assert.equal(shortcut({key:'Delete'}),'delete')
  assert.equal(shortcut({key:'f'}),'focus')
  assert.equal(shortcut({key:'f',ctrlKey:true}),null)
  assert.equal(shortcut({key:'x'}),null)
})
test('Höhen der Auswahl glätten, Nachbarn bleiben unverändert',()=>{
  const seg=[100,100,160,100,100,100].map((h,i)=>p(i,i,h))
  const out=smooth(seg,1,4)
  assert.equal(out[0].ele,100)
  assert.equal(out[5].ele,100)
  assert.equal(out[2].ele,112)
  assert.ok(out[2].ele<160)
  assert.equal(seg[2].ele,160)
  assert.throws(()=>smooth(seg,1,2))
  const gap=[p(0,0,100),p(1,1,null),p(2,2,130),p(3,3,100)]
  assert.equal(smooth(gap,0,3)[1].ele,null)
})
