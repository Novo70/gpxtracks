import test from 'node:test'
import assert from 'node:assert/strict'
import {matches,heightFilterActive,invalidRange,searchParams,tour} from './src/filters.js'

const track={km:12,start:'2025-03-01T22:00:00Z',meta:{
  Trackname:'Runde',Aktivität:'Wandern',Schwierigkeit:'Leicht',
  Wetter:'Sonnig, Wind',Tourenform:'Rundtour',Tags:'Hessen; Wald, See'
}}

test('Alle Grenzen inklusive und vollständige Tags',()=>{
  const f={from:'2025-03-01',to:'2025-03-01',min:'12',max:'12',Tags:'wald',
    Aktivität:'Wandern',Schwierigkeit:'leicht',Tourenform:'Rundtour'}
  assert.ok(matches(track,f))
  for(const other of [{Tags:'Wal'},{min:'13'},{max:'11'},{Aktivität:'Rad'},
    {from:'2025-03-02'},{to:'2025-02-28'},{Schwierigkeit:'schwer'},{Tourenform:'Streckentour'}]){
    assert.ok(!matches(track,{...f,...other}))
  }
})

test('Fehlende Angaben und undatierte Tracks',()=>{
  assert.ok(!matches(track,{personal:'Ohne eigenen Tracknamen'}))
  const partial={...track,start:null,meta:{...track.meta,Trackname:''}}
  assert.ok(matches(partial,{personal:'Ohne eigenen Tracknamen'}))
  assert.ok(!matches(partial,{to:'2026-01-01'}))
})

test('Höhenfilter trennen Auffälligkeiten, unvollständige Prüfung und Prüfstatus',()=>{
  const flags={warnings:2,spikes:1,missing:0,reviewed:false}
  const item={...track,height_check:flags}
  for(const height of ['all','warnings','spikes']){
    assert.ok(matches(item,{height,unreviewed:true}))
    assert.ok(matches({...item,height_check:{...flags,reviewed:true}},{height}))
    assert.ok(!matches({...item,height_check:{...flags,reviewed:true}},{height,unreviewed:true}))
    assert.ok(!matches(item,{height,Tags:'anderer Tag'}))
  }
  assert.ok(!matches(item,{height:'missing'}))
  for(const empty of [true,false]){
    assert.ok(matches({...track,height_check:{missing:3,empty}},{height:'missing',unreviewed:true}))
  }
  for(const height_check of [null,{}, {failed:true}, {spikes:0,missing:0,warnings:0}]){
    const t={...track,height_check}
    assert.ok(matches(t,{}))
    assert.ok(!matches(t,{height:'all'}))
    assert.ok(!matches(t,{unreviewed:true}))
  }
})

test('Höhenkennzeichen nur bei einer gezielten Suche nach Auffälligkeiten',()=>{
  for(const f of [{},{height:'',unreviewed:false},{personal:'Ohne eigenen Tracknamen'},{Tags:'See'}])
    assert.equal(heightFilterActive(f),false)
  for(const height of ['all','warnings','spikes','missing'])
    assert.equal(heightFilterActive({height}),true)
  assert.equal(heightFilterActive({height:'',unreviewed:true}),true)
})

test('Höhengewinn filtern und unbekannte Werte zuletzt sortieren',async()=>{
  const {sortTracks,duration}=await import('./src/filters.js')
  const rows=[{id:'a',meta:{}},{id:'b',meta:{}},{id:'c',meta:{}}]
  const gains={a:null,b:0,c:230}
  assert.deepEqual(sortTracks(rows,'gain',gains).map(t=>t.id),['c','b','a'])
  assert.equal(matches(rows[0],{gainMax:'120'},null),false)
  assert.equal(matches(rows[1],{gainMin:'0'},0),true)
  assert.equal(duration({start:'2026-01-01T10:00Z',finish:'2026-01-01T12:15Z'}),135)
})

test('Suchtext und Umkreis lassen sich unabhängig löschen',()=>{
  assert.equal(searchParams('  ',null,15),'')
  assert.equal(searchParams(' See & Wald ',null,15),'q=See+%26+Wald')
  assert.equal(searchParams('',[0,9.5],10),'lat=0&lon=9.5&radius=10')
  assert.equal(searchParams('Burg',[51,9],15),'q=Burg&lat=51&lon=9&radius=15')
})

test('Grenzen bei der Sofortsuche prüfen',()=>{
  assert.equal(invalidRange({min:'2',max:'10'}),false)
  assert.equal(invalidRange({min:'0',max:'0'}),false)
  assert.equal(invalidRange({gainMin:'20',gainMax:''}),false)
  assert.equal(invalidRange({gainMin:'21',gainMax:'20'}),true)
  assert.equal(invalidRange({min:'-1'}),true)
  assert.equal(invalidRange({from:'2026-03-01',to:'2026-02-01'}),true)
})

test('Eigene Angaben, Sterne, Wetter und kombinierte Stichwörter',()=>{
  const item={...track,meta:{...track.meta,Bewertung:'4',Notizen:'Bank'}}
  assert.ok(matches(item,{personal:'Mit Notizen',rating:'4',Wetter:'Wind',Tags:'Wald, SEE'}))
  assert.ok(!matches(item,{Tags:'Wald, Park'}))
  assert.ok(matches(item,{Tags:'Wald, Park',anyTag:true}))
  for(const f of [{personal:'Ohne Bewertung'},{personal:'Ohne Aktivität'},{rating:'5'},{Wetter:'Heiter'}])
    assert.ok(!matches(item,f))
  assert.ok(matches({...track,meta:{}},{personal:'Ohne eigene Angaben'}))
  assert.ok(!matches(track,{personal:'Ohne eigene Angaben'}))
})
test('Manuelle Tourenform hat Vorrang vor der automatischen Zuordnung',()=>{
  const item={...track,loop:true,meta:{}}
  assert.ok(matches(item,{Tourenform:'Rundtour'}))
  item.meta.Tourenform='Hin- und Rückweg'
  assert.ok(!matches(item,{Tourenform:'Rundtour'}))
  assert.ok(matches(item,{Tourenform:'Hin- und Rückweg'}))
})

test('Automatische Tourenform bleibt von eigenen Angaben unabhängig',()=>{
  const item={...track,loop:true,meta:{}}
  assert.equal(tour(item),'Rundtour')
  assert.ok(matches(item,{personal:'Ohne eigene Angaben',Tourenform:'Rundtour'}))
  assert.equal(tour({...item,loop:false}),'Streckentour')
  assert.equal(tour({...item,loop:null}),'')
  assert.equal(tour({...item,meta:{Tourenform:'Hin- und Rückweg'}}),'Hin- und Rückweg')
  assert.deepEqual(item.meta,{})
})
