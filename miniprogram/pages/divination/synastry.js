const api = require('../../utils/api')
const auth = require('../../utils/auth')

function pad(num) {
  return String(num).padStart(2, '0')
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

function decorateResult(result) {
  if (!result) return null
  const pa = result.personA || {}
  const pb = result.personB || {}
  const elementsCompare = ['火象', '土象', '风象', '水象'].map((name) => {
    const a = (pa.elements && pa.elements[name]) || 0
    const b = (pb.elements && pb.elements[name]) || 0
    return { name: name, a: a, b: b, aPct: a * 10, bPct: b * 10 }
  })
  const modalitiesCompare = ['基本宫', '固定宫', '变动宫'].map((name) => {
    const a = (pa.modalities && pa.modalities[name]) || 0
    const b = (pb.modalities && pb.modalities[name]) || 0
    return { name: name, a: a, b: b, aPct: a * 10, bPct: b * 10 }
  })
  const aspects = result.aspects || []
  const pA = pa.bigThree || {}
  const pB = pb.bigThree || {}
  const posterLines = [
    'A：太阳' + (pA.sun ? pA.sun.sign : '') + ' 月亮' + (pA.moon ? pA.moon.sign : '') + ' 上升' + (pA.asc ? pA.asc.sign : ''),
    'B：太阳' + (pB.sun ? pB.sun.sign : '') + ' 月亮' + (pB.moon ? pB.moon.sign : '') + ' 上升' + (pB.asc ? pB.asc.sign : ''),
    '合盘互动指数：' + result.score + ' 分 · ' + result.scoreLevel,
    result.advice
  ]
  return Object.assign({}, result, {
    elementsCompare: elementsCompare,
    modalitiesCompare: modalitiesCompare,
    aspectsTop: aspects.slice(0, 16),
    aspectTotal: aspects.length,
    posterLines: posterLines
  })
}

Page({
  data: {
    loading: true,
    error: '',
    recordMode: false,
    today: '',
    personA: { birthDate: '1995-01-01', birthTime: '12:00', city: null },
    personB: { birthDate: '1995-01-01', birthTime: '12:00', city: null },
    allCities: [],
    cityList: [],
    cityKeyword: '',
    cityModal: false,
    activePerson: 'A',
    houseSystem: 'placidus',
    question: '',
    submitting: false,
    result: null,
    posterPath: '',
    posterCoverPath: ''
  },

  onLoad(options) {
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
        this.setData({
          loading: false,
          result: decorateResult(Object.assign({}, record.result || {}, { recordId: String(record.id) })),
          recordMode: true
        })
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
    const person = e.currentTarget.dataset.person
    const value = e.detail.value
    if (person === 'A') this.setData({ 'personA.birthDate': value })
    else this.setData({ 'personB.birthDate': value })
  },

  onTimeChange(e) {
    const person = e.currentTarget.dataset.person
    const value = e.detail.value
    if (person === 'A') this.setData({ 'personA.birthTime': value })
    else this.setData({ 'personB.birthTime': value })
  },

  openCityModal(e) {
    const person = e.currentTarget.dataset.person || 'A'
    this.setData({
      cityModal: true,
      activePerson: person,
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
    if (!city) return
    const key = this.data.activePerson === 'B' ? 'personB.city' : 'personA.city'
    this.setData({ [key]: city, cityModal: false })
  },

  selectHouseSystem(e) {
    const system = e.currentTarget.dataset.system
    if (system) this.setData({ houseSystem: system })
  },

  onQuestionInput(e) {
    this.setData({ question: e.detail.value || '' })
  },

  submitSynastry() {
    if (this.data.submitting) return
    const a = this.data.personA
    const b = this.data.personB
    if (!a.city) {
      wx.showToast({ title: '请选择 A 的出生城市', icon: 'none' })
      return
    }
    if (!b.city) {
      wx.showToast({ title: '请选择 B 的出生城市', icon: 'none' })
      return
    }
    this.setData({ submitting: true })
    api.getAstrologySynastry({
      personA: {
        birthDate: a.birthDate,
        birthTime: a.birthTime,
        cityId: a.city.id
      },
      personB: {
        birthDate: b.birthDate,
        birthTime: b.birthTime,
        cityId: b.city.id
      },
      houseSystem: this.data.houseSystem,
      question: this.data.question.trim() || undefined
    })
      .then((result) => {
        this.setData({
          submitting: false,
          result: decorateResult(result),
          recordMode: false
        })
        wx.pageScrollTo({ scrollTop: 0, duration: 200 })
      })
      .catch((err) => {
        this.setData({ submitting: false })
        wx.showToast({ title: (err && err.message) || '合盘失败', icon: 'none' })
      })
  },

  newSynastry() {
    this.setData({ result: null, recordMode: false })
  },

  goInterpret() {
    const recordId = (this.data.result && this.data.result.recordId) || this.recordId || ''
    if (!recordId) {
      wx.showToast({ title: '暂无法解读，请重新合盘', icon: 'none' })
      return
    }
    wx.navigateTo({ url: '/pages/divination/interpret?recordId=' + recordId + '&category=synastry' })
  },

  noop() {},

  onPosterGenerated(e) {
    const detail = (e && e.detail) || {}
    this.setData({
      posterPath: detail.path || '',
      posterCoverPath: detail.coverPath || detail.path || ''
    })
  },

  onShareTimeline() {
    const result = this.data.result
    const share = { title: result ? '双人合盘 · 互动指数 ' + result.score + ' 分' : '算什么 · 双人合盘' }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  },

  onShareAppMessage() {
    const result = this.data.result
    const share = {
      title: result ? '双人合盘 · 互动指数 ' + result.score + ' 分' : '占星术 · 双人合盘',
      path: '/pages/divination/synastry'
    }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  }
})
