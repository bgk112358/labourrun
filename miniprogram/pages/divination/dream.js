const api = require('../../utils/api')
const auth = require('../../utils/auth')

const FALLBACK_HOT = ['蛇', '掉牙', '被追', '飞翔', '水', '考试', '房子', '前任', '死亡', '哭', '鱼', '龙']

function decorateResult(result) {
  if (!result) return null
  const symbols = result.symbols || []
  const matched = (result.matched || []).map((item) => Object.assign({}, item, {
    luckClass: item.luck === '吉' ? 'good' : item.luck === '凶' ? 'bad' : 'neutral'
  }))
  const posterLines = [
    '梦境：' + (result.dreamText || ''),
    '梦象：' + (symbols.length ? symbols.join('、') : '未匹配到具体梦象'),
    '整体倾向：' + (result.luckLevel || '待细品')
  ]
  return Object.assign({}, result, {
    matched: matched,
    posterLines: posterLines,
    posterTitle: symbols.length ? symbols.slice(0, 3).join(' · ') : '梦境解析',
    posterDream: {
      title: symbols.length ? symbols.slice(0, 3).join(' · ') : '梦境解析',
      luckLevel: result.luckLevel || '待细品',
      symbols: symbols.slice(0, 4)
    }
  })
}

Page({
  data: {
    loading: true,
    error: '',
    dreamText: '',
    hotList: [],
    submitting: false,
    result: null,
    posterPath: '',
    posterCoverPath: '',
    recordMode: false
  },

  onLoad(options) {
    this._unloaded = false
    this.recordId = options && options.recordId ? String(options.recordId) : ''
    auth.ensureLogin()
      .catch(() => {})
      .then(() => {
        if (this.recordId) this.loadRecord()
        else {
          this.setData({ loading: false, hotList: FALLBACK_HOT })
          this.loadHot()
        }
      })
  },

  onUnload() {
    this._unloaded = true
  },

  loadHot() {
    api.getDreamHot()
      .then((data) => {
        const list = (data.list || []).map((item) => item.keyword).filter((item) => item)
        if (list.length) this.setData({ hotList: list })
      })
      .catch(() => {})
  },

  loadRecord() {
    this.setData({ loading: true, error: '' })
    api.getDivinationRecord(this.recordId)
      .then((record) => {
        const result = decorateResult(Object.assign({}, record.result || {}, { recordId: String(record.id) }))
        this.setData({
          loading: false,
          result: result,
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
    else this.setData({ error: '', loading: false, hotList: FALLBACK_HOT })
  },

  onDreamInput(e) {
    this.setData({ dreamText: e.detail.value || '' })
  },

  tapHot(e) {
    const keyword = e.currentTarget.dataset.keyword
    if (!keyword) return
    let text = (this.data.dreamText || '').trim()
    if (text.indexOf(keyword) > -1) return
    if (!text) text = '梦见' + keyword
    else text = text.replace(/[，。,\s]+$/, '') + '，' + keyword
    if (text.length > 300) text = text.slice(0, 300)
    this.setData({ dreamText: text })
  },

  analyzeDream() {
    if (this.data.submitting) return
    const text = (this.data.dreamText || '').trim()
    if (text.length < 2) {
      wx.showToast({ title: '请先描述一下你的梦境', icon: 'none' })
      return
    }
    this.setData({ submitting: true })
    const startAt = Date.now()
    api.analyzeDream({ dream: text })
      .then((result) => {
        const wait = Math.max(0, 650 - (Date.now() - startAt))
        setTimeout(() => {
          if (this._unloaded) return
          this.setData({
            submitting: false,
            result: decorateResult(result),
            recordMode: false
          })
          wx.pageScrollTo({ scrollTop: 0, duration: 200 })
        }, wait)
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ submitting: false })
        wx.showToast({ title: (err && err.message) || '解梦失败', icon: 'none' })
      })
  },

  analyzeAgain() {
    this.setData({ result: null, recordMode: false })
  },

  goInterpret() {
    const recordId = (this.data.result && this.data.result.recordId) || this.recordId || ''
    if (!recordId) {
      wx.showToast({ title: '暂无法解读，请重新解梦', icon: 'none' })
      return
    }
    wx.navigateTo({ url: '/pages/divination/interpret?recordId=' + recordId + '&category=dream' })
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
      title: result && result.symbols && result.symbols.length
        ? '周公解梦 · ' + result.symbols.slice(0, 3).join('、')
        : '算什么 · 周公解梦'
    }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  },

  onShareAppMessage() {
    const result = this.data.result
    const share = {
      title: result && result.symbols && result.symbols.length
        ? '周公解梦 · ' + result.symbols.slice(0, 3).join('、')
        : '周公解梦',
      path: '/pages/divination/dream'
    }
    if (this.data.posterCoverPath) share.imageUrl = this.data.posterCoverPath
    return share
  }
})
