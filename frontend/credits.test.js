import test from 'node:test'
import assert from 'node:assert/strict'
import {credits,osmLabel,osmUrl} from './src/credits.js'

const local={osm_mode:'local',tiles_enabled:'0'}
const source={url:'https://example.org/{z}/{x}/{y}',credit:'Andere Karte'}
const link='<a href="'+osmUrl+'">'+osmLabel+'</a>'
test('Lokale Daten ohne Hintergrundkarte und reine GPX-Ansicht unterscheiden',()=>{
  assert.deepEqual(credits(local,source),{map:link})
  const online={...local,osm_mode:'online'}
  assert.deepEqual(credits(online),{map:''})
  for(const key of ['geocoder','reverse','overpass'])
    assert.deepEqual(credits({...online,[key]:'https://example.org'}),{map:link})
})
test('OSM-Quellenangabe aus der Anleitung genau einmal verlinken',()=>{
  for(const attribution of [osmLabel+' – www.openstreetmap.org/copyright','© OpenStreetMap contributors','© OpenStreetMap'])
    assert.equal(credits({...local,tiles_enabled:'1'},{...source,credit:attribution}).map,link)
})
test('Zusätzliche Kartenquellen bleiben als Text erhalten',()=>{
  const active={...local,tiles_enabled:'1'}
  assert.equal(credits(active,{...source,credit:'A & B <test>'}).map,'A &amp; B &lt;test&gt; · '+link)
  assert.equal(credits(active,{...source,credit:'Karte · '+osmLabel}).map,'Karte · '+link)
  assert.equal(credits({...active,osm_mode:'online'},source).map,'Andere Karte')
})

test('Topografische Quelle behält ihren Lizenzlink in beiden Kartendarstellungen',()=>{
  const html=credits({...local,tiles_enabled:'1'},{...source,credit:osmLabel+', SRTM · © OpenTopoMap (CC-BY-SA)'}).map
  assert.ok(html.includes(link))
  assert.ok(html.includes('<a href="https://opentopomap.org/about">© OpenTopoMap (CC-BY-SA)</a>'))
})
