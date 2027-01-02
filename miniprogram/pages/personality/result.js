const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')

const SECTIONS = [
  { key: 'description', name: '类型简介', icon: '🌈' },
  { key: 'traits', name: '性格特点', icon: '🧸' },
  { key: 'strengths', name: '优势亮点', icon: '✨' },
  { key: 'growth', name: '成长建议', icon: '🌱' },
  { key: 'workStyle', name: '工作风格', icon: '💼' },
  { key: 'relations', name: '人际交往', icon: '🫧' },
  { key: 'careers', name: '适合职业', icon: '🎨' }
]

function decorateResult(data) {
  const sections = SECTIONS.map((item) =>
    Object.assign({}, item, { content: String(data[item.key] || '').trim() })
  ).filter((item) => item.content)
  const dimensions = (data.dimensions || []).map((item) =>
    Object.assign({}, item, {
      leftActive: item.preferred === item.left,
      rightActive: item.preferred === item.right
    })
  )
  let durationText = ''
  if (data.durationSeconds !== null && data.durationSeconds !== undefined) {
    const seconds = Number(data.durationSeconds) || 0
    if (seconds >= 60) {
      const minutes = Math.floor(seconds / 60)
      const rest = seconds % 60
      durationText = rest ? minutes + ' 分 ' + rest + ' 秒' : minutes + ' 分钟'
    } else {
      durationText = seconds + ' 秒'
    }
  }
  return Object.assign({}, data, {
    typeEmoji: data.typeEmoji || '✨',
    sections: sections,
    dimensions: dimensions,
    completedText: data.completedAt ? format.formatDateTime(data.completedAt) : '',
    durationText: durationText
  })
}

Page({
  data: {
    loading: true,
    error: '',
    result: null
  },

  onLoad(options) {
    this.resultId = options && options.id ? String(options.id) : ''
    if (!this.resultId) {
      this.setData({ loading: false, error: '测试结果不存在' })
      return
    }
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.loadResult())
  },

  loadResult() {
    this.setData({ loading: true, error: '' })
    api.getPersonalityResult(this.resultId)
      .then((data) => {
        this.setData({ loading: false, result: decorateResult(data) })
      })
      .catch((err) => {
        this.setData({
          loading: false,
          error: (err && err.message) || '结果加载失败'
        })
      })
  },

  retryLoad() {
    this.loadResult()
  },

  restartTest() {
    wx.removeStorageSync('personality_progress_v1')
    wx.navigateTo({ url: '/pages/personality/quiz?restart=1' })
  },

  goBack() {
    const pages = getCurrentPages()
    if (pages.length > 1) {
      wx.navigateBack({ fail() {} })
      return
    }
    wx.switchTab({ url: '/pages/activity/index', fail() {} })
  },

  onShareAppMessage() {
    const result = this.data.result
    return {
      title: result
        ? '我的性格是 ' + result.typeCode + ' ' + result.typeName + ' ' + result.typeEmoji
        : '测测你的性格小宇宙 ✨',
      path: '/pages/personality/index'
    }
  }
})
