import test from 'node:test'
import assert from 'node:assert/strict'
import {detailLimits,dragShare,limitShare} from './src/detailLayout.js'

test('Breitenaufteilung startet mittig und reagiert auf die Ziehrichtung',()=>{
  assert.equal(detailLimits.width.initial,50)
  assert.equal(dragShare(500,1000,600,500,'width'),60)
  assert.equal(dragShare(500,1000,600,700,'width'),40)
  assert.equal(dragShare(500,1000,600,0,'width'),70)
  assert.equal(dragShare(500,1000,600,1000,'width'),30)
})

test('Höhenaufteilung behält bisherige Grenzen',()=>{
  assert.equal(detailLimits.height.initial,null)
  assert.equal(limitShare(0,'height'),15)
  assert.equal(limitShare(100,'height'),85)
  assert.equal(dragShare(200,500,300,275,'height'),45)
})
