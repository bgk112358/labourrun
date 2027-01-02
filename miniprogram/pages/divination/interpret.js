const api = require('../../utils/api')
const auth = require('../../utils/auth')

const AGE_STORAGE_KEY = 'divination_age_group'
const AGE_OPTIONS = [
  { value: 'under18', label: '18 岁以下', desc: '成长探索期' },
  { value: '18_24', label: '18-24 岁', desc: '探索起步期' },
  { value: '25_34', label: '25-34 岁', desc: '建立发展期' },
  { value: '35_44', label: '35-44 岁', desc: '责任转型期' },
  { value: '45_54', label: '45-54 岁', desc: '调整深耕期' },
  { value: '55_plus', label: '55 岁以上', desc: '沉淀传承期' }
]
const FOCUS_OPTIONS = [
  { key: 'general', label: '综合' },
  { key: 'love', label: '感情' },
  { key: 'career', label: '事业' },
  { key: 'study', label: '学业' },
  { key: 'social', label: '人际' },
  { key: 'finance', label: '财务' },
  { key: 'health', label: '健康' }
]

function validAgeGroup(value) {
  return AGE_OPTIONS.some((item) => item.value === value)
}

Page({
  data: {
    loading: true,
    updating: false,
    error: '',
    focus: 'general',
    focusOptions: FOCUS_OPTIONS,
    ageOptions: AGE_OPTIONS,
    ageSheetVisible: false,
    ageSelected: '',
    interpretation: null
  },

  onLoad(options) {
    this.recordId = options && options.recordId ? String(options.recordId) : ''
    this.category = options && options.category ? String(options.category) : ''
    if (!this.recordId) {
      this.setData({ loading: false, error: '缺少记录信息，请返回重新占卜' })
      return
    }
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.init())
  },

  init() {
    if (this.needsAge()) {
      const saved = wx.getStorageSync(AGE_STORAGE_KEY) || ''
      if (validAgeGroup(saved)) {
        this.ageGroup = saved
        this.setData({ ageSelected: saved })
        this.fetchInterpret()
      } else {
        this.ageGroup = ''
        this.setData({ loading: false, ageSheetVisible: true })
      }
      return
    }
    this.ageGroup = ''
    this.fetchInterpret()
  },

  needsAge() {
    return this.category === 'tarot' || this.category === 'iching' ||
      this.category === 'fortune' || this.category === 'dream'
  },

  fetchInterpret() {
    const hasContent = !!this.data.interpretation
    if (hasContent) {
      this.setData({ updating: true, error: '' })
    } else {
      this.setData({ loading: true, error: '' })
    }
    const payload = {
      recordId: this.recordId,
      focus: this.data.focus
    }
    if (this.needsAge() && this.ageGroup) payload.ageGroup = this.ageGroup
    const seq = (this._seq || 0) + 1
    this._seq = seq
    api.interpretDivination(payload)
      .then((data) => {
        if (seq !== this._seq) return
        if (data && data.category) this.category = data.category
        this.setData({
          loading: false,
          updating: false,
          error: '',
          interpretation: data,
          focus: (data && data.focus) || this.data.focus
        })
      })
      .catch((err) => {
        if (seq !== this._seq) return
        const message = (err && err.message) || '解读失败，请稍后重试'
        if (hasContent) {
          this.setData({ updating: false })
          wx.showToast({ title: message, icon: 'none' })
        } else {
          this.setData({ loading: false, updating: false, error: message })
        }
      })
  },

  changeFocus(e) {
    const key = e.currentTarget.dataset.key
    if (!key || key === this.data.focus || this.data.updating || this.data.loading) return
    this.setData({ focus: key })
    this.fetchInterpret()
  },

  openAgeSheet() {
    const info = this.data.interpretation && this.data.interpretation.age
    if (info && info.editable === false) return
    this.setData({ ageSheetVisible: true })
  },

  closeAgeSheet() {
    this.setData({ ageSheetVisible: false })
  },

  selectAge(e) {
    const value = e.currentTarget.dataset.value || ''
    if (value && validAgeGroup(value)) {
      wx.setStorageSync(AGE_STORAGE_KEY, value)
      this.ageGroup = value
      this.setData({ ageSheetVisible: false, ageSelected: value })
    } else {
      wx.removeStorageSync(AGE_STORAGE_KEY)
      this.ageGroup = ''
      this.setData({ ageSheetVisible: false, ageSelected: '' })
    }
    this.fetchInterpret()
  },

  skipAge() {
    wx.removeStorageSync(AGE_STORAGE_KEY)
    this.ageGroup = ''
    this.setData({ ageSheetVisible: false, ageSelected: '' })
    this.fetchInterpret()
  },

  retryLoad() {
    this.fetchInterpret()
  },

  noop() {}
})
