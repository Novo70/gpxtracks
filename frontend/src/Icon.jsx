import React from 'react'
const paths={
  trash:'M3 6h18M9 6V3h6v3M5 6l1 15h12l1-15M10 10v7m4-7v7',
  back:'M20 12H4m7-7-7 7 7 7',
  import:'M12 3v12m-5-5 5 5 5-5M4 15v5h16v-5',
  dienste:'M3 5l6-2 6 2 6-2v16l-6 2-6-2-6 2zM9 3v16m6-14v16',
  sicherung:'M4 6q8-6 16 0v12q-8 6-16 0zM4 6q8 6 16 0M4 12q8 6 16 0',
  protokoll:'M5 3h14v18H5zM9 8h6M9 12h6M9 16h4',
  einstellungen:'M3 7h5m4 0h9M3 17h10m4 0h4M8 5h4v4H8zM13 15h4v4h-4z',
  fit:'M4 9V4h5m6 0h5v5M4 15v5h5m6 0h5v-5M8 12h8m-4-4v8',
  full:'M3 9V3h6m6 0h6v6M3 15v6h6m6 0h6v-6',
  shrink:'M9 3v6H3m12-6v6h6M9 21v-6H3m12 6v-6h6',
  split:'M3 4h18v16H3zM12 4v16',
  side:'M3 4h18v16H3zM9 4v16',
  wegpunkte:'M12 22S4 14 4 9a8 8 0 1 1 16 0c0 5-8 13-8 13zM9 9a3 3 0 1 0 6 0 3 3 0 1 0-6 0',
  poi:'M12 22S4 14 4 9a8 8 0 1 1 16 0c0 5-8 13-8 13zM12 6a3 3 0 1 0 0 6 3 3 0 1 0 0-6',
  arrows:'M3 6l6 6-6 6m10-12 6 6-6 6',
  layers:'M2 8l10-5 10 5-10 5zM2 12l10 5 10-5M2 16l10 5 10-5',
  bulk:'M3 6l2 2 4-4M12 6h9M3 12l2 2 4-4M12 12h9M3 18l2 2 4-4M12 18h9',
  edit:'M4 16L17 3l4 4L8 20l-5 1z M14 6l4 4',
  route:'M5 8a3 3 0 1 0 0-6 3 3 0 1 0 0 6M5 8v4h14v4M19 22a3 3 0 1 0 0-6 3 3 0 1 0 0 6',
  loop:'M20 11a8 8 0 1 0-2 7M21 5l-1 6-6-2',
  straight:'M3 12h18m-6-6 6 6-6 6',
  up:'M3 19L19 3M7 3h12v12',
  clock:'M12 3a9 9 0 1 0 0 18 9 9 0 1 0 0-18M12 7v5l4 2',
  filter:'M3 5h18l-7 8v6l-4 2v-8z'
}
export default function Icon({name,label}){
  return <svg className="ui-icon" viewBox="0 0 24 24" aria-hidden={!label} aria-label={label} role={label?'img':undefined}>
    {label&&<title>{label}</title>}<path d={paths[name]}/>
  </svg>
}
