const api = require('../../utils/api')
const auth = require('../../utils/auth')
const tarot = require('../../utils/tarot')

function buildPosterLines(result) {
  return (result.cards || []).slice(0, 8).map((card) =>
    card.position + '：' + card.nameCn + '（' + card.orientationText + '）· ' + (card.keyword || '')
  )
}

function buildPosterCards(cards) {
  return (cards || []).slice(0, 10).map((card) => ({
    cardNo: card.cardNo,
    reversed: card.orientation === 'reversed'
  }))
}

function decorateResult(result) {
  if (!result) return result
  return Object.assign({}, result, {
    cards: tarot.withCardImages(result.cards || [])
  })
}

Page({
  data: {
    loading: true,
    error: '',
    spreads: [],
    selectedCode: '',
    question: '',
    drawing: false,
    result: null,
    posterPath: '',
    posterCoverPath: '',
    posterLines: [],
    posterCards: [],
    recordMode: false,
    revealCount: 0,
    revealDone: false,
    zoomVisible: false,
    zoomCard: null
  },

  onLoad(options) {
    this.recordId = options && options.recordId ? String(options.recordId) : ''
    if (this.recordId) {
      auth.ensureLogin()
        .catch(() => {})
        .then(() => this.loadRecord())
      return
    }
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.loadSpreads())
  },

  onUnload() {
    this._unloaded = true
    this.clearRevealTimer()
  },

  loadSpreads() {
    this.setData({ loading: true, error: '' })
    api.getTarotSpreads()
      .then((data) => {
        const spreads = (data.list || []).map((item) => Object.assign({}, item, {
          positionsText: (item.positions || []).join(' · ')
        }))
        this.setData({
          loading: false,
          spreads: spreads,
          selectedCode: spreads.length ? spreads[0].code : ''
        })
      })
      .catch((err) => {
        this.setData({
          loading: false,
          error: (err && err.message) || '加载失败'
        })
      })
  },

  loadRecord() {
    this.setData({ loading: true, error: '' })
    api.getDivinationRecord(this.recordId)
      .then((record) => {
        const result = decorateResult(Object.assign({}, record.result || {}, { recordId: String(record.id) }))
        const total = (result.cards || []).length
        this.clearRevealTimer()
        this.setData({
          loading: false,
          result: result,
          posterLines: buildPosterLines(result),
          posterCards: buildPosterCards(result.cards),
          recordMode: true,
          revealCount: total,
          revealDone: true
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
    else this.loadSpreads()
  },

  selectSpread(e) {
    if (this.data.drawing) return
    const code = e.currentTarget.dataset.code
    if (code) this.setData({ selectedCode: code })
  },

  onQuestionInput(e) {
    this.setData({ question: e.detail.value || '' })
  },

  drawCards() {
    if (this.data.drawing) return
    if (!this.data.selectedCode) {
      wx.showToast({ title: '请先选择牌阵', icon: 'none' })
      return
    }
    this.setData({ drawing: true })
    const startAt = Date.now()
    const finish = (rawResult) => {
      const elapsed = Date.now() - startAt
      const wait = Math.max(0, 700 - elapsed)
      setTimeout(() => {
        if (this._unloaded) return
        const result = decorateResult(rawResult)
        this.clearRevealTimer()
        this.setData({
          drawing: false,
          result: result,
          posterLines: buildPosterLines(result),
          posterCards: buildPosterCards(result.cards),
          recordMode: false,
          revealCount: 0,
          revealDone: false,
          zoomVisible: false,
          zoomCard: null
        })
        this.startReveal((result.cards || []).length)
      }, wait)
    }
    api.drawTarot({
      spreadCode: this.data.selectedCode,
      question: this.data.question.trim() || undefined
    })
      .then(finish)
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ drawing: false })
        wx.showToast({ title: (err && err.message) || '抽牌失败', icon: 'none' })
      })
  },

  startReveal(total) {
    this.clearRevealTimer()
    if (!total) {
      this.setData({ revealDone: true })
      return
    }
    const stepMs = total > 5 ? 340 : 480
    const tick = (shown) => {
      if (shown >= total) {
        this.clearRevealTimer()
        this.setData({ revealCount: total, revealDone: true })
        return
      }
      this.setData({ revealCount: shown })
      this._revealTimer = setTimeout(() => tick(shown + 1), stepMs)
    }
    this._revealTimer = setTimeout(() => tick(1), 420)
  },

  clearRevealTimer() {
    if (this._revealTimer) {
      clearTimeout(this._revealTimer)
      this._revealTimer = null
    }
  },

  onCardTap(e) {
    const index = Number(e.currentTarget.dataset.index)
    if (isNaN(index)) return
    if (!this.data.revealDone) {
      this.clearRevealTimer()
      const total = ((this.data.result && this.data.result.cards) || []).length
      this.setData({ revealCount: total, revealDone: true })
      return
    }
    this.openZoomByIndex(index)
  },

  openZoom(e) {
    const index = Number(e.currentTarget.dataset.index)
    if (isNaN(index)) return
    this.openZoomByIndex(index)
  },

  openZoomByIndex(index) {
    const cards = (this.data.result && this.data.result.cards) || []
    const card = cards[index]
    if (!card) return
    this.setData({
      zoomVisible: true,
      zoomCard: {
        image: card.image,
        nameCn: card.nameCn,
        nameEn: card.nameEn,
        orientation: card.orientation,
        orientationText: card.orientationText,
        keyword: card.keyword,
        position: card.position
      }
    })
  },

  closeZoom() {
    this.setData({ zoomVisible: false })
  },

  noop() {},

  drawAgain() {
    this.clearRevealTimer()
    this.setData({
      result: null,
      posterLines: [],
      posterCards: [],
      recordMode: false,
      revealCount: 0,
      revealDone: false,
      zoomVisible: false,
      zoomCard: null
    })
    if (!this.data.spreads.length) this.loadSpreads()
  },

  goInterpret() {
    const recordId = (this.data.result && this.data.result.recordId) || this.recordId || ''
    if (!recordId) {
      wx.showToast({ title: '暂无法解读，请重新抽牌', icon: 'none' })
      return
    }
    wx.navigateTo({ url: '/pages/divination/interpret?recordId=' + recordId + '&category=tarot' })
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
    const share = { title: result ? '塔罗牌 · ' + result.spreadName : '算什么 · 塔罗牌' }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  },

  onShareAppMessage() {
    const result = this.data.result
    const share = {
      title: result ? '塔罗牌 · ' + result.spreadName : '塔罗牌抽牌',
      path: '/pages/divination/tarot'
    }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  }
})
