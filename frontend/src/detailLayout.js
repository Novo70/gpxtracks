export const detailLimits={height:{min:15,max:85,initial:null},width:{min:30,max:70,initial:50}}

export function limitShare(value,axis){
  const {min,max}=detailLimits[axis]
  return Math.max(min,Math.min(max,Math.round(value)))
}

export function dragShare(details,total,start,current,axis){
  return limitShare((details+start-current)*100/total,axis)
}
