import Icon from './Icon'
import React from 'react'
import logo from './gpxtracks-logo.svg'

export default function AppHeader({title,children}){
  const heading=React.useRef(null)
  React.useLayoutEffect(()=>{
    if(title)heading.current.focus({preventScroll:true})
  },[title])
  return <header>
    <h1 className="app-title" tabIndex="-1" ref={heading}>
      <span className="app-brand"><img className="app-brand-logo" src={logo} alt="gpxTracks" width="147" height="32"/></span>
      {title&&<span className="app-page">– {title}</span>}
    </h1>
    <div className="header-actions">{children}</div>
  </header>
}

export function Navigation({pages,go,disabled}){
  const [expanded,toggle]=React.useState(false)
  const ref=React.useRef(null)
  React.useEffect(()=>{
    if(!expanded)return
    const outside=e=>{if(!ref.current?.parentElement.contains(e.target))toggle(false)}
    document.addEventListener('pointerdown',outside)
    return ()=>document.removeEventListener('pointerdown',outside)
  },[expanded])
  return <div className="navigation" onKeyDown={e=>{
    if(e.key==='Escape'){toggle(false);ref.current.focus()}
  }} onBlur={e=>{if(e.relatedTarget&&!e.currentTarget.contains(e.relatedTarget))toggle(false)}}>
    <button className="menu-toggle" ref={ref} aria-expanded={expanded} aria-controls="app-links"
      onClick={()=>toggle(!expanded)}>☰ Menü</button>
    <div id="app-links" className={expanded?'expanded':''}>
      {Object.entries(pages).map(([key,title])=><button key={key} disabled={disabled}
        onClick={()=>{toggle(false);go(key)}}><Icon name={key}/> {title}</button>)}
    </div>
  </div>
}
