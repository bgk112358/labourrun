const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')
const scriptUtil = require('../../utils/script')

const POLL_INTERVAL = 5000

function decorateRoom(item) {
  const playerCount = Number(item.playerCount) || 0
  const roleCount = Number(item.roleCount) || 0
  const joined = Boolean(item.joined)
  const full = roleCount > 0 && playerCount >= roleCount
  let actionText = '加入房间'
  if (joined) actionText = '进入大厅'
  else if (full) actionText = '已满'
  return Object.assign({}, item, {
    coverUrl: format.resolveImageUrl(item.coverUrl),
    hostName: item.host && item.host.nickname ? item.host.nickname : '微信用户',
    playerCount: playerCount,
    roleCount: roleCount,
    joined: joined,
    full: full,
    elapsedText: scriptUtil.formatElapsed(
      Math.max(0, 86400 - (Number(item.remainingSeconds) || 0))
    ),
    actionText: actionText
  })
}

function mergeRooms(base, incoming) {
  const seen = {}
  return base.concat(incoming).filter((item) => {
    if (seen[item.roomId]) return false
    seen[item.roomId] = true
    return true
  })
}

Page({
  data: {
    list: [],
    loading: true,
    loadingMore: false,
    error: '',
    enabled: true,
    page: 1,
    pageSize: 20,
    total: 0,
    hasMore: false,
    joiningRoomId: ''
  },

  onLoad() {
    this._timer = null
    this._fetching = false
    this._loadedOnce = false
    this._hidden = false
  },

  onShow() {
    this._hidden = false
    auth.ensureLogin()
      .then(() => {
        if (this._hidden) return
        this.startPolling()
      })
      .catch((err) => {
        if (this._loadedOnce) return
        this.setData({ loading: false, error: (err && err.message) || '登录失败' })
      })
  },

  onHide() {
    this._hidden = true
    this.stopPolling()
  },

  onUnload() {
    this._hidden = true
    this.stopPolling()
  },

  startPolling() {
    this.stopPolling()
    if (!this._loadedOnce) {
      this.setData({ loading: true, error: '' })
    }
    this.refreshLoaded(this._loadedOnce)
    this._timer = setInterval(() => {
      this.refreshLoaded(true)
    }, POLL_INTERVAL)
  },

  stopPolling() {
    if (this._timer) {
      clearInterval(this._timer)
      this._timer = null
    }
  },

  async refreshLoaded(silent) {
    if (this._fetching) return
    this._fetching = true
    try {
      const targetPage = Math.max(1, this.data.page || 1)
      let enabled = true
      let total = 0
      let hasMore = false
      let rooms = []
      for (let page = 1; page <= targetPage; page++) {
        const data = await api.getPublicScriptRooms({
          page: page,
          pageSize: this.data.pageSize
        })
        enabled = data && data.enabled !== false
        if (!enabled) {
          rooms = []
          total = 0
          hasMore = false
          break
        }
        const items = (data.list || []).map(decorateRoom)
        rooms = mergeRooms(rooms, items)
        total = data.total || 0
        hasMore = Boolean(data.hasMore)
        if (!hasMore) break
      }
      this._loadedOnce = true
      this.setData({
        loading: false,
        loadingMore: false,
        error: '',
        enabled: enabled,
        list: enabled ? rooms : [],
        page: targetPage,
        total: total,
        hasMore: enabled ? hasMore : false
      })
    } catch (err) {
      if (!silent || !this._loadedOnce) {
        this.setData({
          loading: false,
          loadingMore: false,
          error: (err && err.message) || '加载失败'
        })
      }
    } finally {
      this._fetching = false
    }
  },

  loadMore() {
    if (this._fetching || this.data.loading || this.data.loadingMore) return
    if (!this.data.hasMore || !this.data.enabled) return
    const nextPage = (this.data.page || 1) + 1
    this._fetching = true
    this.setData({ loadingMore: true })
    api.getPublicScriptRooms({
      page: nextPage,
      pageSize: this.data.pageSize
    })
      .then((data) => {
        if (data && data.enabled === false) {
          this.setData({
            enabled: false,
            list: [],
            total: 0,
            hasMore: false,
            loadingMore: false
          })
          return
        }
        const items = (data.list || []).map(decorateRoom)
        this.setData({
          list: mergeRooms(this.data.list, items),
          page: nextPage,
          total: (data && data.total) || 0,
          hasMore: Boolean(data && data.hasMore),
          loadingMore: false
        })
      })
      .catch((err) => {
        this.setData({ loadingMore: false })
        wx.showToast({ title: (err && err.message) || '加载更多失败', icon: 'none' })
      })
      .finally(() => {
        this._fetching = false
      })
  },

  joinRoom(e) {
    const roomId = e.currentTarget.dataset.id
    const room = (this.data.list || []).find((item) => item.roomId === roomId)
    if (!room || this.data.joiningRoomId) return
    if (!this.data.enabled) {
      wx.showToast({ title: '公开房间功能暂未开启', icon: 'none' })
      return
    }
    if (room.joined) {
      wx.navigateTo({ url: '/pages/script/room?id=' + room.roomId })
      return
    }
    if (room.full) {
      wx.showToast({ title: '房间已满', icon: 'none' })
      this.refreshLoaded(true)
      return
    }
    this.setData({ joiningRoomId: room.roomId })
    api.joinScriptRoom(room.roomCode)
      .then((state) => {
        const target = state && state.room ? state.room.id : room.roomId
        wx.navigateTo({ url: '/pages/script/room?id=' + target })
      })
      .catch((err) => {
        wx.showToast({ title: (err && err.message) || '加入失败', icon: 'none' })
        this.refreshLoaded(true)
      })
      .finally(() => {
        this.setData({ joiningRoomId: '' })
      })
  },

  retryLoad() {
    this.setData({ loading: true, error: '' })
    auth.ensureLogin()
      .catch(() => {})
      .then(() => {
        if (!this._hidden) this.startPolling()
      })
  },

  goIndex() {
    wx.switchTab({ url: '/pages/script/index' })
  },

  onPullDownRefresh() {
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.refreshLoaded(false))
      .finally(() => {
        setTimeout(() => wx.stopPullDownRefresh(), 400)
      })
  },

  onReachBottom() {
    this.loadMore()
  },

  onShareAppMessage() {
    return {
      title: '剧本杀 · 公开房间',
      path: '/pages/script/public-rooms'
    }
  }
})
