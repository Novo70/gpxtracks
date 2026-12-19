import test from 'node:test'
import assert from 'node:assert/strict'
import {profileLayout} from './src/profileLayout.js'

test('Höhen- und Kilometerachsen teilen sich die verfügbare Breite',()=>{
  const view=profileLayout(320,12,100,300)
  assert.deepEqual(view.heights,[100,150,200,250,300])
  assert.equal(view.x(0),view.left)
  assert.equal(view.x(12),view.right)
  assert.equal(view.y(100),view.bottom)
  assert.equal(view.y(300),view.top)
  assert.equal(view.distances.at(-1),12)
})

test('Konstante und fehlende Höhen, Nullstrecke und Ortsmarken',()=>{
  const flat=profileLayout(320,0,200,200)
  assert.deepEqual(flat.heights,[200])
  assert.deepEqual(flat.distances,[0])
  assert.equal(flat.y(200),(flat.top+flat.bottom)/2)
  const missing=profileLayout(320,1,Infinity,-Infinity)
  assert.deepEqual(missing.heights,[])
  assert.equal(profileLayout(320,1,200,201,true).top,34)
})
