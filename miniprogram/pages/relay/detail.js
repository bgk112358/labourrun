const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')

// 服务端排队超时为 30 秒，客户端兜底略晚一点，避免与服务端失败响应竞争
const SUBMIT_TIMEOUT_MS = 32000
const POLL_INTERVAL_MS = 3000

function decorateRelay(data) {
  const entries = (data.entries || []).map((item) =>
    Object.assign({}, item, {
      avatarUrl: item.avatarUrl ? format.resolveImageUrl(item.avatarUrl) : '',
      avatarText: String(item.nickname || '微').slice(0, 1),
      timeText: item.createdAt ? format.formatDateTime(item.createdAt) : ''
    })
  )
  const confirmedEntries = entries.filter((item) => item.status !== 'waitlisted')
  const waitlistEntries = entries.filter((item) => item.status === 'waitlisted')
  const capacity = Number(data.capacity || 0)
  const confirmedCount = confirmedEntries.length
  const waitlistCount = waitlistEntries.length
  const isFull = capacity > 0 && confirmedCount >= capacity
  const myEntry = entries.find((item) => item.isMine) || null
  const isOpen = data.status === 'open'
  let statusText = '已结束'
  let statusClass = 'closed'
  if (isOpen) {
    statusText = isFull ? '已满' : '进行中'
    statusClass = isFull ? 'full' : 'open'
  }
  return Object.assign({}, data, {
    entries: entries,
    confirmedEntries: confirmedEntries,
    waitlistEntries: waitlistEntries,
    entryCount: entries.length,
    capacity: capacity,
    confirmedCount: confirmedCount,
    waitlistCount: waitlistCount,
    isFull: isFull,
    myEntry: myEntry,
    isOpen: isOpen,
    statusText: statusText,
    statusClass: statusClass,
    phoneRequired: Boolean(data.phoneRequired),
    activityTime: data.activityTime || '',
    inputPlaceholder: data.remarkExample ? '例如：' + data.remarkExample : '请输入名字'
  })
}

Page({
  data: {
    loading: true,
    error: '',
    relay: null,
    entries: [],
    confirmedEntries: [],
    waitlistEntries: [],
    capacity: 0,
    confirmedCount: 0,
    waitlistCount: 0,
    isFull: false,
    myEntry: null,
    isOpen: true,
    sheetVisible: false,
    editingEntryId: '',
    editRemark: '',
    editPhone: '',
    remarkInput: '',
    phoneInput: '',
    remarkCount: 0,
    submitting: false,
    submitText: '正在提交接龙...'
  },

  onLoad(options) {
    this.relayId = options && options.id ? String(options.id) : ''
    this._submitToken = 0
    if (!this.relayId) {
      this.setData({ loading: false, error: '接龙不存在' })
      return
    }
    this.loadWithLogin(false)
  },

  onShow() {
    if (this.relayId && this._loaded) {
      this.startPolling()
      this.loadWithLogin(true)
    }
  },

  onHide() {
    this.stopPolling()
  },

  onUnload() {
    this._unloaded = true
    this.stopPolling()
    this.clearSubmitTimer()
  },

  startPolling() {
    if (this._pollTimer) return
    this._pollTimer = setInterval(() => {
      if (this.data.submitting || this.data.sheetVisible || this.data.editingEntryId) return
      if (!auth.hasValidSession()) {
        this.loadWithLogin(true)
        return
      }
      this.loadDetail(true)
    }, POLL_INTERVAL_MS)
  },

  stopPolling() {
    if (this._pollTimer) {
      clearInterval(this._pollTimer)
      this._pollTimer = null
    }
  },

  loadWithLogin(silent) {
    auth.ensureLogin()
      .catch(() => {})
      .then(() => {
        if (this._unloaded) return
        this.loadDetail(silent)
      })
  },

  loadDetail(silent) {
    if (!this.relayId) return
    if (this._fetching) return
    this._fetching = true
    if (!silent) {
      this.setData({ loading: true, error: '' })
    }
    api.getRelay(this.relayId)
      .then((data) => {
        this._fetching = false
        if (this._unloaded) return
        this._loaded = true
        const relay = decorateRelay(data)
        this.setData({
          loading: false,
          error: '',
          relay: relay,
          entries: relay.entries,
          confirmedEntries: relay.confirmedEntries,
          waitlistEntries: relay.waitlistEntries,
          capacity: relay.capacity,
          confirmedCount: relay.confirmedCount,
          waitlistCount: relay.waitlistCount,
          isFull: relay.isFull,
          myEntry: relay.myEntry,
          isOpen: relay.isOpen
        })
        this.startPolling()
      })
      .catch((err) => {
        this._fetching = false
        if (silent || this._unloaded) return
        this.setData({
          loading: false,
          error: (err && err.message) || '加载失败'
        })
      })
  },

  retryLoad() {
    this.loadDetail(false)
  },

  onPullDownRefresh() {
    if (!this.data.submitting) this.loadWithLogin(true)
    setTimeout(() => wx.stopPullDownRefresh(), 500)
  },

  onJoinTap() {
    if (this.data.submitting) return
    if (this.data.myEntry) {
      wx.showToast({ title: '无需重复提交', icon: 'none' })
      return
    }
    this.openCreateSheet()
  },

  openCreateSheet() {
    if (this.data.submitting) return
    if (!this.data.isOpen) return
    if (this.data.myEntry) {
      wx.showToast({ title: '无需重复提交', icon: 'none' })
      return
    }
    this.setData({
      sheetVisible: true,
      remarkInput: '',
      phoneInput: '',
      remarkCount: 0
    })
  },

  onEntryTap(e) {
    if (this.data.submitting) return
    const id = e.currentTarget.dataset.id
    if (!id) return
    if (this.data.editingEntryId === id) return
    const entry = (this.data.entries || []).find((item) => item.id === id)
    if (!entry || !entry.isMine) return
    if (!this.data.isOpen) {
      wx.showToast({ title: '接龙已结束', icon: 'none' })
      return
    }
    this.setData({
      editingEntryId: entry.id,
      editRemark: String(entry.remark || ''),
      editPhone: String(entry.phone || '')
    })
  },

  onEditRemarkInput(e) {
    this.setData({ editRemark: (e.detail && e.detail.value) || '' })
  },

  onEditPhoneInput(e) {
    const value = String((e.detail && e.detail.value) || '').replace(/\D/g, '').slice(0, 11)
    this.setData({ editPhone: value })
  },

  cancelInlineEdit() {
    if (this.data.submitting) return
    this.setData({ editingEntryId: '', editRemark: '', editPhone: '' })
  },

  saveInlineEdit() {
    if (this.data.submitting) return
    if (!this.data.isOpen) {
      wx.showToast({ title: '接龙已结束', icon: 'none' })
      return
    }
    const entryId = this.data.editingEntryId
    if (!entryId) return
    const remark = String(this.data.editRemark || '').trim()
    if (!remark) {
      wx.showToast({ title: '请填写名字', icon: 'none' })
      return
    }
    if (remark.length > 200) {
      wx.showToast({ title: '名字不能超过 200 字', icon: 'none' })
      return
    }
    const relay = this.data.relay || {}
    let phone = ''
    if (relay.phoneRequired) {
      phone = String(this.data.editPhone || '').trim()
      if (!phone) {
        wx.showToast({ title: '请填写手机号', icon: 'none' })
        return
      }
      if (!/^1[3-9]\d{9}$/.test(phone)) {
        wx.showToast({ title: '手机号格式不正确', icon: 'none' })
        return
      }
    }
    this.runSubmit('edit', { entryId: entryId, remark: remark, phone: phone })
  },

  cancelMyEntry() {
    if (this.data.submitting) return
    if (!this.data.isOpen) {
      wx.showToast({ title: '接龙已结束', icon: 'none' })
      return
    }
    const entry = this.data.myEntry
    if (!entry) return
    const isWaitlist = entry.status === 'waitlisted'
    wx.showModal({
      title: '取消接龙',
      content: isWaitlist
        ? '确认取消候补接龙？'
        : '确认取消接龙？取消后候补将按顺序自动接上。',
      confirmText: '取消接龙',
      confirmColor: '#E93B33',
      cancelText: '再想想',
      success: (res) => {
        if (res.confirm) {
          this.runSubmit('cancel', { entryId: entry.id })
        }
      }
    })
  },

  closeSheet() {
    if (this.data.submitting) return
    this.setData({ sheetVisible: false })
  },

  noop() {},

  onRemarkInput(e) {
    const value = e.detail.value || ''
    this.setData({
      remarkInput: value,
      remarkCount: value.length
    })
  },

  onPhoneInput(e) {
    const value = String((e.detail && e.detail.value) || '').replace(/\D/g, '').slice(0, 11)
    this.setData({ phoneInput: value })
  },

  confirmSubmit() {
    if (this.data.submitting) return
    if (!this.data.isOpen) {
      wx.showToast({ title: '接龙已结束', icon: 'none' })
      return
    }
    const remark = String(this.data.remarkInput || '').trim()
    if (!remark) {
      wx.showToast({ title: '请填写名字', icon: 'none' })
      return
    }
    if (remark.length > 200) {
      wx.showToast({ title: '名字不能超过 200 字', icon: 'none' })
      return
    }
    const relay = this.data.relay || {}
    let phone = ''
    if (relay.phoneRequired) {
      phone = String(this.data.phoneInput || '').trim()
      if (!phone) {
        wx.showToast({ title: '请填写手机号', icon: 'none' })
        return
      }
      if (!/^1[3-9]\d{9}$/.test(phone)) {
        wx.showToast({ title: '手机号格式不正确', icon: 'none' })
        return
      }
    }
    this.runSubmit('submit', { remark: remark, phone: phone })
  },

  clearSubmitTimer() {
    if (this._submitTimer) {
      clearTimeout(this._submitTimer)
      this._submitTimer = null
    }
  },

  runSubmit(action, options) {
    if (this.data.submitting) return
    const token = this._submitToken + 1
    this._submitToken = token
    const submitText = action === 'cancel'
      ? '正在取消接龙...'
      : action === 'edit'
        ? '正在保存修改...'
        : '正在提交接龙...'
    this.setData({ submitting: true, submitText: submitText })

    let requestPromise
    if (action === 'cancel') {
      requestPromise = api.cancelRelayEntry(this.relayId, options.entryId)
    } else if (action === 'edit') {
      requestPromise = api.updateRelayEntry(this.relayId, options.entryId, {
        remark: options.remark,
        phone: options.phone || undefined
      })
    } else {
      requestPromise = api.createRelayEntry(this.relayId, {
        remark: options.remark,
        phone: options.phone || undefined
      })
    }

    const timeoutPromise = new Promise((resolve, reject) => {
      this._submitTimer = setTimeout(() => {
        reject(new Error('SUBMIT_TIMEOUT'))
      }, SUBMIT_TIMEOUT_MS)
    })

    Promise.race([requestPromise, timeoutPromise])
      .then((data) => {
        if (token !== this._submitToken || this._unloaded) return
        this.clearSubmitTimer()
        const relay = decorateRelay(data)
        this.setData({
          submitting: false,
          sheetVisible: false,
          editingEntryId: '',
          editRemark: '',
          editPhone: '',
          relay: relay,
          entries: relay.entries,
          confirmedEntries: relay.confirmedEntries,
          waitlistEntries: relay.waitlistEntries,
          capacity: relay.capacity,
          confirmedCount: relay.confirmedCount,
          waitlistCount: relay.waitlistCount,
          isFull: relay.isFull,
          myEntry: relay.myEntry,
          isOpen: relay.isOpen
        })
        const result = data.result || {}
        let title = '接龙成功'
        if (action === 'cancel') {
          title = result.promotedCount ? '已取消，候补已自动接上' : '已取消接龙'
        } else if (action === 'edit') {
          title = '修改成功'
        } else if (result.status === 'waitlisted') {
          title = '已加入候补接龙'
        }
        wx.showToast({
          title: title,
          icon: title.length > 7 ? 'none' : 'success',
          duration: title.length > 7 ? 2000 : 1500
        })
      })
      .catch((err) => {
        if (token !== this._submitToken || this._unloaded) return
        this.clearSubmitTimer()
        this.setData({ submitting: false })
        const raw = err && err.message ? err.message : ''
        const message = raw === 'SUBMIT_TIMEOUT' ? '提交超时，请稍后重试' : (raw || '提交失败')
        wx.showToast({ title: message, icon: 'none', duration: 2500 })
        if (/已结束|下架|不存在|无权/.test(message)) {
          this.setData({ sheetVisible: false, editingEntryId: '', editRemark: '', editPhone: '' })
          this.loadDetail(false)
          return
        }
        if (/无需重复提交/.test(message)) {
          this.setData({ sheetVisible: false })
          this.loadDetail(true)
          return
        }
        // 超时或网络异常后稍等再同步一次列表，确保展示服务端真实结果
        setTimeout(() => this.loadDetail(true), 800)
      })
  },

  onShareAppMessage() {
    const relay = this.data.relay
    return {
      title: relay ? relay.title : '接龙',
      path: '/pages/relay/detail?id=' + this.relayId
    }
  }
})
