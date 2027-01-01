import {terrainTiles} from './terrainSources.js'
import {distance,gapPoints,modelHeights} from './points.js'

const size=256, zoom=13, world=size*2**zoom
const tooLarge=()=>Error('Bereich zu groß. Bitte in kürzeren Abschnitten bearbeiten.')

async function loadTile(key,signal){
  const [x,y]=key.split('/')
  const url=terrainTiles.replace('{z}',zoom).replace('{x}',x).replace('{y}',y)
  const response=await fetch(url,{signal,credentials:'omit',referrerPolicy:'no-referrer'})
  if(!response.ok)throw Error('Höhenkachel fehlt.')
  const bitmap=await createImageBitmap(await response.blob(),{colorSpaceConversion:'none'})
  try{
    if(bitmap.width!==size||bitmap.height!==size)throw Error('Ungültige Höhenkachel.')
    const canvas=document.createElement('canvas')
    canvas.width=canvas.height=size
    const context=canvas.getContext('2d')
    context.drawImage(bitmap,0,0)
    return context.getImageData(0,0,size,size).data
  }finally{bitmap.close()}
}

// Pixel centres in Web Mercator. Interpolate across tile borders, including ±180°.
function pixels({lat,lon}){
  if(Math.abs(lat)>85.05112878)throw Error('Außerhalb des Höhenmodells.')
  const x=(lon+180)/360*world-.5
  const y=(1-Math.asinh(Math.tan(lat*Math.PI/180))/Math.PI)/2*world-.5
  const i=Math.floor(x),j=Math.floor(y)
  return [0,1,2,3].map(n=>{
    const dx=n%2,dy=n>>1
    const u=(i+dx+world)%world,v=Math.max(0,Math.min(world-1,j+dy))
    return {key:Math.floor(u/size)+'/'+Math.floor(v/size),index:4*((v%size)*size+u%size),
      weight:(dx?x-i:1-(x-i))*(dy?y-j:1-(y-j))}
  })
}

export function terrainReader(load=loadTile){
  const cache=new Map()
  return async (path,signal)=>{
    signal.throwIfAborted()
    const samples=path.map(pixels)
    const keys=new Set(samples.flat().map(p=>p.key))
    if(keys.size>64)throw tooLarge()
    for(const key of cache.keys())if(!keys.has(key))cache.delete(key)
    const missing=[...keys].filter(key=>!cache.has(key))
    for(let i=0;i<missing.length;i+=4){
      await Promise.all(missing.slice(i,i+4).map(async key=>{
        const tile=await load(key,signal)
        if(!signal.aborted)cache.set(key,tile)
      }))
      signal.throwIfAborted()
    }
    return samples.map(sample=>sample.reduce((sum,{key,index,weight})=>{
      const tile=cache.get(key)
      if(tile[index+3]!==255)throw Error('Fehlende Höhenwerte.')
      return sum+weight*(tile[index]*256+tile[index+1]+tile[index+2]/256-32768)
    },0))
  }
}

export async function terrainRange(segment,a,b,read,signal){
  if(!segment[a]||!segment[b]||a>b)throw Error('Ungültige Auswahl.')
  const first=Math.max(0,a-1),end=Math.min(segment.length,b+2)
  if(end-first>5000)throw tooLarge()
  const path=segment.slice(first,end)
  const model=await read(path,signal)
  const updated=modelHeights(path,model,a-first,b-first)
  return [...segment.slice(0,first),...updated,...segment.slice(end)]
}

function samplePath(segment,start,last){
  const path=[segment[start]]
  for(let i=start;i<=last;i++){
    const a=segment[i],b=segment[i+1]
    const count=Math.max(1,Math.ceil(distance(a,b)*1000/25))
    if(path.length+count>5000)throw tooLarge()
    const delta=((b.lon-a.lon+540)%360)-180
    for(let j=1;j<count;j++){
      const ratio=j/count
      path.push({part:a.part,ref:null,time:null,lat:a.lat+(b.lat-a.lat)*ratio,lon:(a.lon+delta*ratio+540)%360-180})
    }
    path.push(b)
  }
  return path
}

// Always sample outwards. For a new start only the insertion order is reversed.
export async function terrainExtension(segment,end,point,read,signal){
  const anchor=segment.at(end?-1:0)
  const path=samplePath([anchor,point],0,0)
  const model=await read(path,signal)
  const added=modelHeights(path,model,1,path.length-1).slice(1)
  return end?[...segment,...added]:[...added.reverse(),...segment]
}

export async function terrainGap(segment,start,last,read,signal){
  const left=segment[start],right=segment[last+1]
  if(!left||!right||start>last||left.part!==right.part||
     segment.slice(start+1,last+1).some(p=>p.ref!=null))throw Error('Ungültige Lücke.')
  const path=samplePath(segment,start,last)
  if(path.length<3)throw Error('Bitte mindestens einen Zwischenpunkt setzen.')
  const model=await read(path,signal)
  const middle=gapPoints(path,model)
  return {segment:[...segment.slice(0,start+1),...middle,...segment.slice(last+1)],last:start+middle.length}
}
