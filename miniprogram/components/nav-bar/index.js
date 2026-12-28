Component({
  properties: {
    title: { type: String, value: '' },
    background: { type: String, value: '#FFFFFF' },
    color: { type: String, value: '#1A1A1A' },
    showBack: { type: Boolean, value: true },
    fixed: { type: Boolean, value: true }
  },
  data: {
    statusBarHeight: 20,
    navContentHeight: 44,
    totalHeight: 64,
    hideBack: false
  },
  lifetimes: {
    attached() {
      const g = getApp().globalData
      const pages = getCurrentPages()
      const current = pages.length ? pages[pages.length - 1] : null
      const route = current ? current.route : ''
      const tabRoutes = ['pages/index/index', 'pages/activity/index', 'pages/user/index']
      const statusBarHeight = g.statusBarHeight || 20
      const navContentHeight = g.navContentHeight || 44
      this.setData({
        statusBarHeight: statusBarHeight,
        navContentHeight: navContentHeight,
        totalHeight: statusBarHeight + navContentHeight,
        hideBack: tabRoutes.indexOf(route) > -1
      })
    }
  },
  methods: {
    onBack() {
      const pages = getCurrentPages()
      if (pages.length > 1) {
        wx.navigateBack({ fail() {} })
        return
      }
      wx.switchTab({ url: '/pages/index/index', fail() {} })
    }
  }
})
