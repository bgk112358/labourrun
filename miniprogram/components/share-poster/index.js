const tarot = require('../../utils/tarot')

const ASTRO_ELEMENT_COLORS = {
  火象: '#FF9B7A',
  土象: '#9FD6A3',
  风象: '#F4DC8A',
  水象: '#9BC5F2'
}

Component({
  properties: {
    badge: { type: String, value: '算什么' },
    title: { type: String, value: '' },
    subtitle: { type: String, value: '' },
    lines: { type: Array, value: [] },
    // 塔罗等带实牌牌面的分享内容：[{ cardNo, reversed }]
    cards: { type: Array, value: [] },
    // 占星术三张星盘牌：[{ label, glyph, signGlyph, signName, degree, element }]
    astroCards: { type: Array, value: [] },
    // 周易卦牌：[{ label, name, symbol, lines: [{ yinYang, moving }] }]
    hexagrams: { type: Array, value: [] },
    // 玄武解签签牌：{ no, title, level, poemLines }
    fortune: { type: Object, value: {} },
    // 周公解梦梦境卡：{ title, luckLevel, symbols }
    dream: { type: Object, value: {} },
    footer: { type: String, value: '仅供文化娱乐与自我探索参考' }
  },
  data: {
    canvasW: 360,
    canvasH: 540,
    coverW: 250,
    coverH: 200,
    generating: false,
    posterPath: '',
    posterVisible: false
  },
  methods: {
    wrapText(ctx, text, x, y, maxWidth, lineHeight, maxLines) {
      const chars = String(text || '').split('')
      let line = ''
      const lines = []
      for (let i = 0; i < chars.length; i += 1) {
        const test = line + chars[i]
        if (ctx.measureText(test).width > maxWidth && line) {
          lines.push(line)
          line = chars[i]
          if (lines.length >= maxLines) break
        } else {
          line = test
        }
      }
      if (lines.length < maxLines && line) lines.push(line)
      if (lines.length === maxLines) {
        const joined = lines.join('')
        if (joined.length < chars.length) {
          lines[maxLines - 1] = lines[maxLines - 1].slice(0, -1) + '…'
        }
      }
      lines.forEach((item, idx) => {
        ctx.fillText(item, x, y + idx * lineHeight)
      })
      return y + lines.length * lineHeight
    },

    getDpr() {
      try {
        const info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync()
        return info.pixelRatio || 2
      } catch (e) {
        return 2
      }
    },

    loadImage(canvas, src) {
      return new Promise((resolve) => {
        if (!canvas || typeof canvas.createImage !== 'function' || !src) {
          resolve(null)
          return
        }
        const img = canvas.createImage()
        let settled = false
        let timer = null
        const finish = (val) => {
          if (settled) return
          settled = true
          if (timer) clearTimeout(timer)
          resolve(val)
        }
        timer = setTimeout(() => finish(null), 6000)
        img.onload = () => finish(img)
        img.onerror = () => finish(null)
        try {
          img.src = src
        } catch (e) {
          finish(null)
        }
      })
    },

    loadCardImage(canvas, cardNo) {
      const num = Number(cardNo)
      const cache = this._cardTempFiles || (this._cardTempFiles = {})
      if (isFinite(num) && cache[String(num)]) {
        return this.loadImage(canvas, cache[String(num)])
      }
      const url = tarot.cardImagePath(cardNo)
      if (!url) return Promise.resolve(null)
      return this.loadImage(canvas, url).then((img) => {
        if (img) return img
        // Canvas 直连网络图受 downloadFile 域名限制时，改用 wx.request 下载到临时文件再绘制
        return this.loadCardTempFile(cardNo, url).then((filePath) => {
          if (!filePath) return null
          return this.loadImage(canvas, filePath)
        })
      })
    },

    loadCardTempFile(cardNo, url) {
      const num = Number(cardNo)
      if (!isFinite(num) || num < 0 || num >= 78) return Promise.resolve('')
      const key = String(num)
      const cache = this._cardTempFiles || (this._cardTempFiles = {})
      if (cache[key]) return Promise.resolve(cache[key])
      return new Promise((resolve) => {
        if (typeof wx === 'undefined' || !wx.getFileSystemManager || !wx.env || !wx.request) {
          resolve('')
          return
        }
        wx.request({
          url: url,
          method: 'GET',
          responseType: 'arraybuffer',
          timeout: 15000,
          success: (res) => {
            if (!res || res.statusCode !== 200 || !res.data) {
              resolve('')
              return
            }
            const pad = num < 10 ? '0' + num : '' + num
            const filePath = wx.env.USER_DATA_PATH + '/tarot_card_' + pad + '.jpg'
            try {
              wx.getFileSystemManager().writeFile({
                filePath: filePath,
                data: res.data,
                success: () => {
                  cache[key] = filePath
                  resolve(filePath)
                },
                fail: () => resolve('')
              })
            } catch (e) {
              resolve('')
            }
          },
          fail: () => resolve('')
        })
      })
    },

    loadCardImages(canvas, list) {
      const cards = Array.isArray(list) ? list : []
      if (!cards.length || !canvas || typeof canvas.createImage !== 'function') {
        return Promise.resolve([])
      }
      return Promise.all(cards.map((card) => this.loadCardImage(canvas, card && card.cardNo)))
    },

    drawBackground(ctx, W, H, stars) {
      const grad = ctx.createLinearGradient(0, 0, W, H)
      grad.addColorStop(0, '#1B1537')
      grad.addColorStop(0.55, '#2A2052')
      grad.addColorStop(1, '#1C153A')
      ctx.fillStyle = grad
      ctx.fillRect(0, 0, W, H)
      ctx.fillStyle = 'rgba(246, 201, 107, 0.55)'
      stars.forEach((s) => {
        ctx.beginPath()
        ctx.arc(s[0], s[1], s[2], 0, Math.PI * 2)
        ctx.fill()
      })
    },

    drawPosterCard(ctx, img, card, x, y, w, h) {
      const reversed = !!(card && card.reversed)
      ctx.save()
      ctx.shadowColor = 'rgba(0, 0, 0, 0.38)'
      ctx.shadowBlur = 8
      ctx.shadowOffsetY = 3
      ctx.fillStyle = '#120D28'
      ctx.fillRect(x, y, w, h)
      ctx.restore()
      if (img) {
        const iw = img.width || 0
        const ih = img.height || 0
        let dw = w
        let dh = h
        if (iw > 0 && ih > 0) {
          const imgRatio = iw / ih
          const boxRatio = w / h
          if (imgRatio > boxRatio) {
            dh = w / imgRatio
          } else {
            dw = h * imgRatio
          }
        }
        const dx = x + (w - dw) / 2
        const dy = y + (h - dh) / 2
        ctx.save()
        if (reversed) {
          ctx.translate(dx + dw / 2, dy + dh / 2)
          ctx.rotate(Math.PI)
          ctx.drawImage(img, -dw / 2, -dh / 2, dw, dh)
        } else {
          ctx.drawImage(img, dx, dy, dw, dh)
        }
        ctx.restore()
      } else {
        ctx.save()
        const grad = ctx.createLinearGradient(x, y, x + w, y + h)
        grad.addColorStop(0, '#2C215E')
        grad.addColorStop(0.55, '#1B143B')
        grad.addColorStop(1, '#2C215E')
        ctx.fillStyle = grad
        ctx.fillRect(x, y, w, h)
        ctx.strokeStyle = 'rgba(246, 201, 107, 0.55)'
        ctx.lineWidth = 1
        ctx.strokeRect(x + 4, y + 4, w - 8, h - 8)
        ctx.fillStyle = '#F2CE7E'
        ctx.font = 'bold ' + Math.max(12, Math.round(w * 0.42)) + 'px sans-serif'
        ctx.textAlign = 'center'
        ctx.textBaseline = 'middle'
        ctx.fillText('✦', x + w / 2, y + h / 2)
        ctx.restore()
      }
      ctx.strokeStyle = 'rgba(246, 201, 107, 0.7)'
      ctx.lineWidth = 1
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1)
    },

    drawAstroCard(ctx, card, x, y, w, h) {
      if (!card) return
      const color = ASTRO_ELEMENT_COLORS[card.element] || '#F6D58E'
      ctx.save()
      ctx.shadowColor = 'rgba(0, 0, 0, 0.38)'
      ctx.shadowBlur = 8
      ctx.shadowOffsetY = 3
      const grad = ctx.createLinearGradient(x, y, x + w, y + h)
      grad.addColorStop(0, '#30256A')
      grad.addColorStop(0.56, '#1A123A')
      grad.addColorStop(1, '#2B205C')
      ctx.fillStyle = grad
      ctx.fillRect(x, y, w, h)
      ctx.restore()

      ctx.save()
      ctx.strokeStyle = 'rgba(246, 201, 107, 0.75)'
      ctx.lineWidth = 1
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1)
      ctx.strokeStyle = 'rgba(246, 201, 107, 0.3)'
      ctx.strokeRect(x + 3.5, y + 3.5, w - 7, h - 7)
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'

      ctx.fillStyle = '#D8CBF7'
      ctx.font = 'bold ' + Math.max(7, Math.round(h * 0.095)) + 'px sans-serif'
      ctx.fillText(((card.glyph || '') + ' ' + (card.label || '')).trim(), x + w / 2, y + h * 0.17)

      ctx.fillStyle = color
      ctx.font = 'bold ' + Math.max(14, Math.round(w * 0.46)) + 'px sans-serif'
      ctx.fillText(String(card.signGlyph || '✦'), x + w / 2, y + h * 0.45)

      ctx.fillStyle = '#FFF9EC'
      ctx.font = 'bold ' + Math.max(8, Math.round(w * 0.16)) + 'px sans-serif'
      ctx.fillText(String(card.signName || ''), x + w / 2, y + h * 0.76)

      ctx.fillStyle = '#CBBBE9'
      ctx.font = Math.max(7, Math.round(w * 0.13)) + 'px sans-serif'
      ctx.fillText(String(card.degree || ''), x + w / 2, y + h * 0.9)
      ctx.restore()
    },

    drawHexCard(ctx, hex, x, y, w, h) {
      if (!hex) return
      ctx.save()
      ctx.shadowColor = 'rgba(0, 0, 0, 0.38)'
      ctx.shadowBlur = 8
      ctx.shadowOffsetY = 3
      const grad = ctx.createLinearGradient(x, y, x + w, y + h)
      grad.addColorStop(0, '#30256A')
      grad.addColorStop(0.56, '#1A123A')
      grad.addColorStop(1, '#2B205C')
      ctx.fillStyle = grad
      ctx.fillRect(x, y, w, h)
      ctx.restore()

      ctx.save()
      ctx.strokeStyle = 'rgba(246, 201, 107, 0.75)'
      ctx.lineWidth = 1
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1)
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'

      ctx.fillStyle = '#F6D58E'
      ctx.font = 'bold ' + Math.max(7, Math.round(h * 0.085)) + 'px sans-serif'
      ctx.fillText(String(hex.label || ''), x + w / 2, y + h * 0.13)

      const lines = Array.isArray(hex.lines) ? hex.lines.slice(0, 6) : []
      const lineW = w * 0.66
      const lineX = x + (w - lineW) / 2
      const lineH = Math.max(2, Math.round(h * 0.05))
      const topY = y + h * 0.24
      const bottomY = y + h * 0.68
      const step = lines.length > 1 ? (bottomY - topY) / (lines.length - 1) : 0
      lines.forEach((line, idx) => {
        const cy = topY + idx * step
        const moving = !!line.moving
        ctx.fillStyle = moving ? '#FFB29A' : '#F2D28E'
        if (line.yinYang === 'yang') {
          ctx.fillRect(lineX, cy - lineH / 2, lineW, lineH)
        } else {
          const split = lineW * 0.16
          const half = (lineW - split) / 2
          ctx.fillRect(lineX, cy - lineH / 2, half, lineH)
          ctx.fillRect(lineX + half + split, cy - lineH / 2, half, lineH)
        }
        if (moving) {
          const r = Math.max(1.4, lineH * 0.5)
          ctx.beginPath()
          ctx.arc(x + w * 0.88, cy, r, 0, Math.PI * 2)
          ctx.fillStyle = '#FFB29A'
          ctx.fill()
        }
      })

      ctx.fillStyle = '#FFF9EC'
      ctx.font = 'bold ' + Math.max(8, Math.round(h * 0.105)) + 'px sans-serif'
      ctx.fillText(String(hex.name || ''), x + w / 2, y + h * 0.86)
      ctx.restore()
    },

    drawFortuneCard(ctx, fortune, x, y, w, h) {
      if (!fortune) return
      ctx.save()
      ctx.shadowColor = 'rgba(0, 0, 0, 0.38)'
      ctx.shadowBlur = 8
      ctx.shadowOffsetY = 3
      const grad = ctx.createLinearGradient(x, y, x + w, y + h)
      grad.addColorStop(0, '#30256A')
      grad.addColorStop(0.56, '#1A123A')
      grad.addColorStop(1, '#2B205C')
      ctx.fillStyle = grad
      ctx.fillRect(x, y, w, h)
      ctx.restore()

      ctx.save()
      ctx.strokeStyle = 'rgba(246, 201, 107, 0.75)'
      ctx.lineWidth = 1
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1)
      if (h >= 80) {
        ctx.strokeStyle = 'rgba(246, 201, 107, 0.3)'
        ctx.strokeRect(x + 3.5, y + 3.5, w - 7, h - 7)
      }
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      const level = String(fortune.level || '')
      let levelColor = '#F6D58E'
      if (level.indexOf('下') > -1) levelColor = '#E7A7B8'
      else if (level.indexOf('中') > -1) levelColor = '#A9E2C1'

      ctx.fillStyle = '#D8CBF7'
      ctx.font = 'bold ' + Math.max(7, Math.round(h * 0.075)) + 'px sans-serif'
      ctx.fillText('第' + fortune.no + '签', x + w / 2, y + h * 0.14)

      ctx.fillStyle = levelColor
      ctx.font = 'bold ' + Math.max(6, Math.round(h * 0.055)) + 'px sans-serif'
      ctx.fillText(level, x + w / 2, y + h * 0.245)

      let title = String(fortune.title || '')
      if (w < 60 && title.length > 4) title = title.slice(0, 4)
      ctx.fillStyle = '#FFF4D6'
      ctx.font = 'bold ' + Math.max(8, Math.round(w * 0.19)) + 'px sans-serif'
      ctx.fillText(title, x + w / 2, y + h * 0.36)

      const lines = Array.isArray(fortune.poemLines) ? fortune.poemLines.slice(0, 4) : []
      if (h >= 84 && lines.length) {
        ctx.fillStyle = '#F2D28E'
        ctx.font = Math.max(6, Math.round(w * 0.105)) + 'px sans-serif'
        const startY = y + h * 0.52
        const step = (h * 0.34) / Math.max(4, lines.length)
        lines.forEach((line, idx) => {
          ctx.fillText(String(line), x + w / 2, startY + idx * step)
        })
      }
      ctx.restore()
    },

    drawDreamCard(ctx, dream, x, y, w, h) {
      if (!dream) return
      ctx.save()
      ctx.shadowColor = 'rgba(0, 0, 0, 0.38)'
      ctx.shadowBlur = 8
      ctx.shadowOffsetY = 3
      const grad = ctx.createLinearGradient(x, y, x + w, y + h)
      grad.addColorStop(0, '#30256A')
      grad.addColorStop(0.56, '#1A123A')
      grad.addColorStop(1, '#2B205C')
      ctx.fillStyle = grad
      ctx.fillRect(x, y, w, h)
      ctx.restore()

      ctx.save()
      ctx.strokeStyle = 'rgba(246, 201, 107, 0.75)'
      ctx.lineWidth = 1
      ctx.strokeRect(x + 0.5, y + 0.5, w - 1, h - 1)
      if (h >= 80) {
        ctx.strokeStyle = 'rgba(246, 201, 107, 0.3)'
        ctx.strokeRect(x + 3.5, y + 3.5, w - 7, h - 7)
      }
      ctx.textAlign = 'center'
      ctx.textBaseline = 'middle'
      ctx.fillStyle = '#F4DC8A'
      ctx.font = 'bold ' + Math.max(14, Math.round(h * 0.34)) + 'px sans-serif'
      ctx.fillText('☾', x + w / 2, y + h * 0.34)

      let title = String(dream.title || '梦境解析')
      if (w < 60) {
        const first = title.split(' · ')[0]
        title = first.length > 3 ? first.slice(0, 3) : first
      }
      ctx.fillStyle = '#FFF4D6'
      ctx.font = 'bold ' + Math.max(7, Math.round(w * 0.115)) + 'px sans-serif'
      ctx.fillText(title, x + w / 2, y + h * 0.67)

      if (h >= 80 && dream.luckLevel) {
        ctx.fillStyle = '#CBBBE9'
        ctx.font = Math.max(6, Math.round(w * 0.075)) + 'px sans-serif'
        ctx.fillText(String(dream.luckLevel), x + w / 2, y + h * 0.84)
      }
      ctx.restore()
    },

    drawPoster(canvas, dpr, cardImgs) {
      const ctx = canvas.getContext('2d')
      const W = this.data.canvasW
      const H = this.data.canvasH
      const cards = Array.isArray(this.data.cards) ? this.data.cards : []
      const astroCards = Array.isArray(this.data.astroCards) ? this.data.astroCards : []
      const hexagrams = Array.isArray(this.data.hexagrams) ? this.data.hexagrams : []
      const fortune = this.data.fortune && this.data.fortune.no ? this.data.fortune : null
      const dream = this.data.dream && this.data.dream.title ? this.data.dream : null
      const hasVisual =
        cards.length > 0 || astroCards.length > 0 || hexagrams.length > 0 || !!fortune || !!dream
      canvas.width = W * dpr
      canvas.height = H * dpr
      ctx.scale(dpr, dpr)
      this.drawBackground(ctx, W, H, [
        [34, 52, 3], [312, 44, 2], [288, 116, 1.6], [46, 150, 2],
        [326, 226, 1.8], [28, 284, 1.5], [322, 372, 2], [42, 430, 1.5]
      ])
      ctx.strokeStyle = 'rgba(246, 201, 107, 0.35)'
      ctx.lineWidth = 1
      ctx.strokeRect(16, 16, W - 32, H - 32)
      ctx.font = 'bold 12px sans-serif'
      const badge = String(this.data.badge || '算什么')
      const badgeW = ctx.measureText(badge).width + 24
      ctx.fillStyle = 'rgba(246, 201, 107, 0.18)'
      ctx.beginPath()
      ctx.arc(46, 48, 12, 0, Math.PI * 2)
      ctx.fill()
      ctx.fillStyle = '#F6D58E'
      ctx.fillText('✦', 40, 52)
      ctx.fillStyle = 'rgba(246, 201, 107, 0.18)'
      ctx.fillRect(64, 34, badgeW, 24)
      ctx.fillStyle = '#F6D58E'
      ctx.fillText(badge, 76, 50)
      ctx.fillStyle = '#FFF9EC'
      ctx.font = 'bold 22px sans-serif'
      let y = this.wrapText(ctx, this.data.title, 32, 98, W - 64, 30, 2)
      if (this.data.subtitle) {
        ctx.fillStyle = '#C6B6F0'
        ctx.font = '13px sans-serif'
        y = this.wrapText(ctx, this.data.subtitle, 32, y + 12, W - 64, 20, hasVisual ? 2 : 3)
      }
      y += 18
      ctx.strokeStyle = 'rgba(255, 255, 255, 0.12)'
      ctx.beginPath()
      ctx.moveTo(32, y)
      ctx.lineTo(W - 32, y)
      ctx.stroke()
      y += 26
      if (cards.length) {
        const cols = Math.min(cards.length, 5)
        const gap = 8
        let cw = Math.floor((W - 64 - (cols - 1) * gap) / cols)
        if (cw > 60) cw = 60
        if (cols === 1) cw = 92
        if (cw < 30) cw = 30
        const ch = Math.round(cw * 1.677)
        const rows = Math.ceil(cards.length / cols)
        for (let i = 0; i < cards.length; i += 1) {
          const row = Math.floor(i / cols)
          const col = i % cols
          const rowCount = row === rows - 1 ? cards.length - row * cols : cols
          const rowW = rowCount * cw + (rowCount - 1) * gap
          const startX = Math.round((W - rowW) / 2)
          const cx = startX + col * (cw + gap)
          const cy = y + row * (ch + 10)
          this.drawPosterCard(ctx, cardImgs && cardImgs[i], cards[i], cx, cy, cw, ch)
        }
        y += rows * (ch + 10) + 4
      } else if (astroCards.length) {
        const list = astroCards.slice(0, 3)
        const gap = 10
        const cw = 62
        const ch = Math.round(cw * 1.5)
        const totalW = list.length * cw + (list.length - 1) * gap
        const startX = Math.round((W - totalW) / 2)
        for (let i = 0; i < list.length; i += 1) {
          this.drawAstroCard(ctx, list[i], startX + i * (cw + gap), y, cw, ch)
        }
        y += ch + 12
      } else if (hexagrams.length) {
        const list = hexagrams.slice(0, 2)
        const gap = 14
        const cw = 64
        const ch = 92
        const totalW = list.length * cw + (list.length - 1) * gap
        const startX = Math.round((W - totalW) / 2)
        for (let i = 0; i < list.length; i += 1) {
          this.drawHexCard(ctx, list[i], startX + i * (cw + gap), y, cw, ch)
        }
        y += ch + 12
      } else if (fortune) {
        const cw = 112
        const ch = 150
        this.drawFortuneCard(ctx, fortune, Math.round((W - cw) / 2), y, cw, ch)
        y += ch + 12
      } else if (dream) {
        const cw = 136
        const ch = 96
        this.drawDreamCard(ctx, dream, Math.round((W - cw) / 2), y, cw, ch)
        y += ch + 12
      }
      const lines = Array.isArray(this.data.lines) ? this.data.lines : []
      const maxItemLines = hasVisual ? 2 : 3
      lines.forEach((text) => {
        if (y > H - 96) return
        ctx.fillStyle = '#F0C66F'
        ctx.font = 'bold 12px sans-serif'
        ctx.fillText('✦', 32, y)
        ctx.fillStyle = '#E9E1FF'
        ctx.font = '14px sans-serif'
        y = this.wrapText(ctx, text, 52, y, W - 88, 21, maxItemLines) + 14
      })
      ctx.fillStyle = '#8E82B2'
      ctx.font = '11px sans-serif'
      ctx.fillText(String(this.data.footer || '').slice(0, 34), 32, H - 34)
    },

    drawCover(canvas, dpr, cardImgs) {
      const ctx = canvas.getContext('2d')
      const W = this.data.coverW
      const H = this.data.coverH
      const tarotCards = (Array.isArray(this.data.cards) ? this.data.cards : []).slice(0, 3)
      const astroCards = (Array.isArray(this.data.astroCards) ? this.data.astroCards : []).slice(0, 3)
      const hexagrams = (Array.isArray(this.data.hexagrams) ? this.data.hexagrams : []).slice(0, 2)
      const fortune = this.data.fortune && this.data.fortune.no ? this.data.fortune : null
      const dream = this.data.dream && this.data.dream.title ? this.data.dream : null
      const hasVisual =
        tarotCards.length > 0 || astroCards.length > 0 || hexagrams.length > 0 || !!fortune || !!dream
      canvas.width = W * dpr
      canvas.height = H * dpr
      ctx.scale(dpr, dpr)
      this.drawBackground(ctx, W, H, [[22, 28, 2], [220, 26, 1.6], [230, 130, 1.8], [20, 160, 1.5]])
      ctx.strokeStyle = 'rgba(246, 201, 107, 0.4)'
      ctx.lineWidth = 1
      ctx.strokeRect(10, 10, W - 20, H - 20)
      let textW = W - 44
      if (tarotCards.length) {
        const cw = 36
        const ch = Math.round(cw * 1.677)
        const gap = 5
        const totalW = tarotCards.length * cw + (tarotCards.length - 1) * gap
        const startX = W - 16 - totalW
        const top = 44
        for (let i = 0; i < tarotCards.length; i += 1) {
          this.drawPosterCard(ctx, cardImgs && cardImgs[i], tarotCards[i], startX + i * (cw + gap), top, cw, ch)
        }
        textW = Math.max(66, startX - 12 - 22)
      } else if (astroCards.length) {
        const cw = 28
        const ch = Math.round(cw * 1.5)
        const gap = 4
        const totalW = astroCards.length * cw + (astroCards.length - 1) * gap
        const startX = W - 16 - totalW
        const top = 44
        for (let i = 0; i < astroCards.length; i += 1) {
          this.drawAstroCard(ctx, astroCards[i], startX + i * (cw + gap), top, cw, ch)
        }
        textW = Math.max(66, startX - 12 - 22)
      } else if (hexagrams.length) {
        const cw = 32
        const ch = 46
        const gap = 5
        const totalW = hexagrams.length * cw + (hexagrams.length - 1) * gap
        const startX = W - 16 - totalW
        const top = 44
        for (let i = 0; i < hexagrams.length; i += 1) {
          this.drawHexCard(ctx, hexagrams[i], startX + i * (cw + gap), top, cw, ch)
        }
        textW = Math.max(66, startX - 12 - 22)
      } else if (fortune) {
        const cw = 32
        const ch = 46
        const startX = W - 16 - cw
        this.drawFortuneCard(ctx, fortune, startX, 44, cw, ch)
        textW = Math.max(66, startX - 12 - 22)
      } else if (dream) {
        const cw = 36
        const ch = 46
        const startX = W - 16 - cw
        this.drawDreamCard(ctx, dream, startX, 44, cw, ch)
        textW = Math.max(66, startX - 12 - 22)
      }
      ctx.fillStyle = '#F6D58E'
      ctx.font = 'bold 11px sans-serif'
      ctx.fillText(String(this.data.badge || '算什么'), 22, 32)
      ctx.fillStyle = '#FFF9EC'
      const titleSize = hasVisual ? (textW < 100 ? 14 : 16) : 19
      ctx.font = 'bold ' + titleSize + 'px sans-serif'
      let y = this.wrapText(ctx, this.data.title, 22, 64, textW, 22, 2)
      const lines = Array.isArray(this.data.lines) ? this.data.lines : []
      if (lines.length) {
        ctx.fillStyle = '#E1D8F7'
        ctx.font = '12px sans-serif'
        this.wrapText(ctx, lines[0], 22, y + 8, textW, 18, 2)
      }
      ctx.fillStyle = '#C6B6F0'
      ctx.font = '10px sans-serif'
      ctx.fillText('算什么 · 文化娱乐参考', 22, H - 22)
    },

    exportCanvas(canvas, W, H, dpr) {
      return new Promise((resolve) => {
        wx.canvasToTempFilePath({
          canvas: canvas,
          destWidth: W * dpr,
          destHeight: H * dpr,
          success: (out) => resolve(out.tempFilePath),
          fail: () => resolve('')
        }, this)
      })
    },

    generate() {
      if (this.data.generating) return
      this.setData({ generating: true })
      const query = wx.createSelectorQuery().in(this)
      query.select('#sharePosterCanvas').fields({ node: true, size: true })
      query.select('#shareCoverCanvas').fields({ node: true, size: true })
      query.exec((res) => {
        const posterNode = res && res[0] && res[0].node
        const coverNode = res && res[1] && res[1].node
        if (!posterNode) {
          this.setData({ generating: false })
          wx.showToast({ title: '画布初始化失败', icon: 'none' })
          return
        }
        const cards = Array.isArray(this.data.cards) ? this.data.cards.slice(0, 10) : []
        Promise.all([
          this.loadCardImages(posterNode, cards),
          coverNode ? this.loadCardImages(coverNode, cards.slice(0, 3)) : Promise.resolve([])
        ]).then((imgRes) => {
          const posterImgs = imgRes[0] || []
          const coverImgs = imgRes[1] || []
          const dpr = this.getDpr()
          this.drawPoster(posterNode, dpr, posterImgs)
          if (coverNode) this.drawCover(coverNode, dpr, coverImgs)
          const W = this.data.canvasW
          const H = this.data.canvasH
          setTimeout(() => {
            Promise.all([
              this.exportCanvas(posterNode, W, H, dpr),
              coverNode ? this.exportCanvas(coverNode, this.data.coverW, this.data.coverH, dpr) : Promise.resolve('')
            ]).then(([posterPath, coverPath]) => {
              if (!posterPath) {
                this.setData({ generating: false })
                wx.showToast({ title: '生成分享卡失败', icon: 'none' })
                return
              }
              this.setData({
                generating: false,
                posterPath: posterPath,
                posterVisible: true
              })
              this.triggerEvent('generated', { path: posterPath, coverPath: coverPath || '' })
            })
          }, 80)
        })
      })
    },

    closePoster() {
      this.setData({ posterVisible: false })
    },

    previewPoster() {
      if (!this.data.posterPath) return
      wx.previewImage({ urls: [this.data.posterPath] })
    },

    savePoster() {
      const path = this.data.posterPath
      if (!path) return
      wx.saveImageToPhotosAlbum({
        filePath: path,
        success: () => {
          wx.showToast({ title: '已保存到相册', icon: 'success' })
        },
        fail: (err) => {
          const msg = (err && err.errMsg) || ''
          if (msg.indexOf('auth deny') > -1 || msg.indexOf('authorize') > -1) {
            wx.showModal({
              title: '需要相册权限',
              content: '请授权“保存到相册”后重新保存',
              confirmText: '去设置',
              success: (res) => {
                if (res.confirm) wx.openSetting({ fail() {} })
              }
            })
            return
          }
          wx.showToast({ title: '保存失败，请长按图片保存', icon: 'none' })
        }
      })
    },

    noop() {}
  }
})
