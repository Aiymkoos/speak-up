// Небольшой оригинальный персонаж — декоративный, весь смысл есть в тексте рядом.
export default function SpeakPal({ mood = 'hello', className = '' }) {
  return (
    <div className={`speak-pal speak-pal--${mood} ${className}`} aria-hidden="true">
      <span className="speak-pal__spark speak-pal__spark--one">✦</span>
      <span className="speak-pal__spark speak-pal__spark--two">✳</span>
      <svg viewBox="0 0 180 190" fill="none" xmlns="http://www.w3.org/2000/svg">
        <ellipse cx="90" cy="174" rx="49" ry="7" fill="#123d3b" fillOpacity=".12" />
        <path d="M53 144 L45 163 M127 144 L135 163" stroke="#173c3a" strokeWidth="8" strokeLinecap="round" />
        <path d="M31 87 L13 75 M149 87 L167 70" stroke="#173c3a" strokeWidth="8" strokeLinecap="round" />
        <path d="M29 53C29 32 46 16 67 16H113C134 16 151 32 151 53V112C151 133 134 149 113 149H77L53 165L57 147C40 143 29 129 29 111V53Z" fill="#FFD064" stroke="#173c3a" strokeWidth="5" strokeLinejoin="round" />
        <path d="M49 47C49 36 58 30 69 30" stroke="#fff8df" strokeWidth="6" strokeLinecap="round" />
        <circle cx="70" cy="80" r="5.5" fill="#173c3a" />
        <circle cx="110" cy="80" r="5.5" fill="#173c3a" />
        <path d="M78 99C85 106 96 106 103 99" stroke="#173c3a" strokeWidth="4.5" strokeLinecap="round" />
        <circle cx="55" cy="97" r="7" fill="#ff987f" fillOpacity=".65" />
        <circle cx="125" cy="97" r="7" fill="#ff987f" fillOpacity=".65" />
        <path d="M117 13L123 5M129 17L140 15" stroke="#007a70" strokeWidth="4" strokeLinecap="round" />
      </svg>
    </div>
  )
}
