const api = require('../../utils/api')
const format = require('../../utils/format')
const registrationUtil = require('../../utils/registration')

const STATUS_META = {
  approved: {
    title: '报名成功',
    desc: '请按时参加活动，可在「我的报名」查看报名详情',
    icon: '✓',
    theme: 'success'
  },
  checked_in: {
    title: '已签到',
    desc: '你已完成签到，祝活动愉快',
    icon: '✓',
    theme: 'success'
  },
  pending: {
    title: '报名已提交',
    desc: '报名正在审核中，审核结果会通过消息通知你',
    icon: '…',
    theme: 'warn'
  },
  pending_payment: {
    title: '待支付',
    desc: '报名信息已提交，请尽快完成支付',
    icon: '¥',
    theme: 'warn'
  },
  waitlisted: {
    title: '已加入候补',
    desc: '名额已满，有人取消时将按顺序通知你',
    icon: '↺',
    theme: 'warn'
  },
  entered: {
    title: '已报名，待抽签',
    desc: '报名截止后统一抽签，请留意抽签结果',
    icon: '◷',
    theme: 'blue'
  },
  rejected: {
    title: '审核未通过',
    desc: '很遗憾，本次报名未通过审核',
    icon: '×',
    theme: 'danger'
  },
  lost: {
    title: '未中签',
    desc: '本次抽签未中签，感谢你的参与',
    icon: '×',
    theme: 'gray'
  },
  cancelled: {
    title: '报名已取消',
    desc: '本次报名已取消',
    icon: '×',
    theme: 'gray'
  }
}

Page({
  data: {
    id: '',
    registration: null,
    afterSubmitDisplay: null,
    meta: STATUS_META.pending
  },

  onLoad(options) {
    this.setData({ id: options.id || '' })
    this.load()
  },

  load() {
    api.getRegistration(this.data.id)
      .then((registration) => {
        const data = registrationUtil.normalize(registration)
        const display = data.afterSubmitDisplay
        const afterSubmitDisplay =
          display &&
          ((display.content && display.content.trim()) ||
            (display.images && display.images.length))
            ? {
                timing: display.timing || 'after_submit',
                content: display.content || '',
                images: (display.images || []).map((image) => format.resolveImageUrl(image))
              }
            : null
        this.setData({
          registration: data,
          afterSubmitDisplay: afterSubmitDisplay,
          meta: STATUS_META[data.status] || STATUS_META.pending
        })
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  previewDisplayImage(e) {
    const index = Number(e.currentTarget.dataset.index || 0)
    const images = (this.data.afterSubmitDisplay && this.data.afterSubmitDisplay.images) || []
    if (!images.length) return
    wx.previewImage({ current: images[index] || images[0], urls: images })
  },

  goDetail() {
    wx.redirectTo({ url: '/pages/registration/detail?id=' + this.data.id })
  },

  goHome() {
    wx.switchTab({ url: '/pages/index/index' })
  },

  pay() {
    wx.showModal({
      title: '支付功能待接入',
      content: '后端支付接口完成后，将在此拉起微信支付',
      showCancel: false
    })
  },

  onShareAppMessage() {
    return {
      title: '职工活动报名',
      path: '/pages/index/index'
    }
  }
})
