// Кирпичики рисунков: каждая функция возвращает кусок SVG строкой. Свет везде падает слева сверху.
export const P = (d, fill, more = '') => `<path d="${d}" fill="${fill}" ${more}/>`
export const L = (d, color, width = 3, more = '') => `<path d="${d}" fill="none" stroke="${color}" stroke-width="${width}" stroke-linecap="round" stroke-linejoin="round" ${more}/>`
export const R = (x, y, w, h, fill, rx = 0, more = '') => `<rect x="${x}" y="${y}" width="${w}" height="${h}" rx="${rx}" fill="${fill}" ${more}/>`
export const C = (x, y, r, fill, more = '') => `<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" ${more}/>`
export const E = (x, y, rx, ry, fill, more = '') => `<ellipse cx="${x}" cy="${y}" rx="${rx}" ry="${ry}" fill="${fill}" ${more}/>`
export const G = (x, y, body, scale = 1, more = '') => `<g transform="translate(${x} ${y}) scale(${scale})" ${more}>${body}</g>`
export const T = (x, y, text, size, fill, more = '') => `<text x="${x}" y="${y}" font-size="${size}" fill="${fill}" text-anchor="middle" font-weight="800" font-family="Golos Text,Segoe UI,sans-serif" ${more}>${text}</text>`
export const many = (n, draw) => Array.from({ length: n }, (_, i) => draw(i)).join('')
export const shade = (d, opacity = 0.12) => P(d, '#06222e', `opacity="${opacity}"`)
export const light = (d, opacity = 0.25) => P(d, '#fff', `opacity="${opacity}"`)

// ---------- люди ----------
const hairBack = {
  long: (c) => P('M-46-6C-56-66 56-66 46-6C50 34 62 58 52 100C24 112-24 112-52 100C-62 58-50 34-46-6Z', c),
  bob: (c) => P('M-45-6C-56-64 56-64 45-6C48 20 56 34 48 52C28 60-28 60-48 52C-56 34-48 20-45-6Z', c),
  bun: (c) => C(0, -60, 21, c) + light('M-13-68C-8-77 4-78 10-73C2-73-6-70-13-68Z') + P('M-43 0C-50-60 50-60 43 0C40 26-40 26-43 0Z', c),
  tail: (c) => P('M30-42C78-52 82 14 62 60C58 34 56 0 34-10Z', c) + shade('M52-34C74-24 74 26 62 60C60 30 62-6 52-34Z', 0.18) + P('M-42 0C-50-60 50-60 42 0Z', c),
  braids: (c) => P('M-44 0C-52-62 52-62 44 0C40 24-40 24-44 0Z', c) + [-1, 1].map((s) => many(5, (i) => E(s * (47 + i * 1.5), 26 + i * 19, 11 - i, 12, c) + E(s * (45 + i * 1.5), 22 + i * 19, 4, 6, '#fff', 'opacity=".12"')) + R(s * 54 - 6, 114, 12, 7, '#d8332a', 3)).join(''),
}
const hairFront = {
  part: (c) => P('M-42 6C-52-66 52-66 42 6C38-8 27-20 14-34C-2-14-26-8-34-6C-39-4-41 0-42 6Z', c) + L('M8-43C-6-26-22-18-34-14', '#fff', 3, 'opacity=".2"'),
  short: (c) => P('M-41 0C-53-46-24-64 4-58C36-62 53-34 41 0C39-12 35-18 30-25C12-17-10-20-25-30C-31-20-38-12-41 0Z', c) + L('M-28-42C-16-52 2-52 16-48', '#fff', 4, 'opacity=".18"'),
  quiff: (c) => P('M-40 0C-48-26-42-44-30-48C-26-70 24-76 38-52C48-40 46-18 40 0C38-14 34-22 30-28C10-30-6-32-20-38C-32-28-37-14-40 0Z', c) + L('M-16-52C0-60 16-60 28-50', '#fff', 4, 'opacity=".18"'),
  curls: (c) => [[-36, -20, 15], [-30, -40, 17], [-12, -52, 18], [10, -54, 18], [29, -42, 17], [37, -21, 15], [-12, -36, 14], [10, -37, 14], [26, -30, 11], [-27, -29, 11]].map(([x, y, r]) => C(x, y, r, c)).join('') + [[-32, -44], [-12, -58], [10, -60], [28, -48]].map(([x, y]) => L(`M${x - 6} ${y}Q${x} ${y - 6} ${x + 6} ${y - 1}`, '#fff', 3, 'opacity=".18"')).join(''),
  sides: (c) => P('M-42 6C-50-24-38-42-28-46C-34-30-34-12-36 6ZM42 6C50-24 38-42 28-46C34-30 34-12 36 6Z', c) + P('M-28-44C-14-58 16-58 28-44C12-50-12-50-28-44Z', c),
  fringe: (c) => P('M-43 8C-54-66 54-66 43 8C40-4 38-12 34-18C12-24-12-24-34-18C-38-12-40-4-43 8Z', c) + L('M-26-42C-8-50 10-50 26-42', '#fff', 4, 'opacity=".2"') + L('M-14-22V-32M4-23V-34M20-22V-30', '#000', 2, 'opacity=".14"'),
}
const body = 'M-94 200C-96 118-66 90-22 78H22C66 90 96 118 94 200Z'
const folds = shade('M34 82C70 92 96 118 94 200H56C62 150 54 108 34 82Z', 0.14) + L('M-60 200C-62 172-60 152-54 138M60 200C62 172 60 152 54 138', '#06222e', 3, 'opacity=".22"')
const collar = (c = '#fff') => P('M-22 74L-32 84L-8 112L0 92L8 112L32 84L22 74L0 92Z', c) + L('M-8 112L0 92L8 112', '#06222e', 1.5, 'opacity=".2"')
const clothes = {
  tee: (c) => P(body, c) + folds + L('M-24 79C-16 98 16 98 24 79', '#06222e', 4, 'opacity=".2"'),
  stripes: (c) => P(body, '#fff') + [104, 124, 144, 164, 184].map((y, i) => P(`M${-76 - i * 5} ${y}H${76 + i * 5}V${y + 9}H${-77 - i * 5}Z`, c)).join('') + folds + L('M-24 79C-16 98 16 98 24 79', c, 5),
  hoodie: (c) => P('M-46 92C-46 62 46 62 46 92C30 108-30 108-46 92Z', c) + shade('M-46 92C-46 62 46 62 46 92C30 108-30 108-46 92Z', 0.18) + P(body, c) + folds + P('M-34 82C-20 112 20 112 34 82C26 76-26 76-34 82Z', '#fff', 'opacity=".9"') + P(body, c, 'style="clip-path:inset(38% 0 0 0)"') + L('M-14 104V136M14 104V130', '#fff', 4),
  shirt: (c) => P(body, c) + folds + collar() + L('M0 112V200', '#06222e', 1.5, 'opacity=".25"') + [128, 152, 176].map((y) => C(0, y, 2.6, '#06222e', 'opacity=".35"')).join(''),
  suit: (c, o) => P(body, c) + P('M-20 78H20L8 200H-8Z', '#fff') + P('M-7 96L0 90L7 96L4 108L10 170L0 184L-10 170L-4 108Z', o.accent || '#d8332a') + P('M-22 76L-46 88L-14 162L-4 200H-94C-96 118-66 90-22 76ZM22 76L46 88L14 162L4 200H94C96 118 66 90 22 76Z', c) + folds + P('M-22 76L-44 90L-34 112L-42 118L-6 190C-8 150-14 110-22 76ZM22 76L44 90L34 112L42 118L6 190C8 150 14 110 22 76Z', c) + shade('M-22 76L-44 90L-34 112L-42 118L-6 190C-8 150-14 110-22 76ZM22 76L44 90L34 112L42 118L6 190C8 150 14 110 22 76Z', 0.16) + collar(),
  uniform: (c, o) => clothes.suit(c, o) + P('M-20 78C-10 96 10 96 20 78L26 90C12 108-12 108-26 90Z', '#d8332a') + P('M8 98L30 128L14 134L2 102Z', '#d8332a') + shade('M8 98L30 128L22 131Z', 0.2) + P('M-60 128L-46 124L-32 128L-46 134Z', '#f2b632') + R(36, 126, 26, 10, '#fff', 2),
  apron: (c, o) => P(body, c) + folds + collar(c === '#fff' ? '#f1f4f4' : '#fff') + P('M-44 128H44C46 150 54 170 56 200H-56C-54 170-46 150-44 128Z', o.accent || '#0b6e82') + L('M-40 130L-26 82M40 130L26 82', o.accent || '#0b6e82', 9) + shade('M22 128H44C46 150 54 170 56 200H30C32 172 28 148 22 128Z', 0.16) + R(-20, 154, 40, 28, '#fff', 5, 'opacity=".16"') + R(-36, 138, 26, 11, '#fff', 3) + L('M-31 143.500H-16', '#0b3440', 2, 'opacity=".5"'),
  chef: () => P(body, '#fff') + folds + P('M-24 76L-36 88L-10 104L0 94L10 104L36 88L24 76L0 90Z', '#eef3f4') + P('M-18 100H40V200H-18Z', '#f5f8f8') + L('M-18 102V200', '#06222e', 2, 'opacity=".18"') + [120, 146, 172].map((y) => C(-6, y, 4, '#d8332a') + C(28, y, 4, '#d8332a')).join('') + P('M-26 80C-10 102 10 102 26 80L20 74C8 88-8 88-20 74Z', '#d8332a'),
  track: (c) => P(body, c) + folds + P('M-24 76C-34 70-34 88-26 96L0 108L26 96C34 88 34 70 24 76L0 92Z', c) + shade('M-24 76C-34 70-34 88-26 96L0 108L26 96C34 88 34 70 24 76L0 92Z', 0.2) + L('M0 106V200', '#fff', 3) + L('M-54 96C-76 112-84 150-84 200M54 96C76 112 84 150 84 200', '#fff', 6) + L('M-18 86C-14 132-6 142 0 146C6 142 14 132 18 86', '#f2b632', 3) + R(-9, 144, 20, 12, '#f2b632', 5) + C(-3, 153, 7, '#f2b632') + C(-3, 153, 3, '#8a5a00'),
}
const mouths = {
  smile: () => P('M-15 24C-8 36 8 36 15 24C8 28-8 28-15 24Z', '#8c2430') + P('M-11 26.500C-4 29 4 29 11 26.500C6 31-6 31-11 26.500Z', '#fff'),
  talk: () => `<g class="mouth">${P('M-14 22C-8 20 8 20 14 22C14 40-14 40-14 22Z', '#7a1420')}${P('M-11 22.500H11C10 27-10 27-11 22.500Z', '#fff')}${P('M-8 33C-4 29 4 29 8 33C5 36-5 36-8 33Z', '#ef7f7a')}</g>`,
}
const extras = {
  glasses: () => `<g fill="#fff" fill-opacity=".22" stroke="#2b2320" stroke-width="3"><rect x="-30" y="-9" width="25" height="21" rx="8"/><rect x="5" y="-9" width="25" height="21" rx="8"/><path d="M-5 0Q0-4 5 0M-30-2L-39-5M30-2L39-5" fill="none"/></g>`,
  moustache: (o) => P('M0 15C-8 11-20 15-23 23C-14 24-6 24 0 20C6 24 14 24 23 23C20 15 8 11 0 15Z', o.hair),
  beard: (o) => P('M-38 6C-36 40-20 54 0 55C20 54 36 40 38 6C33 18 26 16 20 14C10 10-10 10-20 14C-26 16-33 18-38 6Z', o.hair) + P('M-15 24C-8 35 8 35 15 24C8 27-8 27-15 24Z', '#fff'),
  headset: () => L('M-43 4C-52-70 52-70 43 4', '#17313a', 8) + R(-52, -10, 14, 32, '#d8332a', 7) + R(38, -10, 14, 32, '#d8332a', 7) + light('M-50-4H-46V14H-50Z', 0.4),
  mic: () => L('M-45 18C-44 36-30 40-18 38', '#17313a', 4) + E(-15, 37, 6, 4.5, '#17313a'),
  toque: () => P('M-40-28C-74-34-66-82-34-76C-28-104 28-104 34-76C66-82 74-34 40-28Z', '#fff') + shade('M34-76C66-82 74-34 40-28H16C36-42 40-62 34-76Z', 0.1) + L('M-14-46V-66M8-46V-70', '#06222e', 3, 'opacity=".12"') + P('M-40-46H40V-22C20-28-20-28-40-22Z', '#f3f6f6') + shade('M-40-28C-20-34 20-34 40-28V-22C20-28-20-28-40-22Z', 0.1),
  cap: (o) => P('M-42-16C-46-66 46-66 42-16C16-26-16-26-42-16Z', o.accent || '#d8332a') + P('M-42-18C-16-30 30-30 62-14C44-8 8-16-42-14Z', o.accent || '#d8332a') + shade('M-42-18C-16-30 30-30 62-14C44-8 8-16-42-14Z', 0.22) + C(0, -53, 4, '#fff', 'opacity=".6"'),
  earrings: () => C(-41, 21, 4, '#f2b632') + C(41, 21, 4, '#f2b632'),
  bow: () => P('M22-46L44-60L42-36ZM22-46L4-60L6-34Z', '#d8332a') + C(23, -46, 6, '#a3211a'),
}

// Человек по пояс, центр головы в точке 0,0; высота от -65 до 200.
export function person(o) {
  const { skin, hair, wear = 'tee', shirt = '#d8332a', back, front = 'short', add = [], mood = 'smile' } = o
  const eye = (x) => `<g class="eye">${E(x, 2, 7.500, 8, '#fff')}${C(x + 0.500, 3, 5.200, o.eyes || '#4a2c1c')}${C(x + 0.500, 3, 2.600, '#120c0a')}${C(x + 2.200, 0.800, 1.700, '#fff')}</g>${L(`M${x - 8}-1.500C${x - 5}-8 ${x + 5}-8 ${x + 8}-1.500`, '#2b1c17', 2.600)}`
  return (back ? hairBack[back](hair) + (back === 'long' ? shade('M-46 30H46C50 60 54 80 50 98C24 110-24 110-50 98C-54 80-50 60-46 30Z', 0.2) : '') : '')
    + '<g transform="translate(0 -11)">' + clothes[wear](shirt, o)
    + P('M-17 34H17V76C9 92-9 92-17 76Z', skin) + shade('M-17 44C-6 58 8 58 17 44V60C6 72-8 70-17 62Z', 0.18)
    + (wear === 'shirt' || wear === 'suit' || wear === 'uniform' || wear === 'apron' ? P('M-22 74L-32 84L-8 112L0 92L8 112L32 84L22 74L0 92Z', wear === 'uniform' ? '#d8332a' : '#fff') + shade('M0 92L8 112L32 84L22 74Z', 0.08) : '') + '</g>'
    + E(-40, 7, 8, 11, skin) + E(40, 7, 8, 11, skin) + shade('M37 0C44 0 45 14 38 16Z', 0.16) + L('M-43 3Q-38 6-42 12', '#06222e', 2, 'opacity=".2"')
    + P('M-38-8C-40-52 40-52 38-8C40 20 24 47 0 48C-24 47-40 20-38-8Z', skin)
    + shade('M38-8C40 20 24 47 0 48C20 38 30 12 28-26C34-22 37-16 38-8Z', 0.1)
    + E(-23, 18, 8, 5.500, '#e8553f', 'opacity=".26"') + E(23, 18, 8, 5.500, '#e8553f', 'opacity=".26"')
    + eye(-16) + eye(16)
    + L('M-25-13C-20-18-13-18-8-14M8-14C13-18 20-18 25-13', o.brow || hair, 4)
    + L('M1 6C4 11 4 14-1 15', '#06222e', 2.600, 'opacity=".28"')
    + (add.includes('beard') ? '' : mouths[mood]())
    + (add.includes('beard') ? extras.beard(o) : '')
    + hairFront[front](hair)
    + add.filter((x) => x !== 'beard').map((x) => extras[x](o)).join('')
}

export const PEOPLE = {
  Emma: { skin: '#f8d3b6', hair: '#b04a22', eyes: '#3d7a52', back: 'long', front: 'part', wear: 'stripes', shirt: '#0b6e82', add: ['bow'] },
  Tom: { skin: '#c98a5e', hair: '#2b1c17', front: 'curls', wear: 'apron', shirt: '#fff', accent: '#0b6e82' },
  'Mr. Brown': { skin: '#f0c5a2', hair: '#8b8781', brow: '#77736d', eyes: '#3f6b86', front: 'sides', wear: 'suit', shirt: '#6b4a34', accent: '#0b6e82', add: ['moustache', 'glasses'] },
  Lucy: { skin: '#8a5636', hair: '#1d1512', back: 'bun', front: 'fringe', wear: 'shirt', shirt: '#f2b632', add: ['earrings'] },
  Jack: { skin: '#f3c9a5', hair: '#c4782c', eyes: '#3f6b86', front: 'quiff', wear: 'hoodie', shirt: '#2f8f68', add: ['beard'] },
  Sarah: { skin: '#f1c6a4', hair: '#5a3320', back: 'bun', front: 'part', wear: 'uniform', shirt: '#0b4b5c', accent: '#f2b632' },
  Max: { skin: '#eebd95', hair: '#3a2418', front: 'quiff', wear: 'hoodie', shirt: '#5b63c9', add: ['headset', 'mic'] },
  Lily: { skin: '#f8d3b6', hair: '#e2ac4d', brow: '#b9812c', eyes: '#3f6b86', back: 'braids', front: 'fringe', wear: 'tee', shirt: '#2f8f68' },
  'Chef Anna': { skin: '#f1c6a4', hair: '#6b3a22', back: 'bob', front: 'part', wear: 'chef', add: ['toque'] },
  'Coach Dan': { skin: '#a8693f', hair: '#1d1512', front: 'short', wear: 'track', shirt: '#0b6e82', add: ['cap'], accent: '#d8332a' },
  Sara: { skin: '#e3ab7e', hair: '#241814', back: 'bob', front: 'fringe', wear: 'stripes', shirt: '#d8332a', add: ['headset'] },
  Ben: { skin: '#f3c9a5', hair: '#7a3f1c', front: 'curls', wear: 'shirt', shirt: '#3d6fa8', add: ['glasses'] },
  Aliya: { skin: '#eebd95', hair: '#17110f', back: 'braids', front: 'part', wear: 'shirt', shirt: '#d8332a', add: ['earrings'] },
}
export const PUPIL = { skin: '#eebd95', hair: '#17110f', front: 'short', wear: 'hoodie', shirt: '#d8332a' }

// ---------- природа и город ----------
export const cloud = (x, y, s = 1, o = 0.95) => G(x, y, P('M-62 14C-70-4-46-16-34-8C-28-30 8-32 14-12C28-24 52-12 46 4C64 4 64 20 50 20H-52C-58 20-62 18-62 14Z', '#fff') + P('M-60 16C-30 10 20 12 58 14C58 18 54 20 50 20H-52C-56 20-59 19-60 16Z', '#a9cfe0', 'opacity=".5"'), s, `opacity="${o}"`)
export const fir = (x, y, s = 1, c = '#1f7058') => G(x, y, R(-3, -10, 6, 12, '#6b4428') + P('M0-78L18-46H9L25-24H12L30-6H-30L-12-24H-25L-9-46H-18Z', c) + shade('M0-78L18-46H9L25-24H12L30-6H4L2-46Z', 0.2) + light('M0-78L-18-46H-9L-14-39L-3-60Z', 0.14), s)
export const tree = (x, y, s = 1, fruit = false, c = ['#2f9a6d', '#238059', '#55b888']) => G(x, y, E(8, 1, 40, 7, '#06222e', 'opacity=".16"') + P('M-6 0C-4-20-5-34-8-50H8C5-34 5-18 8 0Z', '#7a4f30') + shade('M2 0C3-20 3-34 4-50H8C5-34 5-18 8 0Z', 0.25) + L('M0-34L16-52M0-28L-14-46', '#7a4f30', 5) + C(20, -62, 27, c[1]) + C(-22, -62, 26, c[0]) + C(0, -84, 31, c[0]) + C(14, -80, 23, c[1], 'opacity=".55"') + C(-16, -94, 12, c[2], 'opacity=".7"') + C(-34, -70, 9, c[2], 'opacity=".7"') + E(4, -54, 30, 12, c[1]) + (fruit ? [[-26, -58], [-8, -72], [12, -90], [24, -64], [4, -52], [-14, -98], [34, -74]].map(([a, b]) => C(a, b, 5, '#d8332a') + C(a - 1.500, b - 1.500, 1.600, '#fff', 'opacity=".7"')).join('') : ''), s)
export const bush = (x, y, s = 1, flowers = '') => G(x, y, E(0, 0, 40, 5, '#06222e', 'opacity=".14"') + P('M-38 0C-46-18-28-28-20-20C-16-36 10-36 14-22C26-30 44-16 36 0Z', '#2f9a6d') + shade('M14-22C26-30 44-16 36 0H8C22-6 20-16 14-22Z', 0.16) + (flowers ? [[-26, -10], [-12, -20], [2, -12], [16, -18], [26, -8], [-4, -26]].map(([a, b]) => C(a, b, 4, flowers) + C(a, b, 1.500, '#fff')).join('') : ''), s)
export const lamp = (x, y, s = 1) => G(x, y, P('M-7 0H7L4-10H-4Z', '#17313a') + L('M0-8V-116', '#17313a', 5) + L('M0-112C0-126 22-128 24-116', '#17313a', 4) + P('M14-116H34L30-106H18Z', '#17313a') + P('M18-106H30L28-101H20Z', '#ffe9a8'), s)

const lerp = (a, b, k) => a + (b - a) * k
// Гора: освещённый и теневой склон, рёбра и снег с рваным краем.
export function peak(x, y, left, right, base, [sun, dark, rib], snow = 0.4) {
  const h = base - y
  const at = (w, k, j = 0) => `${(x + w * k + j).toFixed(1)} ${(y + h * k).toFixed(1)}`
  const ridge = [[6, 0.18], [-8, 0.34], [10, 0.56], [-6, 0.78], [12, 1]].map(([j, k]) => `${x + j * (h / 260)} ${(y + h * k).toFixed(1)}`)
  const lit = `M${x} ${y}L${at(-left, 0.22, 6)}L${at(-left, 0.4, -8)}L${at(-left, 0.66, 8)}L${at(-left, 1)}L${ridge[4]}L${ridge[3]}L${ridge[2]}L${ridge[1]}L${ridge[0]}Z`
  const dim = `M${x} ${y}L${at(right, 0.24, -5)}L${at(right, 0.45, 8)}L${at(right, 0.7, -8)}L${at(right, 1)}L${ridge[4]}L${ridge[3]}L${ridge[2]}L${ridge[1]}L${ridge[0]}Z`
  const k = snow
  const zig = (w, side) => {
    const n = 6
    const cut = [0.78, 1.16, 0.7, 1.04, 0.82, 1.2, 0.9]
    let d = `M${x} ${y}L${at(w, k * 0.55, side * 5)}L${at(w, k)}`
    for (let i = 1; i <= n; i += 1) d += `L${(lerp(x + w * k, x, i / n)).toFixed(1)} ${(y + h * (k * cut[(i + Math.round(x)) % 7])).toFixed(1)}`
    return `${d}Z`
  }
  return P(lit, sun) + P(dim, dark)
    + P(`M${at(-left, 0.4, -8)}L${lerp(x - left * 0.4, x, 0.5)} ${y + h * 0.62}L${lerp(x - left * 0.7, x, 0.2)} ${base}L${x - left * 0.86} ${base}Z`, rib, 'opacity=".5"')
    + P(`M${at(right, 0.3)}L${x + right * 0.24} ${y + h * 0.66}L${x + right * 0.36} ${base}L${x + right * 0.12} ${base}L${x + right * 0.1} ${y + h * 0.5}Z`, '#06222e', 'opacity=".09"')
    + P(zig(-left, -1), 'var(--snow,#fff)') + P(zig(right, 1), 'var(--snow2,#cfe2ee)')
}
