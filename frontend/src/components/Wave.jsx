import { useEffect, useRef } from 'react'
import { MicIcon } from './icons.jsx'

const bars = [7,13,21,12,32,52,40,22,46,76,98,68,34,18,46,57,39,19,12,20,36,19,12,26,59,81,48,29,54,94,73,46,21,34,51,28,13,21,11,7]

export default function Wave({stream, active=false}) {
  const root=useRef(null)
  useEffect(()=>{
    if(!stream || !window.AudioContext) return
    let ctx, frame
    try {
      ctx=new AudioContext()
      const analyser=ctx.createAnalyser()
      analyser.fftSize=256
      ctx.createMediaStreamSource(stream).connect(analyser)
      const bins=new Uint8Array(analyser.frequencyBinCount)
      const nodes=root.current.querySelectorAll('i')
      const draw=()=>{
        analyser.getByteFrequencyData(bins)
        nodes.forEach((node,i)=>{node.style.height=(6+bins[i]*0.36)+'%'})
        frame=requestAnimationFrame(draw)
      }
      draw()
    } catch { /* Recording still works without a visual meter. */ }
    return ()=>{ cancelAnimationFrame(frame);ctx?.close() }
  },[stream])
  return <div className={'voice-wave'+(active?' is-live':'')} aria-hidden="true" ref={root}>
    {bars.map((h,i)=><i key={i} style={{height:h+'%',animationDelay:(-i*.117)+'s'}}/>)}
    <span><MicIcon size={32}/></span>
  </div>
}
