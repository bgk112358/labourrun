const api = require('../../utils/api')
const format = require('../../utils/format')
const registrationUtil = require('../../utils/registration')

const STATUS_DESC = {
  pending: '报名已提交，等待主办方审核',
  entered: '报名已提交，等待抽签结果',
  waitlisted: '名额已满，你已进入候补队列',
  pending_payment: '请尽快完成支付，超时名额将释放',
  approved: '报名成功，请按时参加活动',
  rejected: '本次报名未通过审核',
  lost: '本次抽签未中签',
  cancelled: '本次报名已取消',
  checked_in: '你已完成签到'
}

function displayValue(value) {
  if (value === null || value === undefined || value === '') return '-'
  if (Array.isArray(value)) return value.join(' / ')
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

Page({
  data: {
    id: '',
    registration: null,
    statusDesc: '',
    formEntries: [],
    checkinInfo: null,
    checkinCode: '',
    loading: true
  },

  onLoad(options) {
    this.setData({ id: options.id || '' })
    this.load()
  },

  load() {
    api.getRegistration(this.data.id)
      .then((registration) => {
        const data = registrationUtil.normalize(registration)
        const snapshot = data.formSnapshot || {}
        const fields = snapshot.fields || []
        const formData = data.formData || {}
        let formEntries = []
        if (fields.length) {
          formEntries = fields
            .filter((field) => field.type !== 'description')
            .map((field) => ({
              label: field.label,
              value: displayValue(formData[field.key])
            }))
        } else {
          formEntries = Object.keys(formData).map((key) => ({
            label: key,
            value: displayValue(formData[key])
          }))
        }

        let checkinInfo = null
        if (data.checkin) {
          checkinInfo = {
            checkedInAt: format.formatDateTime(data.checkin.checkedInAt),
            method: data.checkin.method || 'manual'
          }
        } else if (data.checkedInAt) {
          checkinInfo = {
            checkedInAt: format.formatDateTime(data.checkedInAt),
            method: 'manual'
          }
        }

        this.setData({
          registration: data,
          statusDesc: STATUS_DESC[data.status] || '',
          formEntries: formEntries,
          checkinInfo: checkinInfo,
          checkinCode: data.checkinCode || '',
          loading: false
        })
      })
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  goActivity() {
    if (!this.data.registration) return
    wx.navigateTo({ url: '/pages/activity/detail?id=' + this.data.registration.activityId })
  },

  cancel() {
    const registration = this.data.registration
    if (!registration || !registration.canCancel) return
    wx.showModal({
      title: '取消报名',
      content: '确认取消本次报名？',
      editable: true,
      placeholderText: '取消原因（可选）',
      success: (res) => {
        if (!res.confirm) return
        api.cancelRegistration(registration.id, res.content || '用户取消')
          .then(() => {
            wx.showToast({ title: '已取消', icon: 'success' })
            this.load()
          })
          .catch((err) => wx.showToast({ title: err.message || '取消失败', icon: 'none' }))
      }
    })
  },

  onShareAppMessage() {
    return {
      title: this.data.registration ? this.data.registration.activityTitle : '职工活动报名',
      path: '/pages/index/index'
    }
  }
})
