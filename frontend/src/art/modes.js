// Картинки режимов на главной: поле 240×150.
import { C, E, G, L, P, PEOPLE, PUPIL, R, T, fir, light, many, peak, person, shade } from './draw.js'

const word = (x, y, w, text, fill, ink = '#fff', turn = 0) => G(x, y, `<g class="float" style="animation-delay:-${(x % 7) * 0.6}s"><g transform="rotate(${turn})">${R(3, 5, w, 38, '#06222e', 12, 'opacity=".18"')}${R(0, 0, w, 38, fill, 12)}${light(`M12 4H${w - 12}C${w - 6} 4 ${w - 4} 8 ${w - 4} 11H4C4 8 6 4 12 4Z`, 0.22)}${T(w / 2, 26, text, 18, ink, 'translate="no"')}</g></g>`)
const bubble = (x, y, w, h, fill, tail) => G(x, y, R(3, 4, w, h, '#06222e', 14, 'opacity=".15"') + R(0, 0, w, h, fill, 14) + P(tail < 0 ? `M14 ${h - 4}L6 ${h + 14}L34 ${h - 2}Z` : `M${w - 14} ${h - 4}L${w - 6} ${h + 14}L${w - 34} ${h - 2}Z`, fill))
const lines = (x, y, list, c) => list.map((w, i) => R(x, y + i * 11, w, 5, c, 3)).join('')
const PAL = { skin: '#f8d3b6', hair: '#e2ac4d', brow: '#b9812c', eyes: '#3f6b86', back: 'tail', front: 'part', wear: 'tee', shirt: '#0b6e82' }

export const MODE_ART = {
  '/construct': word(16, 16, 46, 'I', '#0b6e82', '#fff', -4) + word(76, 24, 78, 'went', '#d8332a', '#fff', 3) + word(24, 78, 122, 'to the shop', '#2f8f68', '#fff', -2) + `<g opacity=".9">${R(158, 84, 72, 38, 'none', 12, 'stroke="#0b3440" stroke-width="2.5" stroke-dasharray="6 6"')}</g>` + word(168, 28, 104, 'yesterday', '#fff', '#0b3440', 8) + `<g class="cursor">${P('M206 74L206 98L213 92L219 104L224 101L218 90L227 89Z', '#0b3440', 'stroke="#fff" stroke-width="2"')}</g>`,
  '/dialog': G(62, 92, person({ ...PEOPLE.Tom, mood: 'talk' }), 0.62) + G(184, 98, person(PUPIL), 0.56) + bubble(88, 8, 64, 36, '#fff', -1) + lines(100, 20, [40, 26], '#0b6e82') + bubble(112, 56, 46, 28, '#d8332a', 1) + lines(121, 66, [28], '#fff'),
  '/rapid': E(122, 140, 70, 8, '#06222e', 'opacity=".16"') + R(110, 4, 24, 16, '#0b3440', 5) + G(172, 36, `<g transform="rotate(42)">${R(-9, -7, 18, 14, '#0b3440', 4)}</g>`) + C(122, 78, 58, '#0b3440') + C(122, 78, 49, '#fff') + P('M122 78V35A43 43 0 0 1 163 92Z', '#d8332a') + many(12, (i) => `<g transform="rotate(${i * 30} 122 78)">${R(120.5, 33, 3, i % 3 ? 5 : 10, '#0b3440', 1)}</g>`) + `<g class="hand">${L('M122 78L150 58', '#0b3440', 6)}</g>` + C(122, 78, 7, '#0b3440') + shade('M158 32A58 58 0 0 1 122 136A80 80 0 0 0 158 32Z', 0.14) + `<g class="rush">${L('M20 58H50M10 78H46M22 98H50', '#0b3440', 6, 'opacity=".55"')}</g>`,
  '/pair': G(74, 84, person({ ...PAL, mood: 'talk' }), 0.68) + G(172, 90, person({ ...PEOPLE.Ben, wear: 'hoodie', shirt: '#f2b632' }), 0.66) + bubble(96, 4, 52, 28, '#fff', -1) + many(3, (i) => C(110 + i * 12, 18, 4, '#0b6e82', `class="talk-dot" style="animation-delay:${i * 0.18}s"`)),
  '/sounds': many(3, (i) => `<g class="wave-arc" style="animation-delay:${i * 0.25}s">` + L(`M${152 + i * 22} ${54 - i * 12}C${168 + i * 26} ${66 - i * 4} ${168 + i * 26} ${84 + i * 4} ${152 + i * 22} ${96 + i * 12}`, '#0b3440', 7, `opacity="${0.85 - i * 0.24}"`) + '</g>') + many(3, (i) => `<g class="wave-arc" style="animation-delay:${i * 0.25}s">` + L(`M${88 - i * 22} ${54 - i * 12}C${72 - i * 26} ${66 - i * 4} ${72 - i * 26} ${84 + i * 4} ${88 - i * 22} ${96 + i * 12}`, '#0b3440', 7, `opacity="${0.85 - i * 0.24}"`) + '</g>') + R(97, 8, 46, 88, '#d8332a', 23) + shade('M126 9C137 12 143 20 143 31V73C143 84 137 93 126 95C134 70 134 34 126 9Z', 0.18) + light('M104 30C104 20 110 15 116 14V40H104Z', 0.4) + L('M104 48H136M104 60H136M104 72H136', '#a3211a', 3) + L('M86 66C86 122 154 122 154 66M120 108V134', '#0b3440', 6) + R(94, 132, 52, 9, '#0b3440', 4),
}

// Высокая картинка сбоку на ноутбуке, поле 480×640: сверху рисунок режима, снизу герой на фоне гор.
// Холмы шире поля, чтобы закрыть панель любой ширины.
const HILL = [['#7fa9c4', '#5f8cab', '#93b9cf'], ['#5d8cab', '#446f90', '#7ba5bf']]
export const modeSide = (path, hero) => peak(40, 376, 300, 260, 640, HILL[0], 0.36) + peak(430, 352, 280, 320, 640, HILL[0], 0.36) + peak(250, 430, 260, 260, 650, HILL[1], 0.3)
  + P('M-600 560C-300 500 60 540 240 548S700 500 1080 556V660H-600Z', '#3f9a72') + many(26, (i) => fir(-560 + i * 62, 572 - (i % 3) * 7, 0.7 + (i % 3) * 0.14, i % 2 ? '#1d6b55' : '#2a7f65'))
  + G(54, 44, MODE_ART[path], 1.55) + `<g class="host">${G(240, 462, hero, 1.6)}</g>`
