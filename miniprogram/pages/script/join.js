const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')
const scriptUtil = require('../../utils/script')

Page({
  data: {
    code: '',
    preview: null,
    loading: true,
    joining: false,
    error: ''
  },

  onLoad(options) {
    let code = options.code || ''
    try {
      code = decodeURIComponent(code)
    } catch (e) {}
    code = String(code || '').trim().toUpperCase()
    this.setData({ code: code })
    if (!code) {
      this.setData({ loading: false, error: '缺少房间码' })
      return
    }
    auth.ensureLogin()
      .then(() => this.loadPreview())
      .catch((err) => {
        this.setData({ loading: false, error: err.message || '登录失败' })
      })
  },

  loadPreview() {
    if (!this.data.code) return
    this.setData({ loading: true, error: '' })
    api.previewScriptRoom(this.data.code)
      .then((data) => {
        if (data.joined) {
          const target = data.status === 'waiting'
            ? '/pages/script/room?id='
            : '/pages/script/game?id='
          wx.redirectTo({ url: target + data.roomId })
          return
        }
        let cannotJoinReason = ''
        if (!data.canJoin) {
          if (data.status === 'waiting') cannotJoinReason = '房间人数已满'
          else if (data.status === 'playing') cannotJoinReason = '游戏已经开始，无法加入'
          else if (data.status === 'finished') cannotJoinReason = '游戏已经结束'
          else if (data.status === 'dissolved') cannotJoinReason = '房间已解散'
          else cannotJoinReason = '当前无法加入该房间'
        }
        this.setData({
          loading: false,
          preview: Object.assign({}, data, {
            coverUrl: format.resolveImageUrl(data.coverUrl),
            statusText: scriptUtil.ROOM_STATUS_TEXT[data.status] || data.status,
            cannotJoinReason: cannotJoinReason
          })
        })
      })
      .catch((err) => {
        this.setData({
          loading: false,
          error: err.message || '房间不存在，请检查房间码'
        })
      })
  },

  joinRoom() {
    if (this.data.joining || !this.data.preview || !this.data.preview.canJoin) return
    this.setData({ joining: true })
    api.joinScriptRoom(this.data.code)
      .then((state) => {
        const room = state && state.room
        if (!room) throw new Error('加入房间失败')
        wx.redirectTo({ url: '/pages/script/room?id=' + room.id })
      })
      .catch((err) => {
        this.setData({ joining: false })
        wx.showToast({ title: err.message || '加入失败', icon: 'none' })
      })
  },

  retry() {
    if (!this.data.code) {
      this.goIndex()
      return
    }
    this.loadPreview()
  },

  goIndex() {
    wx.switchTab({ url: '/pages/script/index' })
  }
})
