const api = require('../../utils/api')
const auth = require('../../utils/auth')
const scriptUtil = require('../../utils/script')

Page({
  data: {
    id: '',
    loading: true,
    error: '',
    script: null
  },

  onLoad(options) {
    this._loaded = false
    const id = (options && options.id) || ''
    this.setData({ id: id })
    if (!id) {
      this.setData({ loading: false, error: '剧本不存在或已下架' })
      return
    }
    this.enableShareMenu()
    auth.ensureLogin()
      .then(() => this.load(false))
      .catch((err) => {
        this.setData({ loading: false, error: (err && err.message) || '登录失败' })
      })
  },

  onShow() {
    if (this._loaded && this.data.id) {
      this.load(true)
    }
  },

  enableShareMenu() {
    if (typeof wx.showShareMenu !== 'function') return
    wx.showShareMenu({
      withShareTicket: true,
      menus: ['shareAppMessage', 'shareTimeline']
    })
  },

  load(silent) {
    if (!this.data.id) return
    if (!silent) this.setData({ loading: true, error: '' })
    api.getScriptDetail(this.data.id)
      .then((data) => {
        if (!data || data.gameMode !== 'solo') {
          wx.redirectTo({ url: '/pages/script/detail?id=' + this.data.id })
          return
        }
        this._loaded = true
        this.setData({
          loading: false,
          error: '',
          script: scriptUtil.decorateSoloDetail(data)
        })
      })
      .catch((err) => {
        if (silent) return
        this.setData({
          loading: false,
          error: (err && err.message) || '加载失败'
        })
      })
  },

  retryLoad() {
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.load(false))
  },

  startPlay() {
    if (!this.data.script) return
    wx.navigateTo({ url: '/pages/script/solo-play?id=' + this.data.id })
  },

  previewImages(urls, current) {
    if (!urls || !urls.length) return
    if (typeof wx.previewImage === 'function') {
      wx.previewImage({ current: current || urls[0], urls: urls })
    }
  },

  previewClueImage(e) {
    const clueIndex = Number(e.currentTarget.dataset.clueIndex)
    const imageIndex = Number(e.currentTarget.dataset.imageIndex) || 0
    const script = this.data.script
    const clues = script && script.soloClues ? script.soloClues : []
    const clue = clues[clueIndex]
    const urls = clue && clue.imageUrls ? clue.imageUrls : []
    if (!urls.length) return
    const safeIndex = Math.min(Math.max(imageIndex, 0), urls.length - 1)
    this.previewImages(urls, urls[safeIndex])
  },

  goIndex() {
    wx.switchTab({ url: '/pages/script/index' })
  },

  onShareAppMessage() {
    const script = this.data.script
    const payload = {
      title: script ? script.title : '单人推理',
      path: '/pages/script/solo-detail?id=' + this.data.id
    }
    if (script && script.coverUrl) payload.imageUrl = script.coverUrl
    return payload
  },

  onShareTimeline() {
    const script = this.data.script
    const payload = {
      title: script ? script.title : '单人推理',
      query: 'id=' + this.data.id
    }
    if (script && script.coverUrl) payload.imageUrl = script.coverUrl
    return payload
  }
})
