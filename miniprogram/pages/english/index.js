const api = require('../../utils/api')

const LEVEL_META = [
  { code: 'A1', name: 'A1 入门', emoji: '🌱', desc: '基础词汇与短句', theme: 'a1' },
  { code: 'A2', name: 'A2 基础', emoji: '🌿', desc: '日常短文与简单故事', theme: 'a2' },
  { code: 'B1', name: 'B1 中级', emoji: '🌼', desc: '常见话题与段落理解', theme: 'b1' },
  { code: 'B2', name: 'B2 中高级', emoji: '🔥', desc: '较长文章与逻辑推理', theme: 'b2' },
  { code: 'C1', name: 'C1 高级', emoji: '💎', desc: '复杂表达与深层理解', theme: 'c1' },
  { code: 'C2', name: 'C2 精通', emoji: '👑', desc: '学术与高难度文章', theme: 'c2' }
]

Page({
  data: {
    loading: true,
    error: '',
    levels: LEVEL_META.map((item) => Object.assign({}, item, {
      clozeCount: 0,
      readingCount: 0,
      total: 0
    }))
  },

  onLoad() {
    this.loadLevels()
  },

  onShow() {
    if (this._loaded) this.loadLevels()
  },

  loadLevels() {
    this.setData({ loading: true, error: '' })
    api.getEnglishLevels()
      .then((data) => {
        const map = {}
        ;(data.levels || []).forEach((item) => {
          map[item.code] = item
        })
        const levels = LEVEL_META.map((item) => {
          const info = map[item.code] || {}
          const counts = info.counts || {}
          return Object.assign({}, item, {
            clozeCount: counts.cloze || 0,
            readingCount: counts.reading || 0,
            total: info.total || 0
          })
        })
        this._loaded = true
        this.setData({ loading: false, levels: levels })
      })
      .catch((err) => {
        this._loaded = true
        this.setData({
          loading: false,
          error: (err && err.message) || '加载失败'
        })
      })
  },

  retryLoad() {
    this.loadLevels()
  },

  openLevel(e) {
    const level = e.currentTarget.dataset.level
    if (!level) return
    wx.navigateTo({ url: '/pages/english/list?level=' + level })
  },

  onShareAppMessage() {
    return {
      title: '单向历 · 完形填空与阅读理解',
      path: '/pages/english/index'
    }
  }
})
