App({
  globalData: {
    statusBarHeight: 20,
    navContentHeight: 44,
    token: '',
    user: null
  },
  onLaunch() {
    // iOS 静音键下也允许播放白噪声/放松音频
    try {
      wx.setInnerAudioOption({ obeyMuteSwitch: false })
    } catch (e) {}
    let info = {}
    try {
      info = wx.getWindowInfo ? wx.getWindowInfo() : wx.getSystemInfoSync()
    } catch (e) {
      info = wx.getSystemInfoSync()
    }

    const statusBarHeight = info.statusBarHeight || 20
    let navContentHeight = 44
    try {
      const menu = wx.getMenuButtonBoundingClientRect()
      if (menu && menu.top && menu.height) {
        navContentHeight = (menu.top - statusBarHeight) * 2 + menu.height
      }
    } catch (e) {}

    this.globalData.statusBarHeight = statusBarHeight
    this.globalData.navContentHeight = navContentHeight
    this.globalData.token = wx.getStorageSync('token') || ''
    this.globalData.user = wx.getStorageSync('user') || null
  }
})
