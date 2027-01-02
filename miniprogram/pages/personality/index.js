const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')

const PROGRESS_KEY = 'personality_progress_v1'

function decorateRecord(item) {
  return Object.assign({}, item, {
    typeEmoji: item.typeEmoji || '✨',
    timeText: item.completedAt ? format.formatDateTime(item.completedAt) : ''
  })
}

Page({
  data: {
    loading: true,
    records: [],
    hasProgress: false,
    progressIndex: 0,
    total: 93
  },

  onLoad() {
    this.refreshProgress()
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.loadMine())
  },

  onShow() {
    this.refreshProgress()
    if (this._loaded) this.loadMine()
  },

  refreshProgress() {
    let saved = null
    try {
      saved = wx.getStorageSync(PROGRESS_KEY)
    } catch (e) {
      saved = null
    }
    if (saved && saved.answers && typeof saved.index === 'number' && saved.total) {
      const total = Number(saved.total) || 93
      const index = Math.min(Math.max(0, Number(saved.index) || 0), total - 1)
      this.setData({
        hasProgress: true,
        progressIndex: index + 1,
        total: total
      })
      return
    }
    this.setData({ hasProgress: false, progressIndex: 0, total: 93 })
  },

  loadMine() {
    api.getPersonalityMine({ page: 1, pageSize: 10 })
      .then((data) => {
        this._loaded = true
        this.setData({
          loading: false,
          records: (data.list || []).map(decorateRecord)
        })
      })
      .catch(() => {
        this._loaded = true
        this.setData({ loading: false })
      })
  },

  startTest() {
    wx.removeStorageSync(PROGRESS_KEY)
    wx.navigateTo({ url: '/pages/personality/quiz?restart=1' })
  },

  continueTest() {
    wx.navigateTo({ url: '/pages/personality/quiz' })
  },

  openResult(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    wx.navigateTo({ url: '/pages/personality/result?id=' + id })
  },

  onShareAppMessage() {
    return {
      title: '测测你的性格小宇宙 ✨',
      path: '/pages/personality/index'
    }
  }
})
