import { Face, PupilFace } from './Art.jsx'

// Кто радуется вместе с учеником: собеседник из разговора или сам ученик.
export default function SpeakPal({ name }) {
  return <span className="speak-pal" aria-hidden="true">{name ? <Face name={name} mood="talk" /> : <PupilFace />}</span>
}
