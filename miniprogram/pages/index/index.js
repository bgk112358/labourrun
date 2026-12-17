const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')

function decorate(item) {
  const data = Object.assign({}, item)
  const visual = format.themeForCategory(item.categoryId, item.categoryName)
  data.theme = item.theme || visual.theme
  data.emoji = item.emoji || visual.emoji
  data.coverUrl = format.resolveImageUrl(item.coverUrl)
  data.startText = format.formatDate(item.startAt)
  data.startTimeText = format.formatDateTime(item.startAt)
  data.signupEndText = format.formatDate(item.signupEndAt)
  data.feeText = format.formatMoney(item.fee)
  data.modeText = format.modeText(item.registrationMode)
  data.displayStatusText = item.displayStatusText || format.displayStatusText(item.displayStatus)
  data.progress = item.progress !== undefined
    ? item.progress
    : format.progressPercent(item.approvedCount, item.quota)
  return data
}

Page({
  data: {
    banners: [],
    notices: [],
    categories: [],
    activeCategory: 'all',
    keyword: '',
    activities: [],
    loading: true,
    loadingMore: false,
    hasMore: true,
    page: 1,
    pageSize: 10
  },

  onLoad() {
    this.enableShareMenu()
    auth.ensureLogin().catch(() => {})
    this.loadHome()
    this.loadActivities(true)
  },

  enableShareMenu() {
    if (typeof wx.showShareMenu !== 'function') return
    wx.showShareMenu({
      withShareTicket: true,
      menus: ['shareAppMessage', 'shareTimeline']
    })
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 0 })
    }
  },

  loadHome() {
    api.getHome()
      .then((data) => {
        const banners = (data.banners || []).map((item) => Object.assign({}, item, {
          imageUrl: format.resolveImageUrl(item.imageUrl)
        }))
        const notices = data.notices || []
        this.setData({
          banners: banners,
          notices: notices,
          categories: data.categories || []
        })
        this.showPopupNotice(notices)
      })
      .catch(() => {})
  },

  showPopupNotice(notices) {
    const popup = (notices || []).find((item) => item.type === 'popup')
    if (!popup) return
    const key = 'notice_popup_seen_' + popup.id
    if (wx.getStorageSync(key)) return
    wx.showModal({
      title: popup.title,
      content: popup.content,
      showCancel: false,
      success: () => wx.setStorageSync(key, '1')
    })
  },

  tapBanner(e) {
    const index = Number(e.currentTarget.dataset.index)
    const item = this.data.banners[index]
    if (!item) return
    if (item.linkType === 'activity' && item.linkValue) {
      wx.navigateTo({ url: '/pages/activity/detail?id=' + item.linkValue })
      return
    }
    if (item.linkType === 'url' && item.linkValue) {
      wx.setClipboardData({
        data: item.linkValue,
        success: () => wx.showToast({ title: '链接已复制', icon: 'none' })
      })
    }
  },

  openNotice() {
    const notices = this.data.notices || []
    if (!notices.length) return
    const first = notices[0]
    wx.showModal({
      title: first.title,
      content: first.content,
      showCancel: false
    })
  },

  loadActivities(reset) {
    if (this.data.loadingMore) return
    const page = reset ? 1 : this.data.page
    if (reset) {
      this.setData({ loading: true, page: 1 })
    } else {
      this.setData({ loadingMore: true })
    }

    api.getActivities({
      page: page,
      pageSize: this.data.pageSize,
      categoryId: this.data.activeCategory,
      keyword: this.data.keyword
    })
      .then((data) => {
        const list = (data.list || []).map(decorate)
        const merged = reset ? list : this.data.activities.concat(list)
        const hasMore = data.hasMore !== undefined
          ? data.hasMore
          : merged.length < (data.total || 0)
        this.setData({
          activities: merged,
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

  onPullDownRefresh() {
    this.loadActivities(true)
    setTimeout(() => wx.stopPullDownRefresh(), 600)
  },

  onReachBottom() {
    if (!this.data.hasMore || this.data.loading) return
    this.setData({ page: this.data.page + 1 })
    this.loadActivities(false)
  },

  selectCategory(e) {
    const id = e.currentTarget.dataset.id
    if (id === this.data.activeCategory) return
    this.setData({ activeCategory: id })
    this.loadActivities(true)
  },

  onKeywordInput(e) {
    this.setData({ keyword: e.detail.value })
  },

  onSearch() {
    this.loadActivities(true)
  },

  clearSearch() {
    this.setData({ keyword: '' })
    this.loadActivities(true)
  },

  goDetail(e) {
    const id = e.currentTarget.dataset.id
    wx.navigateTo({ url: '/pages/activity/detail?id=' + id })
  },

  onShareAppMessage() {
    return {
      title: '职工活动报名',
      path: '/pages/index/index'
    }
  },

  onShareTimeline() {
    return {
      title: '职工活动报名'
    }
  }
})
