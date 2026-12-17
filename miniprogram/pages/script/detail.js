const api = require('../../utils/api')
const auth = require('../../utils/auth')
const scriptUtil = require('../../utils/script')

Page({
  data: {
    id: '',
    script: null,
    loading: true,
    creating: false
  },

  onLoad(options) {
    this.setData({ id: options.id || '' })
    this.enableShareMenu()
    auth.ensureLogin()
      .then(() => this.load())
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '登录失败', icon: 'none' })
      })
  },

  enableShareMenu() {
    if (typeof wx.showShareMenu !== 'function') return
    wx.showShareMenu({
      withShareTicket: true,
      menus: ['shareAppMessage', 'shareTimeline']
    })
  },

  load() {
    if (!this.data.id) {
      this.setData({ loading: false })
      return
    }
    this.setData({ loading: true })
    api.getScriptDetail(this.data.id)
      .then((data) => {
        this.setData({
          script: scriptUtil.decorateScriptDetail(data),
          loading: false
        })
      })
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  createRoom() {
    if (this.data.creating || !this.data.script) return
    if (this.data.script.gameMode !== 'multi') {
      wx.showToast({ title: '单人推理无需创建房间', icon: 'none' })
      return
    }
    this.setData({ creating: true })
    api.createScriptRoom(this.data.id)
      .then((state) => {
        const room = state && state.room
        if (!room) throw new Error('创建房间失败')
        wx.navigateTo({ url: '/pages/script/room?id=' + room.id })
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '创建房间失败', icon: 'none' })
      })
      .finally(() => {
        this.setData({ creating: false })
      })
  },

  onShareAppMessage() {
    const script = this.data.script
    const payload = {
      title: script ? script.title : '剧本杀',
      path: '/pages/script/detail?id=' + this.data.id
    }
    if (script && script.coverUrl) payload.imageUrl = script.coverUrl
    return payload
  },

  onShareTimeline() {
    const script = this.data.script
    const payload = {
      title: script ? script.title : '剧本杀',
      query: 'id=' + this.data.id
    }
    if (script && script.coverUrl) payload.imageUrl = script.coverUrl
    return payload
  }
})
