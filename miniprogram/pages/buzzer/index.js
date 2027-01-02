const api = require('../../utils/api')
const auth = require('../../utils/auth')

const ROUND_STATUS_TEXT = {
  idle: '等待中',
  ready: '红灯准备',
  running: '抢答中',
  judging: '待判定'
}

Page({
  data: {
    loading: true,
    error: '',
    channels: [],
    channelName: '',
    joinCode: '',
    creating: false,
    joining: false
  },

  onLoad() {
    this._unloaded = false
  },

  onShow() {
    auth.ensureLogin()
      .catch(() => {})
      .then(() => {
        this.loadChannels()
        this.startPoll()
      })
  },

  onHide() {
    this.stopPoll()
  },

  onUnload() {
    this._unloaded = true
    this.stopPoll()
  },

  startPoll() {
    this.stopPoll()
    this._timer = setInterval(() => {
      if (!this.data.creating && !this.data.joining && !this.data.loading) {
        this.loadChannels(true)
      }
    }, 4000)
  },

  stopPoll() {
    if (this._timer) {
      clearInterval(this._timer)
      this._timer = null
    }
  },

  loadChannels(silent) {
    if (!silent) this.setData({ loading: !this.data.channels.length, error: '' })
    return api.getBuzzerChannels()
      .then((data) => {
        if (this._unloaded) return
        const channels = (data.list || []).map((item) => Object.assign({}, item, {
          statusText: ROUND_STATUS_TEXT[item.roundStatus] || '等待中'
        }))
        this.setData({ loading: false, error: '', channels: channels })
      })
      .catch((err) => {
        if (this._unloaded || silent) return
        this.setData({
          loading: false,
          error: (err && err.message) || '加载失败'
        })
      })
  },

  retryLoad() {
    this.loadChannels()
  },

  onNameInput(e) {
    this.setData({ channelName: e.detail.value || '' })
  },

  onCodeInput(e) {
    this.setData({ joinCode: e.detail.value || '' })
  },

  createChannel() {
    if (this.data.creating) return
    const name = (this.data.channelName || '').trim()
    if (!name) {
      wx.showToast({ title: '请输入频道名称', icon: 'none' })
      return
    }
    this.setData({ creating: true })
    api.createBuzzerChannel({ name: name })
      .then((data) => {
        if (this._unloaded) return
        this.setData({ creating: false, channelName: '' })
        this.enterChannel(data.channel.id)
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ creating: false })
        wx.showToast({ title: (err && err.message) || '创建失败', icon: 'none' })
      })
  },

  joinByCode() {
    if (this.data.joining) return
    const code = (this.data.joinCode || '').trim()
    if (!/^\d{6}$/.test(code)) {
      wx.showToast({ title: '请输入6位频道号', icon: 'none' })
      return
    }
    this.setData({ joining: true })
    api.joinBuzzerChannel({ code: code })
      .then((data) => {
        if (this._unloaded) return
        this.setData({ joining: false, joinCode: '' })
        this.enterChannel(data.channel.id)
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ joining: false })
        wx.showToast({ title: (err && err.message) || '加入失败', icon: 'none' })
      })
  },

  joinChannel(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    const item = (this.data.channels || []).find((row) => row.id === id)
    if (item && item.joined) {
      this.enterChannel(id)
      return
    }
    if (this.data.joining) return
    this.setData({ joining: true })
    api.joinBuzzerChannel({ channelId: id })
      .then((data) => {
        if (this._unloaded) return
        this.setData({ joining: false })
        this.enterChannel(data.channel.id)
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ joining: false })
        wx.showToast({ title: (err && err.message) || '加入失败', icon: 'none' })
      })
  },

  enterChannel(id) {
    wx.navigateTo({ url: '/pages/buzzer/room?id=' + id })
  },

  onPullDownRefresh() {
    Promise.resolve(this.loadChannels()).then(() => wx.stopPullDownRefresh())
  },

  onShareAppMessage() {
    return {
      title: '快抢答 · 一起来抢答',
      path: '/pages/buzzer/index'
    }
  }
})
