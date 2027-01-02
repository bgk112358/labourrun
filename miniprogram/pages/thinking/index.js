const api = require('../../utils/api')
const auth = require('../../utils/auth')

const LEVELS = [
  {
    key: 'beginner',
    name: '初阶',
    emoji: '🌱',
    age: '基础认知',
    desc: '数一数、找位置、简单加减和分类，熟悉公车板玩法。',
    color: 'green',
    count: 24
  },
  {
    key: 'middle',
    name: '中阶',
    emoji: '🌼',
    age: '观察推理',
    desc: '找规律、分类计数、简单代换和方格找位置。',
    color: 'orange',
    count: 24
  },
  {
    key: 'advanced',
    name: '高阶',
    emoji: '🚀',
    age: '综合逻辑',
    desc: '数列、图形矩阵、等量推理、空间和条件推理。',
    color: 'blue',
    count: 24
  }
]

function formatMinutes(seconds) {
  const value = Number(seconds || 0)
  if (!value) return '0 分钟'
  if (value < 60) return value + ' 秒'
  const minutes = Math.floor(value / 60)
  const rest = value % 60
  return rest ? minutes + ' 分 ' + rest + ' 秒' : minutes + ' 分钟'
}

Page({
  data: {
    levels: LEVELS,
    loading: true,
    totalDurationText: '0 分钟',
    totalSessions: 0
  },

  onLoad() {
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.loadMine())
  },

  onShow() {
    if (this._loaded) this.loadMine()
  },

  loadMine() {
    api.getThinkingMine()
      .then((data) => {
        this._loaded = true
        this.setData({
          loading: false,
          totalDurationText: formatMinutes(data.totalDurationSeconds),
          totalSessions: data.totalSessions || 0
        })
      })
      .catch(() => {
        this._loaded = true
        this.setData({ loading: false })
      })
  },

  startLevel(e) {
    const level = e.currentTarget.dataset.level
    if (!level) return
    wx.navigateTo({ url: '/pages/thinking/play?level=' + level })
  },

  onShareAppMessage() {
    return {
      title: '公车板思维训练，一起来动动小脑筋 🚌',
      path: '/pages/thinking/index'
    }
  }
})
