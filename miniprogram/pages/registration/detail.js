const api = require('../../utils/api')
const format = require('../../utils/format')
const registrationUtil = require('../../utils/registration')
const subscribeUtil = require('../../utils/subscribe')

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

function buildFormEntries(formSnapshot, formData) {
  const snapshot = formSnapshot || {}
  const fields = snapshot.fields || []
  const data = formData || {}
  if (fields.length) {
    return fields
      .filter((field) => field.type !== 'description')
      .map((field) => ({
        label: field.label,
        value: displayValue(data[field.key])
      }))
  }
  return Object.keys(data).map((key) => ({
    label: key,
    value: displayValue(data[key])
  }))
}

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
  const text = String(value || '').replace('T', ' ')
  const parts = text.split(' ')
  return {
    dateValue: parts[0] || '',
    timeValue: parts[1] ? parts[1].slice(0, 5) : ''
  }
}

function buildEditFields(formSnapshot, rawData) {
  const fields = (formSnapshot && formSnapshot.fields) || []
  const data = rawData || {}
  return fields.map((field) => {
    const item = Object.assign({}, field)
    item.options = (field.options || []).map((option) =>
      Object.assign({}, option, { checked: false })
    )
    item.inputType = field.type === 'number'
      ? 'number'
      : field.type === 'idcard'
        ? 'idcard'
        : field.type === 'phone'
          ? 'number'
          : 'text'
    const raw = data[field.key]
    item.dateValue = ''
    item.timeValue = ''
    item.regionValue = []
    item.selectedIndex = 0
    item.valueText = ''
    if (field.type === 'checkbox') {
      item.value = Array.isArray(raw) ? raw.slice() : []
      item.options.forEach((option) => {
        option.checked = item.value.indexOf(option.value) > -1
      })
    } else if (field.type === 'agreement') {
      item.value = raw === true
    } else if (field.type === 'image' || field.type === 'file') {
      item.value = Array.isArray(raw) ? raw.slice() : []
    } else if (raw === undefined || raw === null) {
      item.value = field.defaultValue || ''
    } else {
      item.value = raw
    }
    if (field.type === 'select' && item.options.length) {
      const selectedIndex = item.options.findIndex((option) => option.value === item.value)
      if (selectedIndex > -1) {
        item.selectedIndex = selectedIndex
        item.valueText = item.options[selectedIndex].label
      }
    }
    if (field.type === 'datetime') {
      const parts = splitDateTime(item.value)
      item.dateValue = parts.dateValue
      item.timeValue = parts.timeValue || '09:00'
    }
    if (field.type === 'region') {
      if (Array.isArray(item.value)) item.regionValue = item.value
      else if (typeof item.value === 'string' && item.value) item.regionValue = item.value.split(' ')
    }
    item.visible = fieldVisible(item, data)
    return item
  })
}

function collectEditFormData(fields) {
  const data = {}
  ;(fields || []).forEach((field) => {
    if (field.type === 'description') return
    data[field.key] = field.value
  })
  return data
}

function getEditEntryName(fields, fallback) {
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
  return fallback || '未填写姓名'
}

function buildNewEntry(form, index) {
  return {
    id: 'new_' + Date.now() + '_' + index,
    registrationNo: '',
    status: '',
    statusText: '新增',
    statusClass: 'warn',
    displayName: '新增报名',
    formEntries: [],
    editFields: buildEditFields(form, {}),
    canEdit: true,
    isNew: true,
    collapsed: false
  }
}

Page({
  data: {
    id: '',
    registration: null,
    statusDesc: '',
    groupEntries: [],
    canEditAny: false,
    editing: false,
    saving: false,
    maxPersons: 1,
    editForm: null,
    afterSubmitDisplay: null,
    messageConfig: null,
    reminderSubscribed: false,
    noticeSubscribed: false,
    remindBeforeMinutes: 120,
    canSubscribeReminder: false,
    subscribing: false,
    loading: true
  },

  onLoad(options) {
    this.setData({ id: options.id || '' })
    this.load()
    this.loadMessageConfig()
  },

  loadMessageConfig() {
    api.getMessageConfig()
      .then((config) => this.setData({ messageConfig: config || null }))
      .catch(() => {})
  },

  subscribeReminder() {
    if (this.data.subscribing) return
    const config = this.data.messageConfig
    const registration = this.data.registration
    if (!registration) return
    if (!config || !config.remindConfigured) {
      wx.showToast({ title: '活动提醒暂未开放', icon: 'none' })
      return
    }
    this.setData({ subscribing: true })
    subscribeUtil.requestAndRecord(registration.activityId, config)
      .then((result) => {
        const accepted = (result.acceptedTypes || []).indexOf('activity_remind') > -1
        this.setData({
          subscribing: false,
          reminderSubscribed: Boolean(result.reminderSubscribed || accepted || this.data.reminderSubscribed),
          noticeSubscribed: Boolean(result.noticeSubscribed || (result.acceptedTypes || []).indexOf('activity_notice') > -1 || this.data.noticeSubscribed)
        })
        wx.showToast({
          title: accepted ? '已开启活动提醒' : '未开启提醒',
          icon: accepted ? 'success' : 'none'
        })
      })
      .catch((err) => {
        this.setData({ subscribing: false })
        const message = (err && err.message) || '订阅失败'
        if (message.indexOf('cancel') > -1) return
        wx.showToast({ title: message, icon: 'none' })
      })
  },

  load() {
    api.getRegistration(this.data.id)
      .then((registration) => {
        const data = registrationUtil.normalize(registration)
        const sourceList =
          Array.isArray(data.groupRegistrations) && data.groupRegistrations.length
            ? data.groupRegistrations
            : [{
                id: data.id,
                registrationNo: data.registrationNo,
                status: data.status,
                statusText: data.statusText,
                displayName: data.displayName,
                formSnapshot: data.formSnapshot,
                formData: data.formData,
                editFormData: data.formData,
                canEdit: Boolean(data.canEdit),
                isCurrent: true
              }]
        const groupEntries = sourceList.map((item, idx) => {
          const canEdit = Boolean(item.canEdit)
          const rawData = item.editFormData || {}
          const editFields = buildEditFields(item.formSnapshot, rawData)
          return {
            id: item.id || ('group_' + idx),
            registrationNo: item.registrationNo || '-',
            status: item.status || '',
            statusText: item.statusText || format.statusText(item.status),
            statusClass: format.statusClass(item.status),
            displayName: item.displayName || '未填写姓名',
            formEntries: buildFormEntries(item.formSnapshot, item.formData),
            editFields: editFields,
            canEdit: canEdit,
            isNew: false,
            collapsed: true
          }
        })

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
        this.deletedRegistrationIds = []
        const maxPersons = Math.min(
          10,
          Math.max(1, Number(data.maxRegistrationsPerUser) || 1)
        )
        this.setData({
          registration: data,
          statusDesc: STATUS_DESC[data.status] || '',
          groupEntries: groupEntries,
          canEditAny: groupEntries.some((item) => item.canEdit),
          editing: false,
          saving: false,
          maxPersons: maxPersons,
          editForm: null,
          afterSubmitDisplay: afterSubmitDisplay,
          reminderSubscribed: Boolean(data.reminderSubscribed),
          noticeSubscribed: Boolean(data.noticeSubscribed),
          remindBeforeMinutes: Number(data.remindBeforeMinutes) || 120,
          canSubscribeReminder:
            subscribeUtil.isActiveStatus(data.status) && data.remindEnabled !== false,
          loading: false
        })
      })
      .catch((err) => {
        this.setData({ loading: false })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  togglePersonEntry(e) {
    const index = Number(e.currentTarget.dataset.index)
    const entry = this.data.groupEntries[index]
    if (!entry) return
    this.setData({
      ['groupEntries[' + index + '].collapsed']: !entry.collapsed
    })
  },

  startEdit() {
    if (!this.data.canEditAny) {
      wx.showToast({ title: '当前报名状态不支持编辑', icon: 'none' })
      return
    }
    if (this.data.editForm) {
      this.openEditMode()
      return
    }
    const registration = this.data.registration || {}
    wx.showLoading({ title: '加载表单' })
    api.getForm(registration.activityId, registration.sessionId || undefined)
      .then((form) => {
        this.setData({ editForm: form })
        this.openEditMode()
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '表单加载失败', icon: 'none' })
      })
      .finally(() => wx.hideLoading())
  },

  openEditMode() {
    this.deletedRegistrationIds = []
    this.setData({ editing: true })
    wx.showToast({ title: '已进入编辑模式，点击报名信息可修改', icon: 'none' })
  },

  cancelEdit() {
    if (this.data.saving) return
    this.deletedRegistrationIds = []
    this.setData({ editing: false, editForm: null })
    this.load()
  },

  addPerson() {
    const entries = this.data.groupEntries || []
    const max = this.data.maxPersons || 1
    if (entries.length >= max) {
      wx.showToast({ title: '同一微信号最多可报名 ' + max + ' 人', icon: 'none' })
      return
    }
    const form = this.data.editForm
    if (!form) {
      wx.showToast({ title: '表单加载中，请稍后再试', icon: 'none' })
      return
    }
    const entry = buildNewEntry(form, entries.length)
    this.setData({ groupEntries: entries.concat([entry]) })
    wx.showToast({ title: '已新增报名，请填写信息', icon: 'none' })
  },

  removePerson(e) {
    const index = Number(e.currentTarget.dataset.index)
    const entries = this.data.groupEntries || []
    const entry = entries[index]
    if (!entry) return
    if (entries.length <= 1) {
      wx.showToast({ title: '至少保留一条报名信息', icon: 'none' })
      return
    }
    if (!entry.isNew && !entry.canEdit) {
      wx.showToast({ title: '当前报名状态不允许删除', icon: 'none' })
      return
    }
    wx.showModal({
      title: '删除报名信息',
      content: entry.isNew
        ? '确认删除这条新增的报名信息？'
        : '确认删除「' + (entry.displayName || '该报名人') + '」的报名信息？',
      confirmColor: '#E93B33',
      success: (res) => {
        if (!res.confirm) return
        const current = this.data.groupEntries || []
        const targetIndex = current.findIndex((item) => String(item.id) === String(entry.id))
        if (targetIndex < 0) return
        const next = current.slice()
        next.splice(targetIndex, 1)
        if (!entry.isNew) {
          this.deletedRegistrationIds = (this.deletedRegistrationIds || []).concat([
            String(entry.id)
          ])
        }
        this.setData({ groupEntries: next })
        wx.showToast({ title: '已删除', icon: 'success' })
      }
    })
  },

  expandEntry(entryIndex) {
    const entry = this.data.groupEntries[entryIndex]
    if (!entry || !entry.collapsed) return
    this.setData({ ['groupEntries[' + entryIndex + '].collapsed']: false })
  },

  refreshEditEntry(entryIndex) {
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const fields = (entry.editFields || []).map((field) => Object.assign({}, field))
    const formData = collectEditFormData(fields)
    const updates = {}
    fields.forEach((field, index) => {
      const visible = fieldVisible(field, formData)
      if (field.visible !== visible) {
        updates['groupEntries[' + entryIndex + '].editFields[' + index + '].visible'] = visible
        field.visible = visible
      }
    })
    const name = getEditEntryName(fields, entry.displayName)
    if (name !== entry.displayName) {
      updates['groupEntries[' + entryIndex + '].displayName'] = name
    }
    if (Object.keys(updates).length) this.setData(updates)
  },

  updateEditField(entryIndex, fieldIndex, value, extra) {
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
    if (!field) return
    const data = {
      ['groupEntries[' + entryIndex + '].editFields[' + fieldIndex + '].value']: value
    }
    if (extra) Object.assign(data, extra)
    this.setData(data, () => this.refreshEditEntry(entryIndex))
  },

  onEditInput(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    this.updateEditField(entryIndex, fieldIndex, e.detail.value)
  },

  onEditDateChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    this.updateEditField(entryIndex, fieldIndex, e.detail.value)
  },

  onEditDateTimeDateChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
    const value = `${e.detail.value} ${field.timeValue || '09:00'}`
    this.setData({
      ['groupEntries[' + entryIndex + '].editFields[' + fieldIndex + '].dateValue']: e.detail.value
    }, () => this.updateEditField(entryIndex, fieldIndex, value))
  },

  onEditDateTimeTimeChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
    const value = `${field.dateValue || ''} ${e.detail.value}`.trim()
    this.setData({
      ['groupEntries[' + entryIndex + '].editFields[' + fieldIndex + '].timeValue']: e.detail.value
    }, () => this.updateEditField(entryIndex, fieldIndex, value))
  },

  onEditRegionChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    const value = (e.detail.value || []).join(' ')
    this.setData({
      ['groupEntries[' + entryIndex + '].editFields[' + fieldIndex + '].regionValue']: e.detail.value
    }, () => this.updateEditField(entryIndex, fieldIndex, value))
  },

  onEditSelectRadio(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    this.updateEditField(entryIndex, fieldIndex, e.currentTarget.dataset.value)
  },

  onEditToggleCheckbox(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    const optionIndex = Number(e.currentTarget.dataset.optionIndex)
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
    const options = field.options.slice()
    options[optionIndex].checked = !options[optionIndex].checked
    const value = options.filter((item) => item.checked).map((item) => item.value)
    this.setData({
      ['groupEntries[' + entryIndex + '].editFields[' + fieldIndex + '].options']: options,
      ['groupEntries[' + entryIndex + '].editFields[' + fieldIndex + '].value']: value
    }, () => this.refreshEditEntry(entryIndex))
  },

  onEditSelectChange(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    const selectedIndex = Number(e.detail.value)
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
    const option = field.options[selectedIndex]
    this.setData({
      ['groupEntries[' + entryIndex + '].editFields[' + fieldIndex + '].selectedIndex']: selectedIndex,
      ['groupEntries[' + entryIndex + '].editFields[' + fieldIndex + '].value']: option.value,
      ['groupEntries[' + entryIndex + '].editFields[' + fieldIndex + '].valueText']: option.label
    }, () => this.refreshEditEntry(entryIndex))
  },

  onEditToggleAgreementField(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
    this.updateEditField(entryIndex, fieldIndex, !field.value)
  },

  uploadEditFiles(entryIndex, fieldIndex, tempFiles) {
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
    const current = Array.isArray(field.value) ? field.value : []
    const available = Math.max(0, 3 - current.length)
    const selected = tempFiles.slice(0, available)
    if (!selected.length) return
    wx.showLoading({ title: '上传中...' })
    Promise.all(selected.map((filePath) => api.uploadFormFile(filePath)))
      .then((results) => {
        wx.hideLoading()
        const urls = results.map((item) => format.resolveImageUrl(item.url))
        this.updateEditField(entryIndex, fieldIndex, current.concat(urls))
        wx.showToast({ title: '上传成功', icon: 'success' })
      })
      .catch((err) => {
        wx.hideLoading()
        wx.showToast({ title: err.message || '上传失败', icon: 'none' })
      })
  },

  onEditChooseImage(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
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
        this.uploadEditFiles(entryIndex, fieldIndex, files)
      }
    })
  },

  onEditChooseFile(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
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
        this.uploadEditFiles(entryIndex, fieldIndex, files)
      }
    })
  },

  onEditRemoveUpload(e) {
    const entryIndex = Number(e.currentTarget.dataset.entry)
    const fieldIndex = Number(e.currentTarget.dataset.field)
    const fileIndex = Number(e.currentTarget.dataset.fileIndex)
    const entry = this.data.groupEntries[entryIndex]
    if (!entry) return
    const field = entry.editFields[fieldIndex]
    const value = (field.value || []).slice()
    value.splice(fileIndex, 1)
    this.updateEditField(entryIndex, fieldIndex, value)
  },

  validateEdit() {
    const entries = this.data.groupEntries || []
    const editable = entries
      .map((entry, index) => ({ entry: entry, index: index }))
      .filter((item) => item.entry.canEdit)
    if (!editable.length) {
      if ((this.deletedRegistrationIds || []).length) return true
      wx.showToast({ title: '没有可编辑的报名信息', icon: 'none' })
      return false
    }
    const seenNames = {}
    for (let i = 0; i < editable.length; i += 1) {
      const entry = editable[i].entry
      const entryIndex = editable[i].index
      const fields = entry.editFields || []
      const prefix = editable.length > 1 ? '报名人' + (i + 1) + '：' : ''
      for (let j = 0; j < fields.length; j += 1) {
        const field = fields[j]
        if (field.type === 'description' || field.status === 0) continue
        if (field.visible === false) continue
        const value = field.value
        if (field.required && isEmpty(value)) {
          this.expandEntry(entryIndex)
          wx.showToast({ title: prefix + '请填写' + field.label, icon: 'none' })
          return false
        }
        if (field.type === 'phone' && value && !/^1[3-9]\d{9}$/.test(value)) {
          this.expandEntry(entryIndex)
          wx.showToast({ title: prefix + '手机号格式不正确', icon: 'none' })
          return false
        }
        if (field.type === 'idcard' && value && !/^\d{17}[\dXx]$/.test(value)) {
          this.expandEntry(entryIndex)
          wx.showToast({ title: prefix + '身份证号格式不正确', icon: 'none' })
          return false
        }
        if (field.type === 'agreement' && field.required && value !== true) {
          this.expandEntry(entryIndex)
          wx.showToast({ title: prefix + '请勾选' + field.label, icon: 'none' })
          return false
        }
      }
      const name = String(getEditEntryName(fields, entry.displayName)).trim().toLowerCase()
      if (name && seenNames[name] !== undefined) {
        this.expandEntry(entryIndex)
        wx.showModal({
          title: '报名信息提示',
          content: `报名人 ${i + 1} 与其他报名人姓名重复，同一微信号同一活动姓名必须不同`,
          showCancel: false
        })
        return false
      }
      if (name) seenNames[name] = i
    }
    return true
  },

  saveEdit() {
    if (this.data.saving || !this.validateEdit()) return
    const entries = this.data.groupEntries || []
    const items = entries
      .filter((entry) => !entry.isNew && entry.canEdit)
      .map((entry) => ({
        registrationId: entry.id,
        formData: collectEditFormData(entry.editFields)
      }))
    const added = entries
      .filter((entry) => entry.isNew && entry.canEdit)
      .map((entry) => ({
        formData: collectEditFormData(entry.editFields)
      }))
    const deletedIds = (this.deletedRegistrationIds || []).slice()
    if (!items.length && !added.length && !deletedIds.length) {
      wx.showToast({ title: '没有需要保存的修改', icon: 'none' })
      return
    }
    const registration = this.data.registration || {}
    this.setData({ saving: true })
    api.updateRegistrationsBatch({
      items: items,
      added: added,
      deletedIds: deletedIds,
      activityId: registration.activityId,
      sessionId: registration.sessionId || null
    })
      .then((result) => {
        wx.showToast({ title: '已保存', icon: 'success' })
        const currentDeleted = deletedIds.indexOf(String(registration.id)) > -1
        this.deletedRegistrationIds = []
        this.setData({ editing: false, saving: false, editForm: null })
        if (currentDeleted) {
          const remaining = (result && result.remainingRegistrationIds) || []
          if (remaining.length) {
            this.setData({ id: remaining[0] }, () => this.load())
          } else {
            wx.redirectTo({ url: '/pages/registration/list' })
          }
          return
        }
        this.load()
      })
      .catch((err) => {
        this.setData({ saving: false })
        const message = err.message || '保存失败'
        wx.showModal({
          title: '保存失败',
          content: message,
          showCancel: false
        })
      })
  },

  previewDisplayImage(e) {
    const index = Number(e.currentTarget.dataset.index || 0)
    const images = (this.data.afterSubmitDisplay && this.data.afterSubmitDisplay.images) || []
    if (!images.length) return
    wx.previewImage({ current: images[index] || images[0], urls: images })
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
