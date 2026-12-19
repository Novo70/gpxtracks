import test from 'node:test'
import assert from 'node:assert/strict'
import {hasChanges,selectedTrack} from './src/trackEdit.js'

const track={meta:{Wetter:'Sonne'}, location_edits:{origin:{town:'Marburg'}}}
test('Leere Eingaben und unveränderte Werte lösen keine Rückfrage aus',()=>{
  assert.equal(hasChanges(null,track),false)
  assert.equal(hasChanges({...track,meta:{...track.meta,Tags:''}},track),false)
  assert.equal(hasChanges({...track,location_edits:{...track.location_edits,destination:{town:''}}},track),false)
})
test('Geänderte Zusatzdaten und Ortskorrekturen einschließlich Löschungen erkennen',()=>{
  assert.ok(hasChanges({...track,meta:{Wetter:'Regen'}},track))
  assert.ok(hasChanges({...track,location_edits:{}},track))
  assert.ok(hasChanges({...track,location_edits:{...track.location_edits,destination:{country:'Spanien'}}},track))
})

test('Offene Zusatzdaten bleiben bei nachträglicher Filteränderung sichtbar',()=>{
  const edited={id:'a'},other={id:'b'}
  assert.equal(selectedTrack([other],[edited,other],'a',true),edited)
  assert.equal(selectedTrack([other],[edited,other],'a',false),undefined)
  assert.equal(selectedTrack([other],[edited,other],'b',false),other)
})
