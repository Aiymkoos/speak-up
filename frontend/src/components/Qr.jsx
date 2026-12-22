import qrcode from 'qrcode-generator'

export const joinLink = (classCode, code) => `${window.location.origin}/#/join/${encodeURIComponent(classCode)}${code ? `/${encodeURIComponent(code)}` : ''}`

// QR рисуется в браузере: ссылка с личным кодом никуда не отправляется.
export default function Qr({ text, label }) {
  const qr = qrcode(0, 'M')
  qr.addData(text)
  qr.make()
  const size = qr.getModuleCount()
  let path = ''
  for (let y = 0; y < size; y++) for (let x = 0; x < size; x++) if (qr.isDark(y, x)) path += `M${x} ${y}h1v1h-1z`
  return (
    <svg className="qr" viewBox={`-3 -3 ${size + 6} ${size + 6}`} role="img" aria-label={label || 'QR-код для входа'} shapeRendering="crispEdges">
      <rect x="-3" y="-3" width={size + 6} height={size + 6} fill="#fff" />
      <path d={path} fill="#132226" />
    </svg>
  )
}
