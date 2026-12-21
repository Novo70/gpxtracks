export const fields=['Trackname','Aktivität','Bewertung','Tourenform','Schwierigkeit','Wetter','Tags','Notizen']

export function hasChanges(editor,active){
  return !!editor&&!!active&&(fields.some(k=>(editor.meta[k]||'')!==(active.meta[k]||''))||
    ['origin','destination'].some(end=>['town','region','country'].some(k=>
      (editor.location_edits[end]?.[k]||'')!==(active.location_edits[end]?.[k]||''))))
}

// A background filter update must not hide an open metadata form.
export function selectedTrack(visible,results,id,editing){
  return visible.find(t=>t.id===id)||(editing?results.find(t=>t.id===id):undefined)
}
