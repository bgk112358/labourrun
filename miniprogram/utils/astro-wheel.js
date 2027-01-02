const SIGN_ORDER = [
  'aries', 'taurus', 'gemini', 'cancer', 'leo', 'virgo',
  'libra', 'scorpio', 'sagittarius', 'capricorn', 'aquarius', 'pisces'
]

const SIGN_GLYPHS = {
  aries: '♈',
  taurus: '♉',
  gemini: '♊',
  cancer: '♋',
  leo: '♌',
  virgo: '♍',
  libra: '♎',
  scorpio: '♏',
  sagittarius: '♐',
  capricorn: '♑',
  aquarius: '♒',
  pisces: '♓'
}

const SIGN_ELEMENTS = {
  aries: '火象',
  taurus: '土象',
  gemini: '风象',
  cancer: '水象',
  leo: '火象',
  virgo: '土象',
  libra: '风象',
  scorpio: '水象',
  sagittarius: '火象',
  capricorn: '土象',
  aquarius: '风象',
  pisces: '水象'
}

const ELEMENT_COLORS = {
  火象: '#FF9B7A',
  土象: '#9FD6A3',
  风象: '#F4DC8A',
  水象: '#9BC5F2'
}

const ELEMENT_CLASS = {
  火象: 'fire',
  土象: 'earth',
  风象: 'air',
  水象: 'water'
}

const PLANET_GLYPHS = {
  sun: '☉',
  moon: '☽',
  mercury: '☿',
  venus: '♀',
  mars: '♂',
  jupiter: '♃',
  saturn: '♄',
  uranus: '♅',
  neptune: '♆',
  pluto: '♇',
  north_node: '☊'
}

function norm360(deg) {
  return ((deg % 360) + 360) % 360
}

function buildWheelData(result) {
  const data = result || {}
  const asc = data.angles && data.angles.asc ? data.angles.asc : null
  const mc = data.angles && data.angles.mc ? data.angles.mc : null
  const ascLon = asc && typeof asc.longitude === 'number' ? asc.longitude : 0
  const points = {}
  const planets = (data.planets || [])
    .filter((p) => p && typeof p.longitude === 'number')
    .map((p) => {
      const sign = p.sign || {}
      points[p.code] = p.longitude
      return {
        code: p.code,
        name: p.name,
        glyph: PLANET_GLYPHS[p.code] || p.symbol || '•',
        longitude: p.longitude,
        element: sign.element || '',
        retrograde: !!p.retrograde
      }
    })
  if (asc && typeof asc.longitude === 'number') points.asc = asc.longitude
  if (mc && typeof mc.longitude === 'number') points.mc = mc.longitude
  const houses = (data.houses || [])
    .filter((h) => h && typeof h.cusp === 'number' && typeof h.house === 'number')
    .map((h) => ({ house: h.house, cusp: h.cusp }))
  const aspects = (data.aspects || [])
    .map((a) => ({
      nature: a.nature || '',
      lon1: points[a.point1],
      lon2: points[a.point2]
    }))
    .filter((a) => typeof a.lon1 === 'number' && typeof a.lon2 === 'number')
  return {
    ascLon: ascLon,
    houses: houses,
    planets: planets,
    aspects: aspects
  }
}

function pointAt(lon, radius, cx, cy, ascLon) {
  const angle = ((180 + (lon - ascLon)) * Math.PI) / 180
  return {
    x: cx + radius * Math.cos(angle),
    y: cy - radius * Math.sin(angle)
  }
}

function drawWheel(ctx, size, data) {
  if (!ctx || !data || !size) return
  const cx = size / 2
  const cy = size / 2
  const R = size / 2 - 1
  const ascLon = Number(data.ascLon) || 0
  const rZodiacInner = R * 0.80
  const rAspect = R * 0.43

  ctx.clearRect(0, 0, size, size)

  // 底盘
  const bg = ctx.createRadialGradient(cx, cy, R * 0.1, cx, cy, R)
  bg.addColorStop(0, 'rgba(52, 40, 112, 0.6)')
  bg.addColorStop(0.68, 'rgba(27, 21, 55, 0.7)')
  bg.addColorStop(1, 'rgba(16, 11, 36, 0.92)')
  ctx.beginPath()
  ctx.arc(cx, cy, R, 0, Math.PI * 2)
  ctx.fillStyle = bg
  ctx.fill()

  // 中心相位连线（裁剪在内圆）
  ctx.save()
  ctx.beginPath()
  ctx.arc(cx, cy, rAspect, 0, Math.PI * 2)
  ctx.clip()
  const aspectColors = {
    和谐: 'rgba(169, 226, 193, 0.55)',
    挑战: 'rgba(231, 167, 184, 0.5)'
  }
  ;(data.aspects || []).forEach((asp) => {
    if (typeof asp.lon1 !== 'number' || typeof asp.lon2 !== 'number') return
    const p1 = pointAt(asp.lon1, rAspect, cx, cy, ascLon)
    const p2 = pointAt(asp.lon2, rAspect, cx, cy, ascLon)
    ctx.beginPath()
    ctx.moveTo(p1.x, p1.y)
    ctx.lineTo(p2.x, p2.y)
    ctx.strokeStyle = aspectColors[asp.nature] || 'rgba(216, 203, 247, 0.32)'
    ctx.lineWidth = Math.max(0.8, size * 0.0032)
    ctx.stroke()
  })
  ctx.restore()

  // 相位内圈
  ctx.beginPath()
  ctx.arc(cx, cy, rAspect, 0, Math.PI * 2)
  ctx.strokeStyle = 'rgba(246, 201, 107, 0.22)'
  ctx.lineWidth = 1
  ctx.stroke()

  // 宫位线
  const houses = (data.houses || []).slice().sort((a, b) => a.house - b.house)
  houses.forEach((h) => {
    const cusp = Number(h.cusp)
    if (!isFinite(cusp)) return
    const inner = pointAt(cusp, rAspect, cx, cy, ascLon)
    const outer = pointAt(cusp, rZodiacInner, cx, cy, ascLon)
    ctx.beginPath()
    ctx.moveTo(inner.x, inner.y)
    ctx.lineTo(outer.x, outer.y)
    ctx.strokeStyle = h.house === 1 ? 'rgba(246, 201, 107, 0.68)' : 'rgba(255, 255, 255, 0.16)'
    ctx.lineWidth = h.house === 1 ? 1.6 : 1
    ctx.stroke()
  })

  // 宫位序号
  if (houses.length) {
    ctx.fillStyle = 'rgba(246, 201, 107, 0.72)'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.font = 'bold ' + Math.max(8, Math.round(size * 0.032)) + 'px sans-serif'
    for (let i = 0; i < houses.length; i += 1) {
      const cur = Number(houses[i].cusp)
      const next = Number(houses[(i + 1) % houses.length].cusp)
      let span = norm360(next - cur)
      if (!isFinite(span) || span <= 0) span = 30
      const mid = norm360(cur + span / 2)
      const pt = pointAt(mid, R * 0.75, cx, cy, ascLon)
      ctx.fillText(String(houses[i].house), pt.x, pt.y)
    }
  }

  // 外圈与黄道环
  ctx.beginPath()
  ctx.arc(cx, cy, R, 0, Math.PI * 2)
  ctx.strokeStyle = 'rgba(246, 201, 107, 0.68)'
  ctx.lineWidth = 2
  ctx.stroke()
  ctx.beginPath()
  ctx.arc(cx, cy, rZodiacInner, 0, Math.PI * 2)
  ctx.strokeStyle = 'rgba(246, 201, 107, 0.36)'
  ctx.lineWidth = 1
  ctx.stroke()

  // 刻度
  for (let deg = 0; deg < 360; deg += 5) {
    const major = deg % 30 === 0
    const p1 = pointAt(deg, R, cx, cy, ascLon)
    const p2 = pointAt(deg, major ? rZodiacInner : R - size * 0.02, cx, cy, ascLon)
    ctx.beginPath()
    ctx.moveTo(p1.x, p1.y)
    ctx.lineTo(p2.x, p2.y)
    ctx.strokeStyle = major ? 'rgba(246, 201, 107, 0.55)' : 'rgba(246, 201, 107, 0.22)'
    ctx.lineWidth = major ? 1.2 : 0.8
    ctx.stroke()
  }

  // 十二星座符号
  ctx.textAlign = 'center'
  ctx.textBaseline = 'middle'
  SIGN_ORDER.forEach((code, idx) => {
    const pt = pointAt(idx * 30 + 15, (R + rZodiacInner) / 2, cx, cy, ascLon)
    ctx.fillStyle = ELEMENT_COLORS[SIGN_ELEMENTS[code]] || '#F6D58E'
    ctx.font = 'bold ' + Math.max(12, Math.round(size * 0.058)) + 'px sans-serif'
    ctx.fillText(SIGN_GLYPHS[code], pt.x, pt.y)
  })

  // 行星
  const planets = (data.planets || [])
    .filter((p) => typeof p.longitude === 'number')
    .slice()
    .sort((a, b) => norm360(a.longitude - ascLon) - norm360(b.longitude - ascLon))
  let prevDelta = null
  let prevOuter = true
  const badgeRadius = Math.max(7, size * 0.034)
  const glyphFont = Math.max(11, Math.round(size * 0.05))
  planets.forEach((p) => {
    const delta = norm360(p.longitude - ascLon)
    let outer = true
    if (prevDelta !== null && Math.abs(delta - prevDelta) < 13) {
      outer = !prevOuter
    }
    prevDelta = delta
    prevOuter = outer
    const radius = outer ? R * 0.66 : R * 0.54
    const pt = pointAt(p.longitude, radius, cx, cy, ascLon)
    const color = ELEMENT_COLORS[p.element] || '#F6D58E'

    // 指向黄道环的细线
    const tickInner = pointAt(p.longitude, radius + badgeRadius + 2, cx, cy, ascLon)
    const tickOuter = pointAt(p.longitude, rZodiacInner, cx, cy, ascLon)
    ctx.beginPath()
    ctx.moveTo(tickInner.x, tickInner.y)
    ctx.lineTo(tickOuter.x, tickOuter.y)
    ctx.strokeStyle = 'rgba(246, 201, 107, 0.28)'
    ctx.lineWidth = 1
    ctx.stroke()

    // 行星徽章
    ctx.beginPath()
    ctx.arc(pt.x, pt.y, badgeRadius, 0, Math.PI * 2)
    ctx.fillStyle = 'rgba(18, 13, 40, 0.9)'
    ctx.fill()
    ctx.strokeStyle = 'rgba(246, 201, 107, 0.55)'
    ctx.lineWidth = 1
    ctx.stroke()

    ctx.fillStyle = color
    ctx.font = 'bold ' + glyphFont + 'px sans-serif'
    ctx.textAlign = 'center'
    ctx.textBaseline = 'middle'
    ctx.fillText(p.glyph || '•', pt.x, pt.y)

    if (p.retrograde) {
      ctx.fillStyle = '#E7A7B8'
      ctx.font = 'bold ' + Math.max(7, Math.round(size * 0.028)) + 'px sans-serif'
      ctx.fillText('R', pt.x + badgeRadius * 0.75, pt.y - badgeRadius * 0.75)
    }
  })
}

module.exports = {
  SIGN_GLYPHS,
  ELEMENT_COLORS,
  ELEMENT_CLASS,
  buildWheelData,
  drawWheel
}
