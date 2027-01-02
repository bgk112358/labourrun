const FEATURE_ENTRIES = [
  { key: 'script', label: '剧本杀', icon: '🎭', theme: 'purple' },
  { key: 'survey', label: '问卷星', icon: '📝', theme: 'blue' },
  { key: 'music', label: '静心听', icon: '🎵', theme: 'green' },
  { key: 'buzzer', label: '快抢答', icon: '⚡', theme: 'orange' },
  { key: 'relay', label: '去接龙', icon: '🔗', theme: 'teal' },
  { key: 'personality', label: '测性格', icon: '🔮', theme: 'indigo' },
  { key: 'thinking', label: '思维训练', icon: '🚌', theme: 'orange' },
  { key: 'divination', label: '算什么', icon: '🧿', theme: 'purple' },
  { key: 'calendar', label: '单向历', icon: '📅', theme: 'red' },
  { key: 'points', label: '积分商城', icon: '🎁', theme: 'orange', placeholder: true },
  { key: 'welfare', label: '职工福利', icon: '🎫', theme: 'red', placeholder: true },
  { key: 'training', label: '培训课堂', icon: '🎓', theme: 'teal', placeholder: true },
  { key: 'reading', label: '职工书屋', icon: '📚', theme: 'indigo', placeholder: true },
  { key: 'more', label: '更多功能', icon: '✨', theme: 'gray', placeholder: true }
]

Page({
  data: {
    features: FEATURE_ENTRIES
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 1 })
    }
  },

  onFeatureTap(e) {
    const key = e.currentTarget.dataset.key
    if (key === 'script') {
      wx.navigateTo({ url: '/pages/script/index' })
      return
    }
    if (key === 'survey') {
      wx.navigateTo({ url: '/pages/survey/index' })
      return
    }
    if (key === 'music') {
      wx.navigateTo({ url: '/pages/music/index' })
      return
    }
    if (key === 'relay') {
      wx.navigateTo({ url: '/pages/relay/index' })
      return
    }
    if (key === 'personality') {
      wx.navigateTo({ url: '/pages/personality/index' })
      return
    }
    if (key === 'thinking') {
      wx.navigateTo({ url: '/pages/thinking/index' })
      return
    }
    if (key === 'buzzer') {
      wx.navigateTo({ url: '/pages/buzzer/index' })
      return
    }
    if (key === 'calendar') {
      wx.navigateTo({ url: '/pages/english/index' })
      return
    }
    if (key === 'divination') {
      wx.navigateTo({ url: '/pages/divination/index' })
      return
    }
    const item = (this.data.features || []).find((row) => row.key === key)
    wx.showToast({
      title: (item ? item.label : '该功能') + '敬请期待',
      icon: 'none'
    })
  },

  onShareAppMessage() {
    return {
      title: '职工活动报名',
      path: '/pages/index/index'
    }
  }
})
