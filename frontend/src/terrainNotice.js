import {terrainTiles} from './terrainSources.js'

// The acknowledgement covers the available providers, not individual tracks or API keys.
const storageKey='gpx.terrain.notice'
const rangeKey='gpx.editor.terrain.range.notice'
const rangeSignature=JSON.stringify([1,terrainTiles])
// Use only origins, never full custom URLs or public API keys. Sorting avoids
// repeating the notice merely because the user changes the order of the maps.
export function noticeSignature(layers,dem){
  if(!layers.length)return ''
  return JSON.stringify([2,dem?'maptiler':'mapzen',[...new Set(layers.map(p=>new URL(p.url).origin))].sort()])
}

export function noticeProviders(layers){
  return [...new Set(layers.map(p=>p.preset?.provider||new URL(p.url).host))]
}

function readNotice(key,storage){
  try{return (storage??globalThis.localStorage).getItem(key)||''}catch{return ''}
}

export function savedNotice(storage){return readNotice(storageKey,storage)}

export function noticeAccepted(signature,storage){
  return !!signature&&savedNotice(storage)===signature
}

function writeNotice(key,signature,storage){
  try{
    if(!signature)return false
    const target=storage??globalThis.localStorage
    target.setItem(key,signature)
    return true
  }catch{return false}
}

function clearNotice(key,storage){
  try{
    (storage??globalThis.localStorage).removeItem(key)
    return true
  }catch{return false}
}

export function rememberNotice(signature,storage){return writeNotice(storageKey,signature,storage)}
export function resetNotice(storage){return clearNotice(storageKey,storage)}

export function rangeNoticeAccepted(storage){return readNotice(rangeKey,storage)===rangeSignature}
export function rememberRangeNotice(storage){return writeNotice(rangeKey,rangeSignature,storage)}
export function resetRangeNotice(storage){return clearNotice(rangeKey,storage)}
