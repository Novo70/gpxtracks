import React,{useState} from 'react'

export function usePanel(name,initial=false){
  const key='gpx.view.'+name
  const [open,set]=useState(()=>{
    try{return JSON.parse(localStorage.getItem(key))??initial}catch{return initial}
  })
  return [open,value=>{
    set(value)
    try{localStorage.setItem(key,JSON.stringify(value))}catch{}
  }]
}

export default function Panel({name,title,initial=false,children,className='',extra,onChange,id,style}){
  const [open,set]=usePanel(name,initial)
  return <details id={id} style={style} className={className} open={open} onToggle={e=>{
    const value=e.currentTarget.open
    if(open===value)return
    set(value);onChange?.(value)
  }}>
    <summary>{title}</summary>{extra}{children}
  </details>
}
