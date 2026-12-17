const api = require('../../utils/api')
const auth = require('../../utils/auth')
const registrationUtil = require('../../utils/registration')

const FILTERS = [
  { key: 'all', label: '全部' },
  { key: 'pending', label: '待审核' },
  { key: 'approved', label: '已通过' },
  { key: 'waitlisted', label: '候补中' },
  { key: 'checked_in', label: '已签到' },
  { key: 'cancelled', label: '已取消' }
]

Page({
  data: {
    filters: FILTERS,
    activeStatus: 'all',
    list: [],
    loading: true,
    loadingMore: false,
    hasMore: true,
    page: 1,
    pageSize: 10,
    total: 0
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 2 })
    }
    auth.ensureLogin()
      .then(() => this.load(true))
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  load(reset) {
    if (this.data.loadingMore) return
    const page = reset ? 1 : this.data.page
    if (reset) {
      this.setData({ loading: true, page: 1 })
    } else {
      this.setData({ loadingMore: true })
    }
    const params = {
      page: page,
      pageSize: this.data.pageSize
    }
    if (this.data.activeStatus !== 'all') {
      params.status = this.data.activeStatus
    }
    api.getRegistrations(params)
      .then((data) => {
        const list = (data.list || []).map(registrationUtil.normalize)
        const merged = reset ? list : this.data.list.concat(list)
        const hasMore = data.hasMore !== undefined
          ? data.hasMore
          : merged.length < (data.total || 0)
        this.setData({
          list: merged,
          total: data.total || merged.length,
          loading: false,
          loadingMore: false,
          hasMore: hasMore,
          page: page
        })
      })
      .catch((err) => {
        this.setData({ loading: false, loadingMore: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  selectStatus(e) {
    const key = e.currentTarget.dataset.key
    if (key === this.data.activeStatus) return
    this.setData({ activeStatus: key })
    this.load(true)
  },

  goDetail(e) {
    const id = e.currentTarget.dataset.id
    wx.navigateTo({ url: '/pages/registration/detail?id=' + id })
  },

  goIndex() {
    wx.switchTab({ url: '/pages/index/index' })
  },

  onPullDownRefresh() {
    this.load(true)
    setTimeout(() => wx.stopPullDownRefresh(), 600)
  },

  onReachBottom() {
    if (!this.data.hasMore || this.data.loading) return
    this.setData({ page: this.data.page + 1 })
    this.load(false)
  },

  onShareAppMessage() {
    return {
      title: '职工活动报名',
      path: '/pages/index/index'
    }
  }
})
