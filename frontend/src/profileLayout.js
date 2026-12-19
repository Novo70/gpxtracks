export function profileLayout(width,km,low,high,towns=false){
  const left=54,right=Math.max(left+1,width-16),top=towns?34:10,bottom=top+96
  const x=d=>left+(right-left)*(km?Math.min(1,d/km):0)
  const valid=Number.isFinite(low)&&Number.isFinite(high)
  const y=h=>high===low?top+48:bottom-96*(h-low)/(high-low)
  const heights=!valid?[]:high===low?[low]:Array.from({length:5},(_,i)=>low+(high-low)*i/4)
  const distances=[0]
  if(km>0){
    // Use round steps and reserve room for the exact length at the right edge.
    const raw=km/Math.max(1,Math.floor((right-left)/75))
    const unit=10**Math.floor(Math.log10(raw))
    const step=[1,2,2.5,5,10].find(v=>v*unit>=raw)*unit
    for(let d=step;d<km&&x(d)<right-95;d+=step)distances.push(d)
    distances.push(km)
  }
  return {left,right,top,bottom,x,y,heights,distances,km,low,high}
}
