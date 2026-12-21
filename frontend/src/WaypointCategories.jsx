import React from 'react'

export default function WaypointCategories({value,initial,set}){
  const {items}=value
  const update=rows=>set({...value,items:rows})
  function move(i,j){
    const rows=[...items]
    rows.splice(j,0,...rows.splice(i,1))
    update(rows)
  }
  const enabled=items.filter(a=>a.enabled).length
  return <>
    <small>Die Kategorien gelten für alle Tracks. Verwendete Kategorien können nicht gelöscht, aber deaktiviert werden. Bestehende Zuordnungen bleiben erhalten. Mindestens eine Kategorie muss aktiv bleiben.</small>
    {items.map((a,i)=>{
      const change=patch=>update(items.map(row=>row===a?{...row,...patch}:row))
      const previous=initial.items.find(row=>row.id===a.id)
      return <React.Fragment key={a.id}>
        <div className="activity-row waypoint-category-row">
          <input type="color" aria-label={'Farbe für '+a.name} value={a.color} onChange={e=>change({color:e.target.value})}/>
          <input aria-label={'Wegpunktkategorie '+(i+1)} required maxLength={60} placeholder="Bezeichnung"
            value={a.name} onChange={e=>change({name:e.target.value})}/>
          <small>{a.waypoints} {a.waypoints===1?'Wegpunkt':'Wegpunkte'} · {a.tracks} {a.tracks===1?'Track':'Tracks'}</small>
          <label><input type="checkbox" checked={a.enabled} disabled={a.enabled&&enabled===1}
            onChange={e=>change({enabled:e.target.checked})}/> Aktiv</label>
          <span>
            <button type="button" aria-label={a.name+' nach oben'} disabled={!i} onClick={()=>move(i,i-1)}>↑</button>
            <button type="button" aria-label={a.name+' nach unten'} disabled={i===items.length-1} onClick={()=>move(i,i+1)}>↓</button>
            <button type="button" disabled={!!a.waypoints||(a.enabled&&enabled===1)} onClick={()=>update(items.filter(row=>row!==a))}>Löschen</button>
          </span>
        </div>
        {!!a.waypoints&&previous&&(previous.name.trim()!==a.name.trim()||previous.color!==a.color)&&
          <small role="status" className="wp-warning">Änderung wirkt sich auf {a.waypoints} {a.waypoints===1?'Wegpunkt':'Wegpunkte'} in {a.tracks} {a.tracks===1?'Track':'Tracks'} aus. Die Bedeutung der Kategorie sollte erhalten bleiben.</small>}
      </React.Fragment>
    })}
    <button type="button" disabled={items.length>=100} onClick={()=>update([...items,{id:crypto.getRandomValues(new Uint32Array(4)).join('-'),
      name:'',color:'#2563eb',enabled:true,waypoints:0,tracks:0}])}>+ Kategorie hinzufügen</button>
  </>
}
