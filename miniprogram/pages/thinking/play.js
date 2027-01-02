const ALL_QUESTIONS = require('./questions')
const api = require('../../utils/api')
const auth = require('../../utils/auth')

const LEVEL_META = {
  beginner: { text: '初阶' },
  middle: { text: '中阶' },
  advanced: { text: '高阶' }
}

function formatClock(totalSeconds) {
  const value = Math.max(0, Math.floor(totalSeconds || 0))
  const minutes = Math.floor(value / 60)
  const seconds = value % 60
  const mm = String(minutes).padStart(2, '0')
  const ss = String(seconds).padStart(2, '0')
  return mm + ':' + ss
}

Page({
  data: {
    level: 'beginner',
    levelText: '初阶',
    loading: true,
    error: '',
    total: 0,
    index: 0,
    progressPercent: 0,
    current: null,
    options: [],
    tiles: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 12],
    selected: 0,
    checked: false,
    isCorrect: false,
    correctNumber: 0,
    isLast: false,
    timeText: '00:00',
    finished: false,
    firstTryCorrect: 0,
    totalTimeText: '00:00'
  },

  onLoad(options) {
    const level = options && options.level && LEVEL_META[options.level] ? options.level : 'beginner'
    this._level = level
    this._questions = ALL_QUESTIONS.filter((item) => item.level === level)
    this._accMs = 0
    this._activeStart = null
    this._timer = null
    this._totalMs = 0
    this._finished = false
    this._attemptedWrong = false
    this._firstTryCorrect = 0
    auth.ensureLogin().catch(() => {})
    if (!this._questions.length) {
      this.setData({ loading: false, error: '题目准备中，请稍后再试' })
      return
    }
    this.setData({
      loading: false,
      level: level,
      levelText: LEVEL_META[level].text,
      total: this._questions.length
    })
    this.renderQuestion(0)
    this.startTimer()
  },

  onShow() {
    if (this._questions && this._questions.length && !this._finished) {
      this.resumeTimer()
    }
  },

  onHide() {
    if (this._questions && this._questions.length && !this._finished) {
      this.pauseTimer()
      this.submitSegment()
    }
  },

  onUnload() {
    this.pauseTimer()
    if (this._questions && this._questions.length && !this._finished) {
      this.submitSegment()
    }
  },

  elapsedMs() {
    return this._accMs + (this._activeStart ? Date.now() - this._activeStart : 0)
  },

  updateClock() {
    this.setData({ timeText: formatClock(Math.floor(this.elapsedMs() / 1000)) })
  },

  startTimer() {
    if (this._finished) return
    if (this._timer) clearInterval(this._timer)
    this._activeStart = Date.now()
    this.updateClock()
    this._timer = setInterval(() => this.updateClock(), 1000)
  },

  resumeTimer() {
    if (this._finished || this._activeStart) return
    this._activeStart = Date.now()
    if (this._timer) clearInterval(this._timer)
    this._timer = setInterval(() => this.updateClock(), 1000)
    this.updateClock()
  },

  pauseTimer() {
    if (this._activeStart) {
      this._accMs += Date.now() - this._activeStart
      this._activeStart = null
    }
    if (this._timer) {
      clearInterval(this._timer)
      this._timer = null
    }
  },

  submitSegment() {
    const ms = this.elapsedMs()
    this._accMs = 0
    if (ms <= 0) return
    this._totalMs += ms
    const seconds = Math.floor(ms / 1000)
    if (seconds < 3) return
    api.recordThinkingTraining({
      level: this._level,
      durationSeconds: seconds
    }).catch(() => {})
  },

  renderQuestion(index) {
    const total = this._questions.length
    const question = this._questions[index]
    this._attemptedWrong = false
    this.setData({
      index: index,
      progressPercent: Math.round((index / total) * 100),
      current: question,
      options: question.options,
      selected: 0,
      checked: false,
      isCorrect: false,
      correctNumber: 0,
      isLast: index === total - 1
    })
  },

  onTileTap(e) {
    if (this.data.checked || this.data.finished) return
    const num = Number(e.currentTarget.dataset.num)
    if (!num) return
    this.setData({ selected: num })
  },

  onCheckTap() {
    if (this.data.checked || this.data.finished) return
    if (!this.data.selected) {
      wx.showToast({ title: '先选一个数字块放进答案窗哦～', icon: 'none' })
      return
    }
    const current = this.data.current
    if (!current) return
    const correctNumber = current.answer + 1
    const isCorrect = this.data.selected === correctNumber
    if (!isCorrect) {
      this._attemptedWrong = true
    } else if (!this._attemptedWrong) {
      this._firstTryCorrect += 1
    }
    this.setData({
      checked: true,
      isCorrect: isCorrect,
      correctNumber: correctNumber
    })
  },

  retryQuestion() {
    if (this.data.finished) return
    this.setData({
      checked: false,
      isCorrect: false,
      selected: 0,
      correctNumber: 0
    })
  },

  nextQuestion() {
    if (!this.data.isCorrect) return
    const nextIndex = this.data.index + 1
    if (nextIndex >= this._questions.length) {
      this.finishTraining()
      return
    }
    this.renderQuestion(nextIndex)
  },

  finishTraining() {
    if (this._finished) return
    this._finished = true
    this.pauseTimer()
    this.submitSegment()
    this.setData({
      finished: true,
      firstTryCorrect: this._firstTryCorrect,
      totalTimeText: formatClock(Math.floor(this._totalMs / 1000))
    })
  },

  restartTraining() {
    this._finished = false
    this._accMs = 0
    this._totalMs = 0
    this._activeStart = null
    this._attemptedWrong = false
    this._firstTryCorrect = 0
    this.setData({
      finished: false,
      timeText: '00:00',
      totalTimeText: '00:00',
      firstTryCorrect: 0
    })
    this.renderQuestion(0)
    this.startTimer()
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
    return {
      title: '公车板思维训练，一起来动动小脑筋 🚌',
      path: '/pages/thinking/index'
    }
  }
})
