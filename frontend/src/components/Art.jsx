// Рисунки приложения. Все они декоративные: смысл всегда написан словами рядом.
import { memo } from 'react'
import { CITY, HORIZON, SKY, pupil } from '../art/city.js'
import { MODE_ART, modeSide } from '../art/modes.js'
import { placeOf, portrait, scene } from '../art/places.js'

const Svg = memo(function Svg({ box, body, className, fit = 'xMidYMid slice' }) {
  return <svg className={className} viewBox={box} preserveAspectRatio={fit} aria-hidden="true" focusable="false" dangerouslySetInnerHTML={{ __html: body }} />
})

// Время суток меняет небо: утро, день, вечер, ночь.
export const dayPart = (hour = new Date().getHours()) => (hour >= 5 && hour < 9 ? 'morning' : hour < 17 && hour >= 9 ? 'day' : hour >= 17 && hour < 20 ? 'evening' : 'night')

export const CityArt = ({ className = '', time = dayPart(), fit }) => <Svg className={`city-art city-art--${time} ${className}`} box="0 0 1240 600" fit={fit} body={CITY} />
export const Horizon = () => <Svg className="horizon" box="0 0 1440 240" fit="xMidYMax slice" body={HORIZON} />
// wide: полоса с лицом собеседника и тем, что на стойке.
export const Scene = ({ id, emoji, name, mood, wide, className = '' }) => <Svg className={`scene-art ${className}`} box={wide ? '0 62 800 370' : '0 0 800 600'} body={scene(placeOf(id, emoji), name, mood)} />
export const Face = ({ name, mood, className = '' }) => <Svg className={`face ${className}`} box="-66 -76 132 132" body={portrait(name, mood)} />
export const ModeArt = ({ path }) => <Svg className="mode__art" box="0 0 240 150" fit="xMidYMid meet" body={MODE_ART[path]} />
export const ModeSide = ({ path, name, mood = 'smile' }) => <Svg className={`mode-side mode-side${path.replace('/', '--')}`} box="0 0 480 640" fit="xMidYMax meet" body={modeSide(path, name ? portrait(name, mood) : pupil)} />
export const Sky = () => <Svg className="sky-clouds" box="0 0 1440 420" fit="xMidYMin slice" body={SKY} />
export const PupilFace = ({ className = '' }) => <Svg className={`face ${className}`} box="-66 -76 132 132" body={pupil} />
