import React,{useMemo} from 'react'

import Panel from './Panel'
import {duration,timeLabel} from './filters.js'
const number=(n,digits)=>n.toLocaleString('de-DE',{minimumFractionDigits:digits,maximumFractionDigits:digits})
const timestamp=value=>value&&/^\d{4}-\d\d-\d\d[T ]\d\d:\d\d/.test(value)?Date.parse(value):NaN

export function TrackSummary({track,profile}){
  const start=timestamp(track.start),finish=timestamp(track.finish)
  const elapsed=finish-start
  const speed=elapsed>0?track.km*3600000/elapsed:null
  const height=key=>profile===undefined?'…':profile?.runs?.some(r=>r.length>1)?number(profile[key],0)+' m':'–'
  const entries=[
    ['Länge',number(track.km,2)+' km'],['Dauer',timeLabel(duration(track))],
    ['Ø Geschwindigkeit',speed===null?'–':<>{number(speed,1)} km/h <small>inkl. Pausen</small></>],
    ['Höhengewinn',height('up')],['Höhenverlust',height('down')],
    ['Höchster Punkt',profile?.extrema?number(profile.extrema.high,0)+' m':'–']
  ]
  return <dl className="track-summary">
    {entries.map(([label,value])=><div key={label}><dt>{label}</dt><dd>{value}</dd></div>)}
  </dl>
}

// Parse inside an inert template. Rebuild only supported elements, never copy attributes.
const allowed=new Set('p div br strong b em i u s ul ol li blockquote pre code h1 h2 h3 h4 h5 h6 hr sub sup'.split(' '))
const ignored=new Set('script style iframe object embed svg math template noscript head title'.split(' '))
function formatted(text){
  const template=document.createElement('template')
  template.innerHTML=text
  function children(parent,depth=0){
    if(depth>40)return parent.textContent
    return Array.from(parent.childNodes,(node,key)=>{
      if(node.nodeType===Node.TEXT_NODE)return node.data
      const tag=node.localName
      if(!tag||ignored.has(tag))return null
      if(tag==='br'||tag==='hr')return React.createElement(tag,{key})
      const content=children(node,depth+1)
      if(tag==='a'){
        try{
          const url=new URL(node.getAttribute('href'))
          if(['https:','http:'].includes(url.protocol))
            return <a key={key} href={url.href} target="_blank" rel="noopener noreferrer">{content}</a>
        }catch{/* Keep the text of incomplete links. */}
      }
      return allowed.has(tag)?React.createElement(tag,{key},content):content
    })
  }
  return children(template.content)
}

export function Description({text}){
  const content=useMemo(()=>formatted(text),[text])
  return <Panel name="description" className="description" title="Originalbeschreibung der GPX-Datei">
    <small>Diese Angaben stammen aus der ursprünglichen GPX-Datei und können von den berechneten Werten abweichen.</small>
    <div className="description-body">{content}</div>
  </Panel>
}

// GPX extensions are plain text, not HTML or editable personal data.
export function GpxExtra({text}){
  if(!text?.trim())return null
  return <Panel name="gpxExtra" className="description" title="Zusatzinformationen aus der GPX-Datei">
    <div className="description-body">{text}</div>
  </Panel>
}
