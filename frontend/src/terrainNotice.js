// The acknowledgement covers the available providers, not individual tracks or API keys.
const storageKey='gpx.terrain.notice'
// Use only origins, never full custom URLs or public API keys. Sorting avoids
// repeating the notice merely because the user changes the order of the maps.
export function noticeSignature(layers,dem){
  if(!layers.length)return ''
  return JSON.stringify([2,dem?'maptiler':'mapzen',[...new Set(layers.map(p=>new URL(p.url).origin))].sort()])
}

export function noticeProviders(layers){
  return [...new Set(layers.map(p=>p.preset?.provider||new URL(p.url).host))]
}

export function savedNotice(storage){
  try{return (storage??globalThis.localStorage).getItem(storageKey)||''}catch{return ''}
}

export function noticeAccepted(signature,storage){
  return !!signature&&savedNotice(storage)===signature
}

export function rememberNotice(signature,storage){
  try{
    if(!signature)return false
    const target=storage??globalThis.localStorage
    target.setItem(storageKey,signature)
    return true
  }catch{return false}
}

export function resetNotice(storage){
  try{
    (storage??globalThis.localStorage).removeItem(storageKey)
    return true
  }catch{return false}
}
