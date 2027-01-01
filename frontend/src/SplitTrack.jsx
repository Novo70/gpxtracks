import React from 'react'

export default function SplitTrack({preview,title,activities,duration,close,confirm}){
  function submit(e){
    e.preventDefault()
    const form=new FormData(e.currentTarget)
    const details=key=>({name:form.get(key),activity:form.get(key+'Activity')})
    confirm({first:details('first'),second:details('second')})
  }
  return <form onSubmit={submit} className="te-split">
    <h2>Track teilen</h2>
    <p>Segment {preview.segment+1}, Punkt {preview.point+1} wird Ziel und Start der beiden Tracks.</p>
    {['first','second'].map((key,i)=>{
      const part=preview[key]
      const activity=i?'':preview.activity
      return <fieldset key={key}>
        <legend>Teil {i+1} · {part.km.toLocaleString('de-DE',{maximumFractionDigits:2})} km · {duration(part)}</legend>
        <label>Trackname<input required maxLength={500} pattern=".*\S.*" name={key}
          defaultValue={i?title.slice(0,490)+' – Teil 2':title.slice(0,500)}/></label>
        <label>Aktivität<select name={key+'Activity'} defaultValue={activity}>
          <option value="">Ohne Aktivität</option>
          {activities.filter(a=>a.enabled||a.id===activity).map(a=>
            <option key={a.id} value={a.id}>{a.name}</option>)}
        </select></label>
      </fieldset>
    })}
    <p>Eigene Angaben bleiben bei Teil 1. Wegpunkte samt Besuchsnotizen werden dem näheren Teil zugeordnet.</p>
    <small>Das vollständige Original bleibt bei Teil 1. Beim Rückgängigmachen oder Zurücksetzen bleibt Teil 2 als eigener Track erhalten.</small>
    <div><button type="button" onClick={close}>Zurück zum Editor</button>
      <button className="primary">Track teilen</button></div>
  </form>
}
