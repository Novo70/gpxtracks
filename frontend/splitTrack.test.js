import test from 'node:test'
import assert from 'node:assert/strict'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'

test('Teilung zeigt beide Strecken mit getrennten Namen und Aktivitäten',async()=>{
  const server=await createServer({configFile:false,server:{middlewareMode:true,hmr:false,ws:false,watch:null},
    optimizeDeps:{noDiscovery:true}})
  try{
    const {default:SplitTrack}=await server.ssrLoadModule('/src/SplitTrack.jsx')
    const preview={segment:0,point:10,activity:'0',first:{km:7.5},second:{km:14.2}}
    const activities=[{id:'0',name:'Wandern',enabled:true},{id:'1',name:'Busfahrt',enabled:true}]
    const html=renderToStaticMarkup(createElement(SplitTrack,{preview,title:'Runde',activities,duration:()=> '1 h'}))
    for(const text of ['Punkt 11','7,5 km','14,2 km','Runde – Teil 2','firstActivity','secondActivity','Busfahrt','Original']){
      assert.ok(html.includes(text),text)
    }
    assert.equal(html.match(/<option[^>]*selected[^>]*>Wandern/g)?.length,1)
  }finally{await server.close()}
})
