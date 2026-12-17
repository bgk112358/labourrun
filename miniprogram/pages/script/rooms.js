const api = require('../../utils/api')
const auth = require('../../utils/auth')
const scriptUtil = require('../../utils/script')

Page({
  data: {
    activeTab: 'active',
    list: [],
    loading: true,
    error: ''
  },

  onShow() {
    auth.ensureLogin()
      .then(() => this.load())
      .catch((err) => {
        this.setData({ loading: false, error: err.message || '登录失败' })
      })
  },

  switchTab(e) {
    const tab = e.currentTarget.dataset.tab
    if (!tab || tab === this.data.activeTab) return
    this.setData({ activeTab: tab })
    this.load()
  },

  load() {
    this.setData({ loading: true, error: '' })
    api.getMyScriptRooms(this.data.activeTab)
      .then((data) => {
        const list = (data.list || []).map(scriptUtil.decorateMyRoom)
        this.setData({ list: list, loading: false })
      })
      .catch((err) => {
        this.setData({
          loading: false,
          error: err.message || '加载失败'
        })
      })
  },

  openRoom(e) {
    const id = e.currentTarget.dataset.id
    const item = this.data.list.find((row) => row.id === id)
    if (!item) return
    if (item.status === 'waiting') {
      wx.navigateTo({ url: '/pages/script/room?id=' + id })
      return
    }
    if (item.status === 'playing' || item.status === 'finished') {
      wx.navigateTo({ url: '/pages/script/game?id=' + id })
      return
    }
    wx.showToast({ title: '房间已解散', icon: 'none' })
  },

  goIndex() {
    wx.switchTab({ url: '/pages/script/index' })
  },

  retryLoad() {
    this.load()
  },

  onPullDownRefresh() {
    this.load()
    setTimeout(() => wx.stopPullDownRefresh(), 600)
  }
})
