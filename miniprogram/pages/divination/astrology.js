const api = require('../../utils/api')
const auth = require('../../utils/auth')
const wheelUtil = require('../../utils/astro-wheel')

const ELEMENT_CLASS = {
  火象: 'fire',
  土象: 'earth',
  风象: 'air',
  水象: 'water'
}

function pad(num) {
  return String(num).padStart(2, '0')
}

function decorateResult(result) {
  if (!result) return null
  const asc = result.angles && result.angles.asc ? result.angles.asc : null
  const planets = (result.planets || []).map((item) => {
    const sign = item.sign || {}
    return Object.assign({}, item, {
      element: sign.element || '',
      elementClass: ELEMENT_CLASS[sign.element] || 'fire'
    })
  })
  const sun = planets.find((item) => item.code === 'sun') || null
  const moon = planets.find((item) => item.code === 'moon') || null
  const ascSign = asc ? asc.sign : null
  const bigThreeCards = []
  if (sun) {
    bigThreeCards.push({
      key: 'sun',
      label: '太阳',
      planetGlyph: '☉',
      signGlyph: wheelUtil.SIGN_GLYPHS[sun.sign.code] || '✦',
      signName: sun.sign.name,
      degree: sun.sign.degreeText,
      element: sun.sign.element || '',
      elementClass: ELEMENT_CLASS[sun.sign.element] || 'fire'
    })
  }
  if (moon) {
    bigThreeCards.push({
      key: 'moon',
      label: '月亮',
      planetGlyph: '☽',
      signGlyph: wheelUtil.SIGN_GLYPHS[moon.sign.code] || '✦',
      signName: moon.sign.name,
      degree: moon.sign.degreeText,
      element: moon.sign.element || '',
      elementClass: ELEMENT_CLASS[moon.sign.element] || 'fire'
    })
  }
  if (ascSign) {
    bigThreeCards.push({
      key: 'asc',
      label: '上升',
      planetGlyph: '↑',
      signGlyph: wheelUtil.SIGN_GLYPHS[ascSign.code] || '✦',
      signName: ascSign.name,
      degree: ascSign.degreeText,
      element: ascSign.element || '',
      elementClass: ELEMENT_CLASS[ascSign.element] || 'fire'
    })
  }
  const posterAstroCards = bigThreeCards.map((card) => ({
    label: card.label,
    glyph: card.planetGlyph,
    signGlyph: card.signGlyph,
    signName: card.signName,
    degree: card.degree,
    element: card.element
  }))
  return Object.assign({}, result, {
    planets: planets,
    sunSign: sun,
    moonSign: moon,
    ascSign: ascSign,
    bigThreeCards: bigThreeCards,
    posterAstroCards: posterAstroCards,
    posterLines: [
      result.summary,
      '太阳 ' + (sun ? sun.sign.name : '未知') +
        ' · 月亮 ' + (moon ? moon.sign.name : '未知') +
        ' · 上升 ' + (ascSign ? ascSign.name : '未知'),
      '元素：火' + (result.elements['火象'] || 0) + ' 土' + (result.elements['土象'] || 0) +
        ' 风' + (result.elements['风象'] || 0) + ' 水' + (result.elements['水象'] || 0),
      '模式：基本' + (result.modalities['基本宫'] || 0) + ' 固定' + (result.modalities['固定宫'] || 0) +
        ' 变动' + (result.modalities['变动宫'] || 0)
    ],
    elementStats: ['火象', '土象', '风象', '水象'].map((name) => ({
      name: name,
      count: (result.elements && result.elements[name]) || 0
    })),
    modalityStats: ['基本宫', '固定宫', '变动宫'].map((name) => ({
      name: name,
      count: (result.modalities && result.modalities[name]) || 0
    }))
  })
}

function filterCities(all, keyword) {
  const token = String(keyword || '').trim().toLowerCase()
  if (!token) return all
  return all.filter((item) =>
    item.name.toLowerCase().indexOf(token) > -1 ||
    item.province.toLowerCase().indexOf(token) > -1 ||
    item.id.toLowerCase().indexOf(token) > -1
  )
}

Page({
  data: {
    loading: true,
    error: '',
    recordMode: false,
    birthDate: '1995-01-01',
    birthTime: '12:00',
    today: '',
    selectedCity: null,
    allCities: [],
    cityList: [],
    cityKeyword: '',
    cityModal: false,
    houseSystem: 'placidus',
    question: '',
    submitting: false,
    result: null,
    posterPath: '',
    posterCoverPath: '',
    revealCount: 0,
    revealDone: false
  },

  onLoad(options) {
    this._unloaded = false
    const now = new Date()
    const today = now.getFullYear() + '-' + pad(now.getMonth() + 1) + '-' + pad(now.getDate())
    this.setData({ today: today })
    this.recordId = options && options.recordId ? String(options.recordId) : ''
    auth.ensureLogin()
      .catch(() => {})
      .then(() => {
        this.loadCities()
        if (this.recordId) this.loadRecord()
        else this.setData({ loading: false })
      })
  },

  onUnload() {
    this._unloaded = true
    this.clearRevealTimer()
  },

  loadCities() {
    api.getDivinationCities()
      .then((data) => {
        const cities = data.list || []
        this.setData({ allCities: cities, cityList: cities })
      })
      .catch(() => {})
  },

  loadRecord() {
    this.setData({ loading: true, error: '' })
    api.getDivinationRecord(this.recordId)
      .then((record) => {
        const result = decorateResult(Object.assign({}, record.result || {}, { recordId: String(record.id) }))
        const total = (result.bigThreeCards || []).length
        this.clearRevealTimer()
        this.setData({
          loading: false,
          result: result,
          recordMode: true,
          revealCount: total,
          revealDone: true
        })
        this.scheduleDrawWheel()
      })
      .catch((err) => {
        this.setData({
          loading: false,
          error: (err && err.message) || '记录加载失败'
        })
      })
  },

  retryLoad() {
    if (this.recordId) this.loadRecord()
    else this.setData({ error: '', loading: false })
  },

  onDateChange(e) {
    this.setData({ birthDate: e.detail.value })
  },

  onTimeChange(e) {
    this.setData({ birthTime: e.detail.value })
  },

  onQuestionInput(e) {
    this.setData({ question: e.detail.value || '' })
  },

  selectHouseSystem(e) {
    const system = e.currentTarget.dataset.system
    if (system) this.setData({ houseSystem: system })
  },

  openCityModal() {
    this.setData({
      cityModal: true,
      cityKeyword: '',
      cityList: this.data.allCities
    })
  },

  closeCityModal() {
    this.setData({ cityModal: false })
  },

  onCityKeyword(e) {
    const keyword = e.detail.value || ''
    this.setData({
      cityKeyword: keyword,
      cityList: filterCities(this.data.allCities, keyword)
    })
  },

  selectCity(e) {
    const id = e.currentTarget.dataset.id
    const city = (this.data.allCities || []).find((item) => item.id === id)
    if (city) {
      this.setData({ selectedCity: city, cityModal: false })
    }
  },

  noop() {},

  submitChart() {
    if (this.data.submitting) return
    if (!this.data.selectedCity) {
      wx.showToast({ title: '请选择出生城市', icon: 'none' })
      return
    }
    if (!this.data.birthDate || !this.data.birthTime) {
      wx.showToast({ title: '请选择出生日期和时间', icon: 'none' })
      return
    }
    this.setData({ submitting: true })
    api.getAstrologyChart({
      birthDate: this.data.birthDate,
      birthTime: this.data.birthTime,
      cityId: this.data.selectedCity.id,
      houseSystem: this.data.houseSystem,
      question: this.data.question.trim() || undefined
    })
      .then((result) => {
        const decorated = decorateResult(result)
        this.clearRevealTimer()
        this.setData({
          submitting: false,
          result: decorated,
          recordMode: false,
          revealCount: 0,
          revealDone: false
        })
        this.startReveal((decorated.bigThreeCards || []).length)
        this.scheduleDrawWheel()
        wx.pageScrollTo({ scrollTop: 0, duration: 200 })
      })
      .catch((err) => {
        this.setData({ submitting: false })
        wx.showToast({ title: (err && err.message) || '排盘失败', icon: 'none' })
      })
  },

  newChart() {
    this.clearRevealTimer()
    this.setData({ result: null, recordMode: false, revealCount: 0, revealDone: false })
  },

  clearRevealTimer() {
    if (this._revealTimer) {
      clearTimeout(this._revealTimer)
      this._revealTimer = null
    }
  },

  startReveal(total) {
    this.clearRevealTimer()
    if (!total) {
      this.setData({ revealDone: true })
      return
    }
    const tick = (shown) => {
      if (shown >= total) {
        this.clearRevealTimer()
        this.setData({ revealCount: total, revealDone: true })
        return
      }
      this.setData({ revealCount: shown })
      this._revealTimer = setTimeout(() => tick(shown + 1), 480)
    }
    this._revealTimer = setTimeout(() => tick(1), 380)
  },

  onAstroCardTap() {
    if (this.data.revealDone) return
    this.clearRevealTimer()
    const total = ((this.data.result && this.data.result.bigThreeCards) || []).length
    this.setData({ revealCount: total, revealDone: true })
  },

  scheduleDrawWheel() {
    if (this._unloaded) return
    setTimeout(() => {
      if (this._unloaded) return
      this.drawWheelCanvas()
    }, 80)
  },

  drawWheelCanvas() {
    const result = this.data.result
    if (!result || this._unloaded) return
    const query = wx.createSelectorQuery()
    query.select('#natalWheelCanvas').fields({ node: true, size: true }).exec((res) => {
      const item = res && res[0]
      const node = item && item.node
      if (!node) {
        this._wheelRetry = (this._wheelRetry || 0) + 1
        if (this._wheelRetry <= 6) setTimeout(() => this.drawWheelCanvas(), 120)
        return
      }
      this._wheelRetry = 0
      let dpr = 2
      try {
        const info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync()
        dpr = info.pixelRatio || 2
      } catch (e) {
        dpr = 2
      }
      const size = Math.max(120, item.width || 300)
      node.width = Math.round(size * dpr)
      node.height = Math.round(size * dpr)
      const ctx = node.getContext('2d')
      ctx.scale(dpr, dpr)
      wheelUtil.drawWheel(ctx, size, wheelUtil.buildWheelData(result))
    })
  },

  goInterpret() {
    const recordId = (this.data.result && this.data.result.recordId) || this.recordId || ''
    if (!recordId) {
      wx.showToast({ title: '暂无法解读，请重新排盘', icon: 'none' })
      return
    }
    wx.navigateTo({ url: '/pages/divination/interpret?recordId=' + recordId + '&category=astrology' })
  },

  openSynastry() {
    wx.navigateTo({ url: '/pages/divination/synastry' })
  },

  onPosterGenerated(e) {
    const detail = (e && e.detail) || {}
    this.setData({
      posterPath: detail.path || '',
      posterCoverPath: detail.coverPath || detail.path || ''
    })
  },

  onShareTimeline() {
    const result = this.data.result
    const share = {
      title: result && result.ascSign
        ? '我的出生星盘：太阳' + (result.sunSign ? result.sunSign.sign.name : '') + ' 上升' + result.ascSign.name
        : '算什么 · 出生星盘'
    }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  },

  onShareAppMessage() {
    const result = this.data.result
    const share = {
      title: result && result.sunSign
        ? '我的星盘：太阳' + result.sunSign.sign.name + ' 上升' + (result.ascSign ? result.ascSign.name : '')
        : '占星术 · 出生星盘',
      path: '/pages/divination/astrology'
    }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  }
})
