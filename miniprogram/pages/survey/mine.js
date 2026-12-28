const api = require('../../utils/api')
const auth = require('../../utils/auth')

Page({
  data: {
    list: [],
    total: 0,
    loading: true,
    loadingMore: false,
    hasMore: true,
    page: 1,
    pageSize: 10,
    deletingId: ''
  },

  onLoad() {
    this.load(true)
  },

  onShow() {
    if (this._loaded) this.load(true)
  },

  load(reset) {
    if (!reset && this.data.loadingMore) return
    const page = reset ? 1 : this.data.page
    if (reset) {
      this.setData({ loading: true, page: 1 })
    } else {
      this.setData({ loadingMore: true })
    }
    auth.ensureLogin()
      .then(() => api.getMySurveys({ page: page, pageSize: this.data.pageSize }))
      .then((data) => {
        const list = (data.list || []).map((item) => ({
          id: String(item.id),
          title: item.title || '未命名问卷',
          code: String(item.id)
        }))
        const merged = reset ? list : this.data.list.concat(list)
        const total = data.total !== undefined ? data.total : merged.length
        this._loaded = true
        this.setData({
          list: merged,
          total: total,
          loading: false,
          loadingMore: false,
          hasMore: merged.length < total,
          page: page
        })
      })
      .catch((err) => {
        this._loaded = true
        this.setData({ loading: false, loadingMore: false })
        if (reset) wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  onPullDownRefresh() {
    this.load(true)
    setTimeout(() => wx.stopPullDownRefresh(), 600)
  },

  onReachBottom() {
    if (!this.data.hasMore || this.data.loading || this.data.loadingMore) return
    this.setData({ page: this.data.page + 1 })
    this.load(false)
  },

  removeRecord(e) {
    const id = e.currentTarget.dataset.id
    if (!id || this.data.deletingId) return
    wx.showModal({
      title: '删除记录',
      content: '确认删除这份问卷填写记录？删除后不可恢复',
      confirmColor: '#E93B33',
      success: (res) => {
        if (!res.confirm) return
        this.doRemove(id)
      }
    })
  },

  doRemove(id) {
    this.setData({ deletingId: id })
    wx.showLoading({ title: '删除中' })
    api.deleteMySurvey(id)
      .then(() => {
        wx.hideLoading()
        wx.showToast({ title: '已删除', icon: 'success' })
        this.setData({ deletingId: '' })
        this.load(true)
      })
      .catch((err) => {
        wx.hideLoading()
        this.setData({ deletingId: '' })
        wx.showToast({ title: err.message || '删除失败', icon: 'none' })
      })
  },

  onShareAppMessage() {
    return {
      title: '我的问卷',
      path: '/pages/index/index'
    }
  }
})
