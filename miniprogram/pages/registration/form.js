const api = require('../../utils/api')
const auth = require('../../utils/auth')
const config = require('../../config')
const format = require('../../utils/format')

function isEmpty(value) {
  if (value === null || value === undefined || value === '') return true
  if (Array.isArray(value)) return value.length === 0
  return false
}

function fieldVisible(field, data) {
  const condition = field.conditional || null
  if (!condition || !condition.field) return true
  const current = data[condition.field]
  const expected = condition.value
  const operator = condition.operator || 'eq'
  if (operator === 'eq') return current === expected
  if (operator === 'ne') return current !== expected
  if (operator === 'in') {
    const values = Array.isArray(expected) ? expected : [expected]
    if (Array.isArray(current)) return current.some((item) => values.indexOf(item) > -1)
    return values.indexOf(current) > -1
  }
  return true
}

function splitDateTime(value) {
  const text = String(value || '')
  const parts = text.split(' ')
  return {
    dateValue: parts[0] || '',
    timeValue: parts[1] ? parts[1].slice(0, 5) : ''
  }
}

function buildField(field, user) {
  const item = Object.assign({}, field)
  item.options = (field.options || []).map((option) => Object.assign({}, option, { checked: false }))
  item.inputType = field.type === 'number'
    ? 'number'
    : field.type === 'idcard'
      ? 'idcard'
      : field.type === 'phone'
        ? 'number'
        : 'text'
  item.selectedIndex = 0
  item.valueText = ''
  item.visible = true
  item.dateValue = ''
  item.timeValue = ''
  item.regionValue = []

  const key = String(field.key || '').toLowerCase()
  if (field.type === 'checkbox') {
    item.value = []
  } else if (field.type === 'agreement') {
    item.value = false
  } else if (field.type === 'image' || field.type === 'file') {
    item.value = []
  } else if (field.type === 'phone' || key.indexOf('phone') > -1) {
    item.value = user.phone || ''
  } else if (key === 'name' || key === 'realname' || key === 'real_name') {
    item.value = user.realName || user.nickname || ''
  } else if (key.indexOf('member') > -1) {
    item.value = user.memberNo || ''
  } else if (field.defaultValue !== undefined && field.defaultValue !== null) {
    item.value = field.defaultValue
  } else {
    item.value = ''
  }

  if (field.type === 'select' && field.options && field.options.length) {
    const index = field.options.findIndex((option) => option.value === item.value)
    if (index > -1) {
      item.selectedIndex = index
      item.valueText = field.options[index].label
    }
  }
  if (field.type === 'datetime') {
    const parts = splitDateTime(item.value)
    item.dateValue = parts.dateValue
    item.timeValue = parts.timeValue || '09:00'
  }
  if (field.type === 'region' && typeof item.value === 'string' && item.value) {
    item.regionValue = item.value.split(' ')
  }
  return item
}

Page({
  data: {
    activityId: '',
    sessionId: '',
    activity: null,
    form: null,
    fields: [],
    formData: {},
    user: null,
    sessions: [],
    selectedSessionId: '',
    loading: true,
    submitting: false,
    agreementAccepted: false,
    useMock: config.useMock
  },

  onLoad(options) {
    this.setData({
      activityId: options.activityId || '',
      sessionId: options.sessionId || ''
    })
    auth.ensureLogin()
      .then((user) => this.load(user))
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  load(user) {
    const activityId = this.data.activityId
    return Promise.all([api.getActivity(activityId), api.getForm(activityId)])
      .then(([activity, form]) => {
        const fields = (form.fields || []).map((field) => buildField(field, user))
        const formData = {}
        fields.forEach((field) => {
          if (field.type !== 'description') formData[field.key] = field.value
        })
        fields.forEach((field) => {
          field.visible = fieldVisible(field, formData)
        })
        const sessions = (activity.sessions || []).map((session) => {
          const item = Object.assign({}, session)
          item.startText = format.formatDateTime(session.startAt)
          item.endText = format.formatDateTime(session.endAt)
          item.remaining = Math.max(0, session.quota - (session.approvedCount || 0))
          return item
        })
        let selectedSessionId = this.data.sessionId
        if (!selectedSessionId && sessions.length) {
          const target = sessions.find((item) => item.remaining > 0) || sessions[0]
          selectedSessionId = target.id
        }
        const activityData = Object.assign({}, activity)
        activityData.startText = format.formatDateTime(activity.startAt)
        activityData.feeText = format.formatMoney(activity.fee)
        const visual = format.themeForCategory(activity.categoryId, activity.categoryName)
        activityData.theme = activity.theme || visual.theme
        activityData.emoji = activity.emoji || visual.emoji

        this.setData({
          user: user,
          activity: activityData,
          form: form,
          fields: fields,
          formData: formData,
          sessions: sessions,
          selectedSessionId: selectedSessionId,
          loading: false
        })
      })
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  refreshVisibility() {
    const formData = this.data.formData || {}
    const fields = this.data.fields.map((field) =>
      Object.assign({}, field, { visible: fieldVisible(field, formData) })
    )
    this.setData({ fields: fields })
  },

  updateField(index, value, extra) {
    const field = this.data.fields[index]
    const data = {
      ['fields[' + index + '].value']: value,
      ['formData.' + field.key]: value
    }
    if (extra) Object.assign(data, extra)
    this.setData(data, () => this.refreshVisibility())
  },

  onInput(e) {
    const index = e.currentTarget.dataset.index
    this.updateField(index, e.detail.value)
  },

  onDateChange(e) {
    const index = e.currentTarget.dataset.index
    this.updateField(index, e.detail.value)
  },

  onDateTimeDateChange(e) {
    const index = e.currentTarget.dataset.index
    const field = this.data.fields[index]
    const value = `${e.detail.value} ${field.timeValue || '09:00'}`
    this.setData({
      ['fields[' + index + '].dateValue']: e.detail.value
    }, () => this.updateField(index, value))
  },

  onDateTimeTimeChange(e) {
    const index = e.currentTarget.dataset.index
    const field = this.data.fields[index]
    const value = `${field.dateValue || ''} ${e.detail.value}`.trim()
    this.setData({
      ['fields[' + index + '].timeValue']: e.detail.value
    }, () => this.updateField(index, value))
  },

  onRegionChange(e) {
    const index = e.currentTarget.dataset.index
    const value = (e.detail.value || []).join(' ')
    this.setData({
      ['fields[' + index + '].regionValue']: e.detail.value
    }, () => this.updateField(index, value))
  },

  selectRadio(e) {
    const index = e.currentTarget.dataset.index
    this.updateField(index, e.currentTarget.dataset.value)
  },

  toggleCheckbox(e) {
    const index = e.currentTarget.dataset.index
    const optionIndex = e.currentTarget.dataset.optionIndex
    const field = this.data.fields[index]
    const options = field.options.slice()
    options[optionIndex].checked = !options[optionIndex].checked
    const value = options.filter((item) => item.checked).map((item) => item.value)
    this.setData({
      ['fields[' + index + '].options']: options,
      ['fields[' + index + '].value']: value,
      ['formData.' + field.key]: value
    }, () => this.refreshVisibility())
  },

  onSelectChange(e) {
    const index = e.currentTarget.dataset.index
    const selectedIndex = Number(e.detail.value)
    const field = this.data.fields[index]
    const option = field.options[selectedIndex]
    this.setData({
      ['fields[' + index + '].selectedIndex']: selectedIndex,
      ['fields[' + index + '].value']: option.value,
      ['fields[' + index + '].valueText']: option.label,
      ['formData.' + field.key]: option.value
    }, () => this.refreshVisibility())
  },

  toggleAgreementField(e) {
    const index = e.currentTarget.dataset.index
    const field = this.data.fields[index]
    this.updateField(index, !field.value)
  },

  uploadFiles(index, tempFiles) {
    const field = this.data.fields[index]
    const current = Array.isArray(field.value) ? field.value : []
    const available = Math.max(0, 3 - current.length)
    const selected = tempFiles.slice(0, available)
    if (!selected.length) return
    wx.showLoading({ title: '上传中...' })
    Promise.all(selected.map((filePath) => api.uploadFormFile(filePath)))
      .then((results) => {
        wx.hideLoading()
        const urls = results.map((item) => format.resolveImageUrl(item.url))
        this.updateField(index, current.concat(urls))
        wx.showToast({ title: '上传成功', icon: 'success' })
      })
      .catch((err) => {
        wx.hideLoading()
        wx.showToast({ title: err.message || '上传失败', icon: 'none' })
      })
  },

  chooseImage(e) {
    const index = e.currentTarget.dataset.index
    const field = this.data.fields[index]
    const remaining = Math.max(0, 3 - ((field.value || []).length))
    if (!remaining) {
      wx.showToast({ title: '最多上传 3 张图片', icon: 'none' })
      return
    }
    wx.chooseMedia({
      count: remaining,
      mediaType: ['image'],
      sourceType: ['album', 'camera'],
      success: (res) => {
        const files = res.tempFiles.map((item) => item.tempFilePath)
        this.uploadFiles(index, files)
      }
    })
  },

  chooseFile(e) {
    const index = e.currentTarget.dataset.index
    const field = this.data.fields[index]
    const remaining = Math.max(0, 3 - ((field.value || []).length))
    if (!remaining) {
      wx.showToast({ title: '最多上传 3 个附件', icon: 'none' })
      return
    }
    wx.chooseMessageFile({
      count: remaining,
      type: 'file',
      success: (res) => {
        const files = (res.tempFiles || []).map((item) => item.tempFilePath || item.path)
        this.uploadFiles(index, files)
      }
    })
  },

  removeUpload(e) {
    const index = e.currentTarget.dataset.index
    const fileIndex = e.currentTarget.dataset.fileIndex
    const field = this.data.fields[index]
    const value = (field.value || []).slice()
    value.splice(fileIndex, 1)
    this.updateField(index, value)
  },


  selectSession(e) {
    const id = e.currentTarget.dataset.id
    this.setData({ selectedSessionId: id })
  },

  toggleAgreement() {
    this.setData({ agreementAccepted: !this.data.agreementAccepted })
  },

  validate() {
    const activity = this.data.activity
    const user = this.data.user || {}
    if (activity.requireMemberNo && !user.memberNo) {
      wx.showModal({
        title: '请填写工会会员号',
        content: '该活动要求填写工会会员号，请到「我的」补充后再报名',
        showCancel: false
      })
      return false
    }
    if (this.data.sessions.length && !this.data.selectedSessionId) {
      wx.showToast({ title: '请选择场次', icon: 'none' })
      return false
    }
    if (!this.data.agreementAccepted) {
      wx.showToast({ title: '请先阅读并同意报名须知', icon: 'none' })
      return false
    }

    for (let i = 0; i < this.data.fields.length; i += 1) {
      const field = this.data.fields[i]
      if (field.type === 'description' || field.status === 0) continue
      if (field.visible === false) continue
      const value = field.value
      if (field.required && isEmpty(value)) {
        wx.showToast({ title: '请填写' + field.label, icon: 'none' })
        return false
      }
      if (field.type === 'phone' && value && !/^1[3-9]\d{9}$/.test(value)) {
        wx.showToast({ title: '手机号格式不正确', icon: 'none' })
        return false
      }
      if (field.type === 'idcard' && value && !/^\d{17}[\dXx]$/.test(value)) {
        wx.showToast({ title: '身份证号格式不正确', icon: 'none' })
        return false
      }
      if (field.type === 'agreement' && field.required && value !== true) {
        wx.showToast({ title: '请勾选' + field.label, icon: 'none' })
        return false
      }
    }
    return true
  },

  submit() {
    if (this.data.submitting || !this.validate()) return
    this.setData({ submitting: true })
    const payload = {
      sessionId: this.data.selectedSessionId || undefined,
      formVersion: this.data.form.version,
      formData: this.data.formData,
      agreementAccepted: true
    }
    api.submitRegistration(this.data.activityId, payload)
      .then((result) => {
        const id = result.registrationId || result.id
        wx.redirectTo({ url: '/pages/registration/result?id=' + id })
      })
      .catch((err) => {
        const message = err.message || '报名失败'
        if (message.indexOf('会员号') > -1) {
          wx.showModal({
            title: '需要工会会员号',
            content: message,
            confirmText: '去填写',
            success: (res) => {
              if (res.confirm) wx.switchTab({ url: '/pages/user/index' })
            }
          })
        } else if (message.indexOf('联系工作人员') > -1) {
          wx.showModal({
            title: '报名提示',
            content: message,
            showCancel: false
          })
        } else {
          wx.showToast({ title: message, icon: 'none' })
        }
      })
      .finally(() => {
        this.setData({ submitting: false })
      })
  },

  onShareAppMessage() {
    return {
      title: this.data.activity ? this.data.activity.title : '职工活动报名',
      path: '/pages/activity/detail?id=' + this.data.activityId
    }
  }
})
