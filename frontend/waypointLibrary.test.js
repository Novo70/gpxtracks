import test from 'node:test'
import assert from 'node:assert/strict'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'

test('Wegpunktübersicht zeigt kompakte Einträge und bewahrt die Besuchsdetails',async()=>{
  const server=await createServer({
    configFile:false,ssr:{noExternal:['leaflet']},server:{middlewareMode:true,hmr:false,ws:false,watch:null},
    optimizeDeps:{noDiscovery:true},plugins:[{
      name:'unused-leaflet',enforce:'pre',
      resolveId:id=>id==='leaflet'?'\0leaflet':undefined,
      load:id=>id==='\0leaflet'?'export default {}':undefined
    }]
  })
  try{
    const {WaypointCard,WaypointVisits}=await server.ssrLoadModule('/src/WaypointLibrary.jsx')
    const point={id:1,name:'Rastbank',active:0,description:'Unter der Eiche',
      tracks:['a','b'],visits:{a:{note:'Schöner Ausblick',visited_at:'2026-12-29T10:42:00'},b:{note:'Zweiter Besuch'}}}
    const category={name:'Rastplatz',color:'#147346'}
    const byId=new Map([
      ['a',{id:'a',title:'Erster Track',meta:{},start:'2026-12-29',filename:'a.gpx'}],
      ['b',{id:'b',title:'Zweiter Track',meta:{},start:'2026-12-30',filename:'b.gpx'}]
    ])
    const card=p=>renderToStaticMarkup(createElement(WaypointCard,{point:p,category,byId}))
    const html=card(point)
    for(const text of ['Rastbank','Rastplatz','Nicht mehr vorhanden','2 Tracks','Bearbeiten','aria-expanded="false"','hidden=""'])assert.ok(html.includes(text))
    assert.doesNotMatch(html,/Unter der Eiche|Erster Track|Schöner Ausblick|Zweiter Besuch/)
    assert.match(card({...point,tracks:['a']}),/1 Track</)
    assert.match(card({...point,tracks:[]}),/0 Tracks</)
    const control=html.match(/aria-controls="([^"]+)"/)[1]
    assert.ok(html.includes('id="'+control+'"'))
    const details=renderToStaticMarkup(createElement(WaypointVisits,{point,byId}))
    for(const text of ['Unter der Eiche','Erster Track','Zweiter Track','Schöner Ausblick','Zweiter Besuch','29.12.2026','10:42'])assert.ok(details.includes(text))
  }finally{await server.close()}
})
