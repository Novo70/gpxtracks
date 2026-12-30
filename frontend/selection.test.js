import test from 'node:test'
import assert from 'node:assert/strict'
import {Children,createElement,isValidElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'

// Only mount the toolbar. Leaflet, profile and details need a browser or API data.
function findTools(tree,Tools){
  if(!isValidElement(tree))return null
  if(tree.type===Tools)return tree
  for(const child of Children.toArray(tree.props.children)){
    const match=findTools(child,Tools)
    if(match)return match
  }
}

test('Trackauswahl zeigt den 3D-Schalter beim ersten Rendern',async()=>{
  const server=await createServer({
    configFile:false,ssr:{noExternal:['leaflet']},server:{middlewareMode:true,hmr:false,watch:null},optimizeDeps:{noDiscovery:true},
    plugins:[{
      name:'track-fixture',enforce:'pre',
      resolveId(id){
        if(['leaflet','./useTrackSelection','./usePages'].includes(id))return '\0'+id
      },
      load(id){
        if(id==='\0./usePages')return "export const pages={};export default ()=>({name:''})"
        if(id==='\0leaflet')return 'export default {divIcon:options=>options}'
        if(id==='\0./useTrackSelection')return `
          export default ()=>({
            selected:'a',active:{id:'a',title:'Testtour',meta:{},locations:{}},
            segments:[[[51,9],[51.1,9.1]]]
          })`
      }
    }]
  })
  try{
    const {default:App}=await server.ssrLoadModule('/src/App.jsx')
    const {default:Tools}=await server.ssrLoadModule('/src/MapTools.jsx')
    function Toolbar(){
      return findTools(App(),Tools)
    }
    const html=renderToStaticMarkup(createElement(Toolbar))
    assert.match(html,/aria-label="3D-Ansicht"/)
    const {default:Terrain}=await server.ssrLoadModule('/src/Terrain.jsx')
    const standard={id:'osm',url:'https://tile.openstreetmap.org/{z}/{x}/{y}.png',preset:{provider:'OpenStreetMap',terrain:true}}
    const custom={id:'custom',url:'https://own.test/{z}/{x}/{y}.png'}
    for(const active of [standard,custom,null]){
      const markup=renderToStaticMarkup(createElement(Terrain,{maps:{options:[standard,custom],active,creditFor:()=>''},tools:{}}))
      assert.match(markup,/3D laden/)
      assert.match(markup,/OpenStreetMap oder own.test/)
    }
    const disabled=renderToStaticMarkup(createElement(Terrain,{maps:{options:[],creditFor:()=>''},tools:{}}))
    assert.doesNotMatch(disabled,/3D laden/)
    for(const mode of [{on3D:()=>{}},{on2D:()=>{}}]){
      for(const arrows of [true,false]){
        const tools=renderToStaticMarkup(createElement(Tools,{active:true,arrows,maps:{options:[standard,custom],active:custom},...mode}))
        assert.match(tools,/Keine Hintergrundkarte/)
        assert.match(tools,/value="custom" selected/)
        assert.match(tools,new RegExp('aria-label="Laufrichtung" aria-pressed="'+arrows+'"'))
      }
    }
  }finally{await server.close()}
})
