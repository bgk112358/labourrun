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
    stats: { total: 0, approved: 0, checkedIn: 0 },
    menus: [
      { key: 'registrations', label: '我的报名', icon: '▤' },
      { key: 'profile', label: '个人资料', icon: '☺' },
      { key: 'member', label: '工会会员号', icon: '▣' },
      { key: 'about', label: '关于我们', icon: 'ⓘ' }
    ],
    profileVisible: false,
    profileForm: {
      nickname: '',
      phone: '',
      realName: '',
      memberNo: ''
    }
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 3 })
    }
    auth.ensureLogin()
      .then((user) => {
        this.applyUser(user)
        this.loadStats()
      })
      .catch(() => {
        this.setData({ isLoggedIn: false })
      })
  },

  applyUser(user) {
    const nickname = user.nickname || '微信用户'
    this.setData({
      user: user,
      isLoggedIn: true,
      avatarText: nickname.slice(0, 1) || '微',
      avatarDisplayUrl: format.resolveImageUrl(user.avatarUrl),
      phoneText: maskPhone(user.phone)
    })
  },

  loadStats() {
    api.getRegistrations({ page: 1, pageSize: 100 })
      .then((data) => {
        const list = data.list || []
        const checkedIn = list.filter((item) => item.status === 'checked_in').length
        const approved = list.filter((item) => item.status === 'approved' || item.status === 'checked_in').length
        this.setData({
          stats: {
            total: data.total || list.length,
            approved: approved,
            checkedIn: checkedIn
          }
        })
      })
      .catch(() => {})
  },

  login() {
    auth.ensureLogin()
      .then((user) => {
        this.applyUser(user)
        this.loadStats()
      })
      .catch((err) => wx.showToast({ title: err.message || '登录失败', icon: 'none' }))
  },

  onChooseAvatar(e) {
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
      profileForm: {
        nickname: user.nickname || '',
        phone: user.phone || '',
        realName: user.realName || '',
        memberNo: user.memberNo || ''
      }
    })
  },

  closeProfile() {
    this.setData({ profileVisible: false })
  },

  noop() {},

  onProfileInput(e) {
    const field = e.currentTarget.dataset.field
    this.setData({
      ['profileForm.' + field]: e.detail.value
    })
  },

  saveProfile() {
    auth.updateProfile(this.data.profileForm)
      .then((user) => {
        this.applyUser(user)
        this.setData({ profileVisible: false })
        wx.showToast({ title: '已保存', icon: 'success' })
      })
      .catch((err) => wx.showToast({ title: err.message || '保存失败', icon: 'none' }))
  },


  onMenuTap(e) {
    const key = e.currentTarget.dataset.key
    if (key === 'registrations') {
      wx.switchTab({ url: '/pages/registration/list' })
      return
    }
    if (key === 'profile' || key === 'member') {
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
        this.setData({ user: {}, isLoggedIn: false, phoneText: '未绑定手机号', avatarText: '微' })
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
