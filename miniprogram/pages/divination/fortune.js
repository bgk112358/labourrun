const api = require('../../utils/api')
const auth = require('../../utils/auth')

function levelTone(level) {
  const text = String(level || '')
  if (text.indexOf('下') > -1) return 'low'
  if (text.indexOf('中') > -1) return 'mid'
  return 'high'
}

function decorateResult(result) {
  if (!result) return null
  const lines = (result.poemLines || []).slice()
  const posterLines = [
    '第' + result.signNo + '签 · ' + result.title + '（' + result.level + '）',
    '签诗：' + lines.join('，'),
    '解曰：' + (result.meaning || '')
  ]
  if (result.advice) posterLines.push('断曰：' + result.advice)
  if (result.question) posterLines.push('所问：' + result.question)
  return Object.assign({}, result, {
    tone: levelTone(result.level),
    posterLines: posterLines,
    posterFortune: {
      no: result.signNo,
      title: result.title,
      level: result.level,
      poemLines: lines
    }
  })
}

Page({
  data: {
    loading: true,
    error: '',
    question: '',
    drawing: false,
    result: null,
    posterPath: '',
    posterCoverPath: '',
    recordMode: false,
    revealCount: 0,
    revealDone: false
  },

  onLoad(options) {
    this._unloaded = false
    this.recordId = options && options.recordId ? String(options.recordId) : ''
    auth.ensureLogin()
      .catch(() => {})
      .then(() => {
        if (this.recordId) this.loadRecord()
        else this.setData({ loading: false })
      })
  },

  onUnload() {
    this._unloaded = true
    this.clearRevealTimer()
  },

  loadRecord() {
    this.setData({ loading: true, error: '' })
    api.getDivinationRecord(this.recordId)
      .then((record) => {
        const result = decorateResult(Object.assign({}, record.result || {}, { recordId: String(record.id) }))
        this.clearRevealTimer()
        this.setData({
          loading: false,
          result: result,
          recordMode: true,
          revealCount: 1,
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
    else this.setData({ error: '', loading: false })
  },

  onQuestionInput(e) {
    this.setData({ question: e.detail.value || '' })
  },

  drawSign() {
    if (this.data.drawing) return
    this.setData({ drawing: true })
    const startAt = Date.now()
    api.drawFortune({ question: this.data.question.trim() || undefined })
      .then((result) => {
        const wait = Math.max(0, 900 - (Date.now() - startAt))
        setTimeout(() => {
          if (this._unloaded) return
          const decorated = decorateResult(result)
          this.clearRevealTimer()
          this.setData({
            drawing: false,
            result: decorated,
            recordMode: false,
            revealCount: 0,
            revealDone: false
          })
          this.startReveal()
          wx.pageScrollTo({ scrollTop: 0, duration: 200 })
        }, wait)
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ drawing: false })
        wx.showToast({ title: (err && err.message) || '抽签失败', icon: 'none' })
      })
  },

  clearRevealTimer() {
    if (this._revealTimer) {
      clearTimeout(this._revealTimer)
      this._revealTimer = null
    }
  },

  startReveal() {
    this.clearRevealTimer()
    this._revealTimer = setTimeout(() => {
      if (this._unloaded) return
      this._revealTimer = null
      this.setData({ revealCount: 1, revealDone: true })
    }, 520)
  },

  onSignCardTap() {
    if (this.data.revealDone) return
    this.clearRevealTimer()
    this.setData({ revealCount: 1, revealDone: true })
  },

  drawAgain() {
    this.clearRevealTimer()
    this.setData({ result: null, recordMode: false, revealCount: 0, revealDone: false })
  },

  goInterpret() {
    const recordId = (this.data.result && this.data.result.recordId) || this.recordId || ''
    if (!recordId) {
      wx.showToast({ title: '暂无法解读，请重新摇签', icon: 'none' })
      return
    }
    wx.navigateTo({ url: '/pages/divination/interpret?recordId=' + recordId + '&category=fortune' })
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
      title: result ? '玄武解签 · 第' + result.signNo + '签 ' + result.title : '算什么 · 玄武解签'
    }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  },

  onShareAppMessage() {
    const result = this.data.result
    const share = {
      title: result ? '玄武解签 · 第' + result.signNo + '签 ' + result.title : '玄武解签',
      path: '/pages/divination/fortune'
    }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  }
})
