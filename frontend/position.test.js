import test from 'node:test'
import assert from 'node:assert/strict'
import {indexTrack,atDistance,heightAt,nearest,positionStore} from './src/trackPosition.js'

test('Profil und Karte überspringen Tracklücken',()=>{
  const lines=indexTrack([[[0,0],[0,1]],[[0,4],[0,5]]])
  const d=lines[0][1].km
  assert.equal(lines[1][0].km,d)
  assert.deepEqual(atDistance(lines,d*1.5).center,[0,4.5])
  const pixels=lines.map(l=>l.map(p=>({...p,x:p.lon*100,y:0})))
  assert.equal(nearest(pixels,{x:220,y:0}),null)
  assert.equal(nearest(pixels,{x:460,y:11}).s,1)
  assert.equal(nearest(pixels,{x:460,y:13}),null)
})
test('Geglättete Kurve, fehlende Höhen und Segmentgrenzen',()=>{
  const data={enabled:false,runs:[],comparison:{runs:[[[0,100],[2,200]],[[2,400]],[[4,500]]]},run_segments:[0,1,1]}
  assert.equal(heightAt(data,{km:1,s:0}),150)
  assert.equal(heightAt(data,{km:2,s:1}),400)
  assert.equal(heightAt(data,{km:3,s:1}),null)
})
test('Überlagerungen bevorzugen den zuletzt betrachteten Abschnitt',()=>{
  const line=[[0,1],[1,2],[0,3]].map(([x,km])=>({x:x*100,y:0,km,lat:0,lon:x}))
  assert.equal(nearest([line],{x:50,y:0},{km:2.55}).km,2.5)
})

test('Kartenwechsel erhält die Profilposition und trennt den alten Zoom',()=>{
  const cursor=positionStore([[[51,9],[51,9.01]]])
  const calls=[]
  cursor.attach(center=>calls.push(['2D',center]))
  cursor.profile(0,true,true)
  const fixed=cursor.read()
  cursor.attach(null)
  cursor.profile(.2,false,false)
  assert.equal(cursor.read(),fixed)
  cursor.attach(center=>calls.push(['3D',center]))
  cursor.profile(1,true,true)
  assert.deepEqual(calls,[['2D',[51,9]],['3D',[51,9.01]]])
  cursor.clear()
  assert.deepEqual(cursor.read(),{pos:null,fixed:false})
})

test('Abgemeldete Karte erhält keine Positionsänderungen mehr',()=>{
  const cursor=positionStore([[[51,9]]])
  let updates=0
  const stop=cursor.subscribe(()=>updates++)
  cursor.profile(0,false,false)
  stop()
  cursor.clear()
  assert.equal(updates,1)
})
