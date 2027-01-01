import React,{useId,useState,useRef,useLayoutEffect} from 'react'
import {tags,tour,outsideOSM} from './filters'
import {fields} from './trackEdit'
import Icon from './Icon'
import './personal.css'

const weather={Sonnig:'☀️',Heiter:'🌤️',Bewölkt:'☁️',Nebel:'🌫️',Regen:'🌧️',Gewitter:'⛈️',Schnee:'🌨️',Wind:'💨'}
const levels=['Sehr leicht','Leicht','Mittel','Schwer','Sehr schwer']
const forms=['Rundtour','Streckentour','Hin- und Rückweg']
const stars=n=>'★'.repeat(+n)
const icons=['🥾','🚶','🚲','🚵','🏃','🚗','🏍️','🚆','⛵','✈️','•','🏊','🛶','⛷️','🏇','🚐','🧗','🛷','🚜','🚁']
export function Activities({value,set,tracks}){
  const {items}=value
  function update(rows){
    set({...value,items:rows,default:rows.some(a=>a.enabled&&a.id===value.default)?value.default:''})
  }
  function move(i,j){
    const rows=[...items]
    rows.splice(j,0,...rows.splice(i,1))
    update(rows)
  }
  return <>
    <label>Standard für neue Importe<select value={value.default} onChange={e=>set({...value,default:e.target.value})}>
      <option value="">Keine Vorgabe</option>
      {items.filter(a=>a.enabled).map(a=><option key={a.id} value={a.id}>{a.icon} {a.name}</option>)}
    </select></label>
    <small>Deaktivierte Aktivitäten bleiben bei zugeordneten Tracks erhalten. Die Farbe gilt für die Übersichtskarte.</small>
    <small>Ein leeres Tempolimit schaltet beide Geschwindigkeitsprüfungen für diese Aktivität aus. Ohne zugeordnete Aktivität gilt der niedrigste eingetragene Wert.</small>
    {items.map((a,i)=>{
      const count=tracks.filter(t=>t.meta.Aktivität===a.id).length
      const change=patch=>update(items.map(row=>row===a?{...row,...patch}:row))
      return <div className="activity-row" key={a.id}>
        <select aria-label={'Symbol für '+a.name} value={a.icon} onChange={e=>change({icon:e.target.value})}>
          {icons.map(icon=><option key={icon}>{icon}</option>)}</select>
        <input aria-label={'Farbe für '+a.name} type="color" value={a.color} onChange={e=>change({color:e.target.value})}/>
        <input aria-label={'Aktivität '+(i+1)} placeholder="Bezeichnung" required maxLength={60} value={a.name} onChange={e=>change({name:e.target.value})}/>
        <small>{count} Tracks</small>
        <label className="activity-speed">Höchstgeschwindigkeit (km/h)
          <input type="number" step="any" min="0" placeholder="Aus" value={a.max_speed??''}
            onChange={e=>change({max_speed:e.target.value===''?null:e.target.valueAsNumber})}/>
        </label>
        <label><input type="checkbox" checked={a.enabled} onChange={e=>change({enabled:e.target.checked})}/> Aktiv</label>
        <label><input type="checkbox" checked={a.difficulty} onChange={e=>change({difficulty:e.target.checked})}/> Schwierigkeit</label>
        <span>
          <button type="button" aria-label={a.name+' nach oben'} disabled={!i} onClick={()=>move(i,i-1)}>↑</button>
          <button type="button" aria-label={a.name+' nach unten'} disabled={i===items.length-1} onClick={()=>move(i,i+1)}>↓</button>
          <button type="button" disabled={!!count} onClick={()=>update(items.filter(row=>row!==a))}>Löschen</button>
        </span>
      </div>
    })}
    <button type="button" disabled={items.length>=100} onClick={()=>update([...items,{id:crypto.getRandomValues(new Uint32Array(4)).join('-'),name:'',icon:'•',color:'#1764a5',enabled:true,difficulty:true,max_speed:null}])}>+ Aktivität hinzufügen</button>
  </>
}

function Keywords({value='',set,tracks}){
  const id=useId()
  const parts=value.split(/[,;]/)
  const pending=parts.pop().trimStart()
  const chosen=tags(parts.join(','))
  const options=React.useMemo(()=>tags(tracks.map(t=>t.meta.Tags).join(',')).sort((a,b)=>a.localeCompare(b,'de')),[tracks])
  const write=(list,input='')=>set([...list,input].join(', '))
  const add=()=>write(tags(value))
  return <div className="keywords">
    <label htmlFor={id}>Stichwörter</label>
    <div className="tokens">{chosen.map(tag=><button type="button" key={tag} onClick={()=>write(chosen.filter(x=>x!==tag),pending)}>{tag} ×</button>)}</div>
    <div className="keyword-entry"><input id={id} list={id+'-options'} value={pending} placeholder="Auswählen oder eingeben"
      onChange={e=>write(chosen,e.target.value)} onKeyDown={e=>{if(e.key==='Enter'){e.preventDefault();add()}}}/>
      <button type="button" disabled={!pending.trim()} onClick={add} aria-label="Stichwort hinzufügen">+</button></div>
    <datalist id={id+'-options'}>{options.filter(x=>!chosen.includes(x)).map(x=><option key={x} value={x}/>)}</datalist>
  </div>
}

function ActivitySelect({items,value='',set,empty,all=false}){
  return <label>Aktivität<select value={value} onChange={e=>set(e.target.value)}>
    <option value="">{empty}</option>
    {items.filter(a=>all||a.enabled||a.id===value).map(a=><option key={a.id} value={a.id}>{a.icon} {a.name}{a.enabled?'':' (inaktiv)'}</option>)}
  </select></label>
}

function Choices({title,options,value='',set,empty='Keine Angabe'}){
  return <label>{title}<select value={value} onChange={e=>set(e.target.value)}>
    <option value="">{empty}</option>{options.map(x=><option key={x}>{x}</option>)}
  </select></label>
}

export function PersonalForm({track,items,tracks,meta,set}){
  const change=k=>v=>set({...meta,[k]:v})
  const selected=items.find(a=>a.id===meta.Aktivität)
  const conditions=tags(meta.Wetter)
  const notes=useRef(null)
  useLayoutEffect(()=>{
    const el=notes.current
    el.style.height='auto'
    el.style.height=el.scrollHeight+4+'px'
  },[meta.Notizen])
  return <div className="personal">
    <label>Trackname<input maxLength={500} placeholder={track.title} value={meta.Trackname||''} onChange={e=>change('Trackname')(e.target.value)}/></label>
    <div className="fields">
      <ActivitySelect items={items} value={meta.Aktivität} empty="Keine Angabe" set={change('Aktivität')}/>
      <Choices title="Tourenform" options={forms} empty={'Automatisch · '+(tour(track,false)||'offen')} value={meta.Tourenform} set={change('Tourenform')}/>
      {(selected?.difficulty!==false||meta.Schwierigkeit)&&<Choices title="Schwierigkeit" options={levels} value={meta.Schwierigkeit} set={change('Schwierigkeit')}/>}
      <div>Bewertung<div className="rating">{[1,2,3,4,5].map(n=><button type="button" aria-label={n+' von 5 Sternen'} aria-pressed={+meta.Bewertung===n}
        key={n} onClick={()=>change('Bewertung')(n===+meta.Bewertung?'':String(n))}>{+meta.Bewertung>=n?'★':'☆'}</button>)}</div></div>
    </div>
    <div>Wetter<div className="tokens">{Object.entries(weather).map(([name,icon])=>
      <button key={name} type="button" aria-pressed={conditions.includes(name)} onClick={()=>change('Wetter')(
        (conditions.includes(name)?conditions.filter(x=>x!==name):[...conditions,name]).join(', '))}>{icon} {name}</button>)}</div></div>
    <Keywords value={meta.Tags} set={change('Tags')} tracks={tracks}/>
    <label>Notizen<textarea ref={notes} rows="3" maxLength={10000} value={meta.Notizen||''} onChange={e=>change('Notizen')(e.target.value)}/></label>
  </div>
}

export function PersonalView({track,items}){
  const meta={...track.meta,Tourenform:tour(track)||'Wird geprüft …'}
  const compact=['Aktivität','Bewertung','Schwierigkeit','Wetter','Tourenform']
  const filled=['Trackname',...compact,'Tags','Notizen'].filter(k=>fields.includes(k)&&meta[k]?.trim())
  const activity=items.find(a=>a.id===meta.Aktivität)
  function render(k,v){
    if(k==='Aktivität')return activity?activity.icon+' '+activity.name:'Unbekannt'
    if(k==='Bewertung')return <span className="stars" aria-label={v+' von 5 Sternen'}>{stars(v)}</span>
    if(k==='Wetter')return <span className="personal-weather">{tags(v).map(x=><span key={x}>{weather[x]} {x}</span>)}</span>
    if(k==='Tags')return <div className="tokens">{tags(v).map(x=><span key={x}>{x}</span>)}</div>
    return v
  }
  return <dl className="personal-summary">{filled.map(k=><div key={k} className={compact.includes(k)?'personal-value':k==='Notizen'?'personal-value personal-wide':'personal-value personal-wide personal-inline'}>
    <dt>{k==='Tags'?'Stichwörter':k}</dt><dd>{render(k,meta[k])}</dd>
  </div>)}</dl>
}

export function PersonalFilters({values,tracks,items,set,localOSM}){
  const change=k=>v=>set({...values,[k]:v})
  return <>
    <div className="pair personal-filters">
    <ActivitySelect items={items} value={values.Aktivität} set={change('Aktivität')} empty="Alle" all/>
    <label>Sterne ab<select aria-label="Mindestbewertung" value={values.rating||''} onChange={e=>change('rating')(e.target.value)}>
      <option value="">Alle</option>{[1,2,3,4,5].map(n=><option key={n} value={n}>{stars(n)}</option>)}
    </select></label>
    {Object.entries({Schwierigkeit:levels,Tourenform:forms,Wetter:Object.keys(weather)}).map(([k,options])=>
      <Choices key={k} title={k} options={options} value={values[k]} set={change(k)} empty="Alle"/>)}
    </div>
    <Keywords value={values.Tags} set={change('Tags')} tracks={tracks}/>
    {tags(values.Tags).length>1&&<label><input type="checkbox" checked={!!values.anyTag} onChange={e=>change('anyTag')(e.target.checked)}/> Mindestens ein Stichwort (ODER)</label>}
    <Choices title="Eigene Angaben" options={['Ohne Aktivität','Ohne Bewertung','Ohne eigenen Tracknamen','Ohne eigene Angaben','Mit Notizen','Bearbeitete Tracks','Unbearbeitete Tracks',...(localOSM?[outsideOSM]:[])]}
      value={values.personal} set={change('personal')} empty="Alle"/>
  </>
}

export function Bulk({list,tracks,items,save,disabled}){
  const dialog=useRef(null)
  const [mode,setMode]=useState('current')
  const [rows,choose]=useState([])
  async function download(){
    lock(true);exportError('')
    try{
      const response=await fetch('/api/export',{method:'POST',headers:{'X-GPX-Action':'1'},
        body:JSON.stringify({ids:[...ids],mode})})
      if(!response.ok)throw Error((await response.json()).detail||'Export fehlgeschlagen.')
      const link=document.createElement('a')
      link.href=URL.createObjectURL(await response.blob())
      link.download=response.headers.get('Content-Disposition')?.match(/filename="([^"]+)"/i)?.[1]||'gpxTracks_Auswahl.zip'
      link.click()
      setTimeout(()=>URL.revokeObjectURL(link.href),60000)
    }catch(e){exportError(e.message)}finally{lock(false)}
  }
  const [ids,select]=useState(new Set())
  const [activity,setActivity]=useState('')
  const [words,setWords]=useState('')
  const [error,warn]=useState('')
  const [exportProblem,exportError]=useState('')
  const [saving,lock]=useState(false)
  function open(){
    choose(list);select(new Set());setMode('current');setActivity('');setWords('');warn('');exportError('')
    dialog.current.showModal()
  }
  async function submit(){
    const meta={}
    if(activity)meta.Aktivität=activity==='-'?'':activity
    if(tags(words).length)meta.Tags=words
    lock(true);warn('')
    try{
      await save({tracks:rows.filter(t=>ids.has(t.id)).map(({id,revision})=>({id,revision})),meta})
      dialog.current.close()
    }catch(e){warn(e.message)}finally{lock(false)}
  }
  return <>
    <button type="button" className="bulk-open" disabled={disabled||!list.length} title="Mehrere Tracks bearbeiten oder exportieren" aria-label="Mehrere Tracks bearbeiten oder exportieren" aria-haspopup="dialog" onClick={open}><Icon name="bulk"/></button>
    <dialog onClose={()=>choose([])} className="bulk bulk-actions-dialog" ref={dialog} aria-label="Mehrere Tracks bearbeiten oder exportieren" onCancel={e=>{if(saving)e.preventDefault()}}>
      <h2>Mehrere Tracks bearbeiten oder exportieren</h2>
      <fieldset disabled={saving}>
        <label><input type="checkbox" checked={!!rows.length&&ids.size===rows.length} onChange={e=>select(new Set(e.target.checked?rows.map(t=>t.id):[]))}/> Alle {rows.length} Treffer auswählen</label>
        <div className="bulk-rows">{rows.map(t=><label key={t.id}><input type="checkbox" checked={ids.has(t.id)} onChange={e=>{
          const next=new Set(ids);if(e.target.checked)next.add(t.id);else next.delete(t.id);select(next)
        }}/> {t.meta.Trackname||t.title} <small>{t.start?.slice(0,10).split('-').reverse().join('.')} {t.activity}</small></label>)}</div>
        <small aria-live="polite">{ids.size} von {rows.length} Tracks ausgewählt</small>
        <div role="region" className="bulk-action" aria-labelledby="bulk-edit-title">
          <h3 id="bulk-edit-title"><Icon name="edit"/> Mehrfachbearbeitung</h3>
          <div className="bulk-action-body">
            <ActivitySelect items={[{id:'-',name:'Zuordnung entfernen',icon:'×',enabled:true},...items]} value={activity} set={setActivity} empty="Unverändert"/>
            <Keywords tracks={tracks} value={words} set={setWords}/>
            <small>Eine gewählte Aktivität ersetzt die bisherige Zuordnung. Stichwörter werden ergänzt.</small>
            {error&&<p role="alert">{error}</p>}
            <div className="bulk-action-buttons">
              <button type="button" className="primary" disabled={!ids.size||!activity&&!tags(words).length} onClick={submit}>{ids.size} {ids.size===1?'Track':'Tracks'} ändern</button>
            </div>
          </div>
        </div>
        <div role="region" className="bulk-action" aria-labelledby="bulk-export-title">
          <h3 id="bulk-export-title"><Icon name="import"/> GPX-Export</h3>
          <div className="bulk-action-body">
            <label>Exportfassung<select value={mode} onChange={e=>setMode(e.target.value)}>
              <option value="current">Aktuelle Fassung</option>
              <option value="waypoints">Aktuell mit persönlichen Wegpunkten</option>
              <option value="visits">Mit Wegpunkten und Besuchsnotizen</option>
              <option value="original">Originaldateien</option>
            </select></label>
            {(mode==='waypoints'||mode==='visits')&&<small>Enthält persönliche Beschreibungen{mode==='visits'?' und Besuchsnotizen':''}. Bitte vor der Weitergabe prüfen.</small>}
            {exportProblem&&<p role="alert">{exportProblem}</p>}
            <div className="bulk-action-buttons">
              <button type="button" className="primary" disabled={!ids.size} onClick={download}><Icon name="import"/> Auswahl als ZIP ({ids.size})</button>
            </div>
          </div>
        </div>
        <footer><button type="button" onClick={()=>dialog.current.close()}>Schließen</button></footer>
      </fieldset>
    </dialog>
  </>
}
