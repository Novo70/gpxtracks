// The acknowledgement covers the available providers, not individual tracks or API keys.
const storageKey='gpx.terrain.notice'
export function noticeSignature(topo,sat){
  return topo||sat?'1:'+[topo&&'topo',sat&&'sat'].filter(Boolean).join('+'):''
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
