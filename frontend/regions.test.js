import test from 'node:test'
import assert from 'node:assert/strict'
import {createElement} from 'react'
import {renderToStaticMarkup} from 'react-dom/server'
import {createServer} from 'vite'

test('Regionskatalog ist Teil der lokalen OSM-Regionen, Auswertungen bleiben getrennt',async()=>{
  const server=await createServer({
    configFile:false,server:{middlewareMode:true,hmr:false,ws:false,watch:null},optimizeDeps:{noDiscovery:true}
  })
  try{
    const {default:Services}=await server.ssrLoadModule('/src/Services.jsx')
    const html=renderToStaticMarkup(createElement(Services,{initial:{osm_mode:'online'}}))
    const groups=[...html.matchAll(/<details class="service"><summary>(.*?)<small>.*?<\/small><\/summary>(.*?)<\/details>/g)]
    assert.deepEqual(groups.map(group=>group[1]),['Lokale OSM-Regionen','Lokale Auswertung','Online-Ortsdienst','Online-Streckenauswertung'])
    const local=groups[0][2]
    assert.ok(local.indexOf('Region hinzufügen')<local.indexOf('Regionskatalog'))
    assert.match(local,/Regionsliste wird geladen/)
    assert.match(local,/Geofabrik/)
    assert.match(local,/disabled="">Regionsliste aktualisieren<\/button>/)
  }finally{await server.close()}
})
