const api = require('../../utils/api')
const auth = require('../../utils/auth')
const surveyUtil = require('../../utils/survey')

Page({
  data: {
    surveys: [],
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
      .then(() => this.loadSurveys(true))
  },

  onShow() {
    if (this._loaded) this.loadSurveys(true)
  },

  loadSurveys(reset) {
    if (!reset && this.data.loadingMore) return
    const page = reset ? 1 : this.data.page
    if (reset) {
      this.setData({ loading: true, page: 1, error: '' })
    } else {
      this.setData({ loadingMore: true })
    }
    api.getSurveys({ page: page, pageSize: this.data.pageSize })
      .then((data) => {
        const list = (data.list || []).map(surveyUtil.decorateSurvey)
        const merged = reset ? list : this.data.surveys.concat(list)
        const hasMore = data.hasMore !== undefined
          ? data.hasMore
          : merged.length < (data.total || 0)
        this._loaded = true
        this.setData({
          surveys: merged,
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
    this.loadSurveys(true)
  },

  goDetail(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    wx.navigateTo({ url: '/pages/survey/detail?id=' + id })
  },

  onPullDownRefresh() {
    this.loadSurveys(true)
    setTimeout(() => wx.stopPullDownRefresh(), 600)
  },

  onReachBottom() {
    if (!this.data.hasMore || this.data.loading || this.data.loadingMore) return
    this.setData({ page: this.data.page + 1 })
    this.loadSurveys(false)
  },

  onShareAppMessage() {
    return {
      title: '问卷调查 · 期待您的参与',
      path: '/pages/survey/index'
    }
  }
})
