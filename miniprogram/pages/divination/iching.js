const api = require('../../utils/api')
const auth = require('../../utils/auth')

function decorateResult(result) {
  if (!result) return null
  const linesTopDown = (result.lines || []).slice().reverse().map((line) =>
    Object.assign({}, line, {
      bar: line.yinYang === 'yang' ? '━━━━━━' : '━━  ━━'
    })
  )
  const changedLinesTopDown = result.changed
    ? linesTopDown.map((line) => ({
        position: line.position,
        yinYang: line.moving ? (line.yinYang === 'yang' ? 'yin' : 'yang') : line.yinYang,
        moving: false
      }))
    : []
  const hexCards = [
    {
      key: 'original',
      label: '本卦',
      name: result.original.fullName,
      symbol: result.original.symbol,
      lines: linesTopDown
    }
  ]
  if (result.changed) {
    hexCards.push({
      key: 'changed',
      label: '变卦',
      name: result.changed.fullName,
      symbol: result.changed.symbol,
      lines: changedLinesTopDown
    })
  }
  const posterHexagrams = hexCards.map((card) => ({
    label: card.label,
    name: card.name,
    symbol: card.symbol,
    lines: card.lines
  }))
  const movingText = (result.movingLines || []).join('、')
  const posterLines = [
    '本卦：' + result.original.fullName + '（' + (result.original.keywords || '') + '）'
  ]
  if (result.changed) posterLines.push('变卦：' + result.changed.fullName)
  posterLines.push('动爻：' + (movingText || '无'))
  if (result.question) posterLines.push('问题：' + result.question)
  return Object.assign({}, result, {
    linesTopDown: linesTopDown,
    changedLinesTopDown: changedLinesTopDown,
    hexCards: hexCards,
    posterHexagrams: posterHexagrams,
    movingText: movingText,
    posterLines: posterLines
  })
}

Page({
  data: {
    loading: true,
    error: '',
    method: 'coins',
    question: '',
    casting: false,
    result: null,
    posterPath: '',
    posterCoverPath: '',
    recordMode: false,
    revealCount: 0,
    revealDone: false,
    hexagrams: [],
    libraryVisible: false,
    librarySelected: null
  },

  onLoad(options) {
    this._unloaded = false
    this.recordId = options && options.recordId ? String(options.recordId) : ''
    auth.ensureLogin()
      .catch(() => {})
      .then(() => {
        if (this.recordId) this.loadRecord()
        else this.loadHexagrams()
      })
  },

  onUnload() {
    this._unloaded = true
    this.clearRevealTimer()
  },

  loadHexagrams() {
    this.setData({ loading: true, error: '' })
    api.getIChingHexagrams()
      .then((data) => {
        this.setData({ loading: false, hexagrams: data.list || [] })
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
    Promise.all([api.getIChingHexagrams(), api.getDivinationRecord(this.recordId)])
      .then(([library, record]) => {
        const result = decorateResult(Object.assign({}, record.result || {}, { recordId: String(record.id) }))
        const total = (result.hexCards || []).length
        this.clearRevealTimer()
        this.setData({
          loading: false,
          hexagrams: (library && library.list) || [],
          result: result,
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
    else this.loadHexagrams()
  },

  selectMethod(e) {
    if (this.data.casting) return
    const method = e.currentTarget.dataset.method
    if (method) this.setData({ method: method })
  },

  onQuestionInput(e) {
    this.setData({ question: e.detail.value || '' })
  },

  castHexagram() {
    if (this.data.casting) return
    this.setData({ casting: true })
    const startAt = Date.now()
    api.castIChing({
      method: this.data.method,
      question: this.data.question.trim() || undefined
    })
      .then((result) => {
        const wait = Math.max(0, 700 - (Date.now() - startAt))
        setTimeout(() => {
          if (this._unloaded) return
          const decorated = decorateResult(result)
          this.clearRevealTimer()
          this.setData({
            casting: false,
            result: decorated,
            recordMode: false,
            revealCount: 0,
            revealDone: false
          })
          this.startReveal((decorated.hexCards || []).length)
        }, wait)
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ casting: false })
        wx.showToast({ title: (err && err.message) || '起卦失败', icon: 'none' })
      })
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
      if (this._unloaded) return
      if (shown >= total) {
        this.clearRevealTimer()
        this.setData({ revealCount: total, revealDone: true })
        return
      }
      this.setData({ revealCount: shown })
      this._revealTimer = setTimeout(() => tick(shown + 1), 520)
    }
    this._revealTimer = setTimeout(() => tick(1), 420)
  },

  onHexCardTap() {
    if (this.data.revealDone) return
    this.clearRevealTimer()
    const total = ((this.data.result && this.data.result.hexCards) || []).length
    this.setData({ revealCount: total, revealDone: true })
  },

  castAgain() {
    this.clearRevealTimer()
    this.setData({ result: null, recordMode: false, revealCount: 0, revealDone: false })
    if (!this.data.hexagrams.length) this.loadHexagrams()
  },

  goInterpret() {
    const recordId = (this.data.result && this.data.result.recordId) || this.recordId || ''
    if (!recordId) {
      wx.showToast({ title: '暂无法解读，请重新起卦', icon: 'none' })
      return
    }
    wx.navigateTo({ url: '/pages/divination/interpret?recordId=' + recordId + '&category=iching' })
  },

  openLibrary() {
    this.setData({ libraryVisible: true, librarySelected: null })
  },

  closeLibrary() {
    this.setData({ libraryVisible: false, librarySelected: null })
  },

  selectLibraryHex(e) {
    const seq = Number(e.currentTarget.dataset.seq)
    const item = (this.data.hexagrams || []).find((row) => row.seq === seq)
    if (item) this.setData({ librarySelected: item })
  },

  backLibraryList() {
    this.setData({ librarySelected: null })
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
    const share = { title: result && result.original ? '周易 · ' + result.original.fullName : '算什么 · 周易' }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  },

  onShareAppMessage() {
    const result = this.data.result
    const share = {
      title: result && result.original ? '周易 · ' + result.original.fullName : '周易六十四卦',
      path: '/pages/divination/iching'
    }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  }
})
