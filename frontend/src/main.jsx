import React from 'react'
import { createRoot } from 'react-dom/client'
import App from './App.jsx'
import 'leaflet/dist/leaflet.css'
import './styles.css'

if(document.querySelector('[data-gpx-share]')){
  history.replaceState(null,'','/gpx/#import')
}

const root = createRoot(document.getElementById('root'))
root.render(<App />)
