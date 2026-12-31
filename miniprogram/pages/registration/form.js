const api = require('../../utils/api')
const auth = require('../../utils/auth')
const config = require('../../config')
const format = require('../../utils/format')
const subscribeUtil = require('../../utils/subscribe')

const DEFAULT_AGREEMENT_NOTICE =
  '1. 报名成功后请按时参加活动，无故缺席将影响后续活动报名。\n' +
  '2. 活动名额有限，先到先得；开启候补的活动可按顺序候补。\n' +
  '3. 请如实填写报名信息，信息仅用于活动组织。'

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

function getEntryName(fields, user) {
  const list = fields || []
  for (let i = 0; i < list.length; i += 1) {
    const field = list[i]
    if (field.status === 0) continue
    if (field.type !== 'text' && field.type !== 'textarea') continue
    const key = String(field.key || '').toLowerCase()
    const label = String(field.label || '')
    if (key.indexOf('name') > -1 || label.indexOf('姓名') > -1 || label.indexOf('名字') > -1) {
      const value = field.value
      if (typeof value === 'string' && value.trim()) return value.trim()
    }
  }
  return (user.realName || user.nickname || '未填写姓名').trim()
}

Page({
  data: {
    activityId: '',
    sessionId: '',
    activity: null,
    form: null,
    user: null,
    sessions: [],
    selectedSessionId: '',
    entries: [],
    maxPersons: 1,
    loading: true,
    submitting: false,
    agreementAccepted: false,
    agreementNoticeVisible: false,
    navHeight: 64,
    messageConfig: null,
    useMock: config.useMock
  },

  onLoad(options) {
    const app = getApp()
    const globalData = (app && app.globalData) || {}
    const navHeight =
      (globalData.statusBarHeight || 20) + (globalData.navContentHeight || 44)
    this.setData({
      activityId: options.activityId || '',
      sessionId: options.sessionId || '',
      navHeight: navHeight
    })
    this.loadMessageConfig()
    auth.ensureLogin()
      .then((user) => this.load(user))
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  loadMessageConfig() {
    api.getMessageConfig()
      .then((config) => this.setData({ messageConfig: config || null }))
      .catch(() => {})
  },

  load(user) {
    const activityId = this.data.activityId
    return api.getActivity(activityId)
      .then((activity) => {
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
        return api.getForm(activityId, selectedSessionId).then((form) => {
          const activityData = Object.assign({}, activity)
          activityData.startText = format.formatDateTime(activity.startAt)
          activityData.feeText = format.formatMoney(activity.fee)
          activityData.registrationNotice =
            activity.registrationNotice || DEFAULT_AGREEMENT_NOTICE
          const visual = format.themeForCategory(activity.categoryId, activity.categoryName)
          activityData.theme = activity.theme || visual.theme
          activityData.emoji = activity.emoji || visual.emoji
          const maxPersons = Math.min(
            10,
            Math.max(1, Number(activity.maxRegistrationsPerUser) || 1)
          )
          const firstEntry = this.buildEntry(form, user, 0)
          this.setData({
            user: user,
            activity: activityData,
            form: form,
            sessions: sessions,
            selectedSessionId: selectedSessionId,
            maxPersons: maxPersons,
            entries: [firstEntry],
            loading: false
          })
        })
      })
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  buildFields(form, user) {
    const fields = ((form && form.fields) || []).map((field) => buildField(field, user))
    const formData = {}
    fields.forEach((field) => {
      if (field.type !== 'description') formData[field.key] = field.value
    })
    fields.forEach((field) => {
      field.visible = fieldVisible(field, formData)
    })
    return { fields: fields, formData: formData }
  },

  buildEntry(form, user, index) {
    const built = this.buildFields(form, user)
    return {
      id: 'entry_' + Date.now() + '_' + index,
      collapsed: true,
      fields: built.fields,
      formData: built.formData,
      nameHint: getEntryName(built.fields, user)
    }
  },

  toggleEntry(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    this.setData({
      ['entries[' + entryIndex + '].collapsed']: !entry.collapsed
    })
  },

  addEntry() {
    const entries = this.data.entries || []
    const max = this.data.maxPersons || 1
    if (entries.length >= max) {
      wx.showToast({ title: '同一微信号最多可报名 ' + max + ' 人', icon: 'none' })
      return
    }
    const entry = this.buildEntry(this.data.form, this.data.user || {}, entries.length)
    this.setData({ entries: entries.concat([entry]) })
    wx.showToast({ title: '已新增报名信息，点击展开填写', icon: 'none' })
  },

  removeEntry(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const entries = this.data.entries || []
    if (entryIndex <= 0 || entryIndex >= entries.length) return
    wx.showModal({
      title: '删除报名信息',
      content: '确认删除这条报名信息？',
      confirmColor: '#E93B33',
      success: (res) => {
        if (!res.confirm) return
        const next = entries.slice()
        next.splice(entryIndex, 1)
        this.setData({ entries: next })
        wx.showToast({ title: '已删除', icon: 'success' })
      }
    })
  },

  refreshEntryVisibility(entryIndex) {
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const formData = entry.formData || {}
    const fields = (entry.fields || []).map((field) => Object.assign({}, field))
    const updates = {}
    fields.forEach((field, index) => {
      const visible = fieldVisible(field, formData)
      if (field.visible !== visible) {
        updates['entries[' + entryIndex + '].fields[' + index + '].visible'] = visible
        field.visible = visible
      }
    })
    const nameHint = getEntryName(fields, this.data.user || {})
    if (nameHint !== entry.nameHint) {
      updates['entries[' + entryIndex + '].nameHint'] = nameHint
    }
    if (Object.keys(updates).length) this.setData(updates)
  },

  updateField(entryIndex, index, value, extra) {
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
    if (!field) return
    const data = {
      ['entries[' + entryIndex + '].fields[' + index + '].value']: value,
      ['entries[' + entryIndex + '].formData.' + field.key]: value
    }
    if (extra) Object.assign(data, extra)
    this.setData(data, () => this.refreshEntryVisibility(entryIndex))
  },

  onInput(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    this.updateField(entryIndex, index, e.detail.value)
  },

  onDateChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    this.updateField(entryIndex, index, e.detail.value)
  },

  onDateTimeDateChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
    const value = `${e.detail.value} ${field.timeValue || '09:00'}`
    this.setData({
      ['entries[' + entryIndex + '].fields[' + index + '].dateValue']: e.detail.value
    }, () => this.updateField(entryIndex, index, value))
  },

  onDateTimeTimeChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
    const value = `${field.dateValue || ''} ${e.detail.value}`.trim()
    this.setData({
      ['entries[' + entryIndex + '].fields[' + index + '].timeValue']: e.detail.value
    }, () => this.updateField(entryIndex, index, value))
  },

  onRegionChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    const value = (e.detail.value || []).join(' ')
    this.setData({
      ['entries[' + entryIndex + '].fields[' + index + '].regionValue']: e.detail.value
    }, () => this.updateField(entryIndex, index, value))
  },

  selectRadio(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    this.updateField(entryIndex, index, e.currentTarget.dataset.value)
  },

  toggleCheckbox(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    const optionIndex = Number(e.currentTarget.dataset.optionIndex)
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
    const options = field.options.slice()
    options[optionIndex].checked = !options[optionIndex].checked
    const value = options.filter((item) => item.checked).map((item) => item.value)
    this.setData({
      ['entries[' + entryIndex + '].fields[' + index + '].options']: options,
      ['entries[' + entryIndex + '].fields[' + index + '].value']: value,
      ['entries[' + entryIndex + '].formData.' + field.key]: value
    }, () => this.refreshEntryVisibility(entryIndex))
  },

  onSelectChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    const selectedIndex = Number(e.detail.value)
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
    const option = field.options[selectedIndex]
    this.setData({
      ['entries[' + entryIndex + '].fields[' + index + '].selectedIndex']: selectedIndex,
      ['entries[' + entryIndex + '].fields[' + index + '].value']: option.value,
      ['entries[' + entryIndex + '].fields[' + index + '].valueText']: option.label,
      ['entries[' + entryIndex + '].formData.' + field.key]: option.value
    }, () => this.refreshEntryVisibility(entryIndex))
  },

  toggleAgreementField(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
    this.updateField(entryIndex, index, !field.value)
  },

  uploadFiles(entryIndex, index, tempFiles) {
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
    const current = Array.isArray(field.value) ? field.value : []
    const available = Math.max(0, 3 - current.length)
    const selected = tempFiles.slice(0, available)
    if (!selected.length) return
    wx.showLoading({ title: '上传中...' })
    Promise.all(selected.map((filePath) => api.uploadFormFile(filePath)))
      .then((results) => {
        wx.hideLoading()
        const urls = results.map((item) => format.resolveImageUrl(item.url))
        this.updateField(entryIndex, index, current.concat(urls))
        wx.showToast({ title: '上传成功', icon: 'success' })
      })
      .catch((err) => {
        wx.hideLoading()
        wx.showToast({ title: err.message || '上传失败', icon: 'none' })
      })
  },

  chooseImage(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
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
        this.uploadFiles(entryIndex, index, files)
      }
    })
  },

  chooseFile(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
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
        this.uploadFiles(entryIndex, index, files)
      }
    })
  },

  removeUpload(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const index = Number(e.currentTarget.dataset.index)
    const fileIndex = Number(e.currentTarget.dataset.fileIndex)
    const entry = this.data.entries[entryIndex]
    if (!entry) return
    const field = entry.fields[index]
    const value = (field.value || []).slice()
    value.splice(fileIndex, 1)
    this.updateField(entryIndex, index, value)
  },

  selectSession(e) {
    const id = e.currentTarget.dataset.id
    if (!id || id === this.data.selectedSessionId) return
    const previousSessionId = this.data.selectedSessionId
    const targetSession = (this.data.sessions || []).find((item) => item.id === id)
    const currentFormId = (this.data.form && this.data.form.formId) || ''
    const defaultFormId = (this.data.activity && this.data.activity.formId) || ''
    const targetFormId = (targetSession && targetSession.formId) || defaultFormId
    this.setData({ selectedSessionId: id })
    if (targetFormId && currentFormId && targetFormId === currentFormId) {
      return
    }
    wx.showLoading({ title: '加载表单' })
    api.getForm(this.data.activityId, id)
      .then((form) => {
        const entry = this.buildEntry(form, this.data.user || {}, 0)
        this.setData({
          form: form,
          entries: [entry]
        })
      })
      .catch((err) => {
        this.setData({ selectedSessionId: previousSessionId })
        wx.showToast({ title: err.message || '表单加载失败', icon: 'none' })
      })
      .finally(() => wx.hideLoading())
  },

  toggleAgreement() {
    this.setData({ agreementAccepted: !this.data.agreementAccepted })
  },

  openAgreementNotice() {
    this.setData({ agreementNoticeVisible: true })
  },

  closeAgreementNotice() {
    this.setData({ agreementNoticeVisible: false })
  },

  noop() {},

  expandEntry(entryIndex) {
    const entry = this.data.entries[entryIndex]
    if (!entry || !entry.collapsed) return
    this.setData({ ['entries[' + entryIndex + '].collapsed']: false })
  },

  validate() {
    if (this.data.sessions.length && !this.data.selectedSessionId) {
      wx.showToast({ title: '请选择场次', icon: 'none' })
      return false
    }
    if (!this.data.agreementAccepted) {
      wx.showToast({ title: '请先阅读并同意报名须知', icon: 'none' })
      return false
    }
    const entries = this.data.entries || []
    if (!entries.length) {
      wx.showToast({ title: '请填写报名信息', icon: 'none' })
      return false
    }
    const multiple = entries.length > 1
    const seenNames = {}
    for (let e = 0; e < entries.length; e += 1) {
      const entry = entries[e]
      const fields = entry.fields || []
      const prefix = multiple ? '报名信息' + (e + 1) + '：' : ''
      for (let i = 0; i < fields.length; i += 1) {
        const field = fields[i]
        if (field.type === 'description' || field.status === 0) continue
        if (field.visible === false) continue
        const value = field.value
        if (field.required && isEmpty(value)) {
          this.expandEntry(e)
          wx.showToast({ title: prefix + '请填写' + field.label, icon: 'none' })
          return false
        }
        if (field.type === 'phone' && value && !/^1[3-9]\d{9}$/.test(value)) {
          this.expandEntry(e)
          wx.showToast({ title: prefix + '手机号格式不正确', icon: 'none' })
          return false
        }
        if (field.type === 'idcard' && value && !/^\d{17}[\dXx]$/.test(value)) {
          this.expandEntry(e)
          wx.showToast({ title: prefix + '身份证号格式不正确', icon: 'none' })
          return false
        }
        if (field.type === 'agreement' && field.required && value !== true) {
          this.expandEntry(e)
          wx.showToast({ title: prefix + '请勾选' + field.label, icon: 'none' })
          return false
        }
      }
      const name = String(getEntryName(fields, this.data.user || '')).trim().toLowerCase()
      if (name && seenNames[name] !== undefined) {
        this.expandEntry(e)
        wx.showModal({
          title: '报名信息提示',
          content: multiple
            ? `报名信息 ${e + 1} 与报名信息 ${seenNames[name] + 1} 姓名重复，同一微信号同一活动姓名必须不同`
            : '姓名重复',
          showCancel: false
        })
        return false
      }
      if (name) seenNames[name] = e
    }
    return true
  },

  submit() {
    if (this.data.submitting || !this.validate()) return
    const config = this.data.messageConfig
    const activityId = this.data.activityId
    // 微信要求 requestSubscribeMessage 必须在用户点击的同步调用栈中发起，
    // 因此先调起订阅询问，再提交报名；用户拒绝不影响报名提交。
    const promptPromise =
      config && config.remindConfigured
        ? subscribeUtil.requestOnly(config).catch(() => ({ acceptedTypes: [] }))
        : Promise.resolve({ acceptedTypes: [] })
    this.setData({ submitting: true })
    promptPromise.then((subscription) => {
      this.doSubmit(activityId, (subscription && subscription.acceptedTypes) || [])
    })
  },

  doSubmit(activityId, acceptedTypes) {
    const registrations = (this.data.entries || []).map((entry) => ({
      formData: entry.formData || {}
    }))
    const payload = {
      sessionId: this.data.selectedSessionId || undefined,
      formVersion: this.data.form.version,
      registrations: registrations,
      agreementAccepted: true
    }
    api.submitRegistration(activityId, payload)
      .then((result) => {
        const id = result.registrationId || result.id
        const goResult = () => wx.redirectTo({ url: '/pages/registration/result?id=' + id })
        if (acceptedTypes && acceptedTypes.length) {
          api.acceptSubscriptions({
            activityId: activityId,
            acceptedTypes: acceptedTypes
          })
            .then(goResult)
            .catch(goResult)
          return
        }
        goResult()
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
        } else if (message.length > 18 || /姓名|上限|最多|重复|名额/.test(message)) {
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
