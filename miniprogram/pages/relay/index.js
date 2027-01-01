const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')

function decorateRelay(item) {
  const isOpen = item.status === 'open'
  const capacity = Number(item.capacity || 0)
  const confirmedCount = Number(item.confirmedCount || 0)
  const waitlistCount = Number(item.waitlistCount || 0)
  const isFull = capacity > 0 && confirmedCount >= capacity
  let statusText = '已结束'
  let statusClass = 'closed'
  if (isOpen) {
    statusText = isFull ? '已满' : '进行中'
    statusClass = isFull ? 'full' : 'open'
  }
  const countText = '接龙 ' + confirmedCount + (capacity > 0 ? '/' + capacity : '') + ' 条'
    + (waitlistCount > 0 ? ' · 候补 ' + waitlistCount + ' 条' : '')
  return Object.assign({}, item, {
    isOpen: isOpen,
    capacity: capacity,
    confirmedCount: confirmedCount,
    waitlistCount: waitlistCount,
    isFull: isFull,
    statusText: statusText,
    statusClass: statusClass,
    countText: countText,
    activityTime: item.activityTime || ''
  })
}

Page({
  data: {
    relays: [],
    loading: true,
    loadingMore: false,
    hasMore: true,
    page: 1,
    pageSize: 10,
    error: ''
  },

  onLoad() {
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.loadRelays(true))
  },

  onShow() {
    if (this._loaded) this.loadRelays(true)
  },

  loadRelays(reset) {
    if (!reset && this.data.loadingMore) return
    const page = reset ? 1 : this.data.page
    if (reset) {
      this.setData({ loading: true, page: 1, error: '' })
    } else {
      this.setData({ loadingMore: true })
    }
    api.getRelays({ page: page, pageSize: this.data.pageSize })
      .then((data) => {
        const list = (data.list || []).map(decorateRelay)
        const merged = reset ? list : this.data.relays.concat(list)
        const hasMore = data.hasMore !== undefined
          ? data.hasMore
          : merged.length < (data.total || 0)
        this._loaded = true
        this.setData({
          relays: merged,
          loading: false,
          loadingMore: false,
          hasMore: hasMore,
          page: page,
          error: ''
        })
      })
      .catch((err) => {
        this._loaded = true
        this.setData({
          loading: false,
          loadingMore: false,
          error: err.message || '加载失败'
        })
        if (reset) wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  retryLoad() {
    this.loadRelays(true)
  },

  goDetail(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    wx.navigateTo({ url: '/pages/relay/detail?id=' + id })
  },

  onPullDownRefresh() {
    this.loadRelays(true)
    setTimeout(() => wx.stopPullDownRefresh(), 500)
  },

  onReachBottom() {
    if (!this.data.hasMore || this.data.loading || this.data.loadingMore) return
    this.setData({ page: this.data.page + 1 })
    this.loadRelays(false)
  },

  onShareAppMessage() {
    return {
      title: '接龙 · 一起来参与',
      path: '/pages/relay/index'
    }
  }
})
