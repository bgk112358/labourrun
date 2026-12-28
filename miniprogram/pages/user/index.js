const api = require('../../utils/api')
const auth = require('../../utils/auth')
const config = require('../../config')
const format = require('../../utils/format')

function maskPhone(phone) {
  if (!phone) return '未绑定手机号'
  if (phone.length >= 7) return phone.slice(0, 3) + '****' + phone.slice(-4)
  return phone
}

Page({
  data: {
    user: {},
    isLoggedIn: false,
    useMock: config.useMock,
    avatarText: '微',
    avatarDisplayUrl: '',
    phoneText: '未绑定手机号',
    needProfileHint: false,
    loginError: '',
    stats: { total: 0, approved: 0, checkedIn: 0 },
    menus: [
      { key: 'registrations', label: '我的报名', icon: '▤' },
      { key: 'surveys', label: '我的问卷', icon: '✎' },
      { key: 'profile', label: '个人资料', icon: '☺' },
      { key: 'about', label: '关于我们', icon: 'ⓘ' }
    ],
    profileVisible: false,
    profileEditing: false,
    profileForm: {
      nickname: '',
      phone: '',
      realName: '',
      memberNo: ''
    }
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 2 })
    }
    auth.ensureLogin()
      .then((user) => {
        this.applyUser(user)
        this.loadStats()
      })
      .catch((err) => {
        this.setData({
          isLoggedIn: false,
          loginError: (err && err.message) || '微信登录失败'
        })
      })
  },

  applyUser(user) {
    const nickname = user.nickname || '微信用户'
    this.setData({
      user: user,
      isLoggedIn: true,
      loginError: '',
      needProfileHint: !user.avatarUrl || !user.nickname || nickname === '微信用户',
      avatarText: nickname.slice(0, 1) || '微',
      avatarDisplayUrl: format.resolveImageUrl(user.avatarUrl),
      phoneText: maskPhone(user.phone)
    })
  },

  loadStats() {
    api.getRegistrations({ page: 1, pageSize: 50 })
      .then((data) => {
        if (data.stats) {
          this.setData({
            stats: {
              total: data.stats.total || 0,
              approved: data.stats.approved || 0,
              checkedIn: data.stats.checkedIn || 0
            }
          })
          return
        }
        const list = data.list || []
        const validStatuses = ['pending', 'entered', 'waitlisted', 'pending_payment', 'approved', 'checked_in']
        const validList = list.filter((item) => validStatuses.indexOf(item.status) > -1)
        const checkedIn = list.filter((item) => item.status === 'checked_in').length
        const approved = list.filter((item) => item.status === 'approved' || item.status === 'checked_in').length
        this.setData({
          stats: {
            total: validList.length,
            approved: approved,
            checkedIn: checkedIn
          }
        })
      })
      .catch((err) => {
        wx.showToast({ title: (err && err.message) || '报名统计加载失败', icon: 'none' })
      })
  },

  login() {
    this.setData({ loginError: '' })
    wx.showLoading({ title: '微信登录中', mask: true })
    auth.ensureLogin()
      .then((user) => {
        this.applyUser(user)
        this.loadStats()
        wx.showToast({ title: '微信登录成功', icon: 'success' })
      })
      .catch((err) => {
        const message = (err && err.message) || '微信登录失败'
        this.setData({ isLoggedIn: false, loginError: message })
        wx.showToast({ title: message, icon: 'none' })
      })
      .finally(() => wx.hideLoading())
  },

  onHeaderAction() {
    if (this.data.isLoggedIn) {
      this.openProfile()
    } else {
      this.login()
    }
  },

  onChooseAvatar(e) {
    if (!this.data.isLoggedIn) {
      this.login()
      return
    }
    const avatarUrl = e.detail && e.detail.avatarUrl
    if (!avatarUrl) return
    wx.showLoading({ title: '上传头像' })
    api.uploadAvatar(avatarUrl)
      .then((data) => auth.updateProfile({ avatarUrl: data.url }))
      .then((user) => {
        this.applyUser(user)
        wx.showToast({ title: '头像已更新', icon: 'success' })
      })
      .catch((err) => wx.showToast({ title: err.message || '头像上传失败', icon: 'none' }))
      .finally(() => wx.hideLoading())
  },

  openProfile() {
    const user = this.data.user || {}
    this.setData({
      profileVisible: true,
      profileEditing: false,
      profileForm: {
        nickname: user.nickname || '',
        phone: user.phone || '',
        realName: user.realName || '',
        memberNo: user.memberNo || ''
      }
    })
  },

  closeProfile() {
    this.setData({ profileVisible: false, profileEditing: false })
  },

  noop() {},

  onProfileInput(e) {
    if (!this.data.profileEditing) return
    const field = e.currentTarget.dataset.field
    this.setData({
      ['profileForm.' + field]: e.detail.value
    })
  },

  onProfileAction() {
    if (!this.data.profileEditing) {
      this.setData({ profileEditing: true })
      return
    }
    this.saveProfile()
  },

  saveProfile() {
    auth.updateProfile(this.data.profileForm)
      .then((user) => {
        this.applyUser(user)
        this.setData({ profileVisible: false, profileEditing: false })
        wx.showToast({ title: '已保存', icon: 'success' })
      })
      .catch((err) => wx.showToast({ title: err.message || '保存失败', icon: 'none' }))
  },


  onMenuTap(e) {
    const key = e.currentTarget.dataset.key
    if (key === 'registrations') {
      wx.navigateTo({ url: '/pages/registration/list' })
      return
    }
    if (key === 'surveys') {
      wx.navigateTo({ url: '/pages/survey/mine' })
      return
    }
    if (key === 'profile') {
      this.openProfile()
      return
    }
    if (key === 'about') {
      wx.showModal({
        title: '关于我们',
        content: '职工活动报名小程序\n让每一场活动都被看见',
        showCancel: false
      })
    }
  },

  logout() {
    wx.showModal({
      title: '退出登录',
      content: '确认退出当前账号？',
      success: (res) => {
        if (!res.confirm) return
        auth.logout()
        this.setData({
          user: {},
          isLoggedIn: false,
          avatarDisplayUrl: '',
          phoneText: '未绑定手机号',
          avatarText: '微',
          needProfileHint: false,
          loginError: '',
          stats: { total: 0, approved: 0, checkedIn: 0 }
        })
        wx.showToast({ title: '已退出', icon: 'success' })
      }
    })
  },

  onShareAppMessage() {
    return {
      title: '职工活动报名',
      path: '/pages/index/index'
    }
  }
})
