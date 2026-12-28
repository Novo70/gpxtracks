import { defineConfig } from 'vite'
import react from '@vitejs/plugin-react'
import { readFile, writeFile } from 'node:fs/promises'
import { resolve } from 'node:path'

// MapLibre's nested dist/package.json omits version and license.
// Vite picks up that manifest when generating its license list.
function mapLibreLicense(){
  return {
    name: 'maplibre-license-metadata',
    apply: 'build',
    async writeBundle(options){
      const pkg=JSON.parse(await readFile(new URL('./node_modules/maplibre-gl/package.json',import.meta.url),'utf8'))
      const path=resolve(options.dir,'THIRD-PARTY.md')
      const text=await readFile(path,'utf8')
      const heading='## maplibre-gl - '+pkg.version+' ('+pkg.license+')'
      const corrected=text.replace(/^## maplibre-gl - 0\.0\.0$/m,heading)
      if(!corrected.includes(heading))throw Error('MapLibre-Lizenzangabe prüfen')
      if(corrected!==text)await writeFile(path,corrected,'utf8')
    }
  }
}

export default defineConfig({
  plugins: [react(), mapLibreLicense()],
  base: '/gpx/',
  server: { host: true, port: 5173 },
  build: { outDir: 'dist', license: { fileName: 'THIRD-PARTY.md' } }
})
