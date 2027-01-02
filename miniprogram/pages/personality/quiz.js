const api = require('../../utils/api')
const auth = require('../../utils/auth')

const PROGRESS_KEY = 'personality_progress_v1'

Page({
  data: {
    loading: true,
    error: '',
    total: 0,
    index: 0,
    progressNum: 1,
    percent: 0,
    current: null,
    selected: '',
    isLast: false,
    allAnswered: false,
    submitting: false,
    submitText: '正在生成你的专属结果...'
  },

  onLoad(options) {
    this._answers = {}
    this._questions = []
    this._index = 0
    this._restart = Boolean(options && options.restart === '1')
    this._startAt = Date.now()
    this._advanceTimer = null
    if (this._restart) {
      wx.removeStorageSync(PROGRESS_KEY)
    }
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.loadQuestions())
  },

  onUnload() {
    if (this._advanceTimer) {
      clearTimeout(this._advanceTimer)
      this._advanceTimer = null
    }
  },

  loadQuestions() {
    this.setData({ loading: true, error: '' })
    api.getPersonalityQuestions()
      .then((data) => {
        const questions = data.list || []
        if (!questions.length) {
          this.setData({ loading: false, error: '题库还没有准备好，请稍后再试' })
          return
        }
        this._questions = questions
        let answers = {}
        let index = 0
        if (!this._restart) {
          let saved = null
          try {
            saved = wx.getStorageSync(PROGRESS_KEY)
          } catch (e) {
            saved = null
          }
          if (saved && saved.answers && typeof saved.index === 'number') {
            const validIds = {}
            questions.forEach((q) => {
              validIds[q.id] = true
            })
            Object.keys(saved.answers).forEach((key) => {
              const value = saved.answers[key]
              if (validIds[key] && (value === 'A' || value === 'B')) {
                answers[key] = value
              }
            })
            index = Math.min(Math.max(0, Number(saved.index) || 0), questions.length - 1)
          }
        }
        this._answers = answers
        this.setData({ loading: false, total: questions.length })
        this.renderIndex(index)
      })
      .catch((err) => {
        this.setData({
          loading: false,
          error: (err && err.message) || '题目加载失败'
        })
      })
  },

  retryLoad() {
    this.loadQuestions()
  },

  saveProgress() {
    const total = this._questions.length
    if (!total) return
    try {
      wx.setStorageSync(PROGRESS_KEY, {
        answers: this._answers,
        index: this._index,
        total: total,
        updatedAt: Date.now()
      })
    } catch (e) {}
  },

  renderIndex(index) {
    const total = this._questions.length
    if (!total) return
    const safeIndex = Math.min(Math.max(0, index), total - 1)
    this._index = safeIndex
    const current = this._questions[safeIndex]
    const answeredCount = Object.keys(this._answers).length
    this.setData({
      index: safeIndex,
      current: current,
      selected: this._answers[current.id] || '',
      progressNum: safeIndex + 1,
      percent: Math.round((answeredCount / total) * 100),
      isLast: safeIndex === total - 1,
      allAnswered: answeredCount === total
    })
    this.saveProgress()
  },

  onOptionTap(e) {
    if (this.data.submitting) return
    const answer = e.currentTarget.dataset.answer
    const current = this.data.current
    if (!current || (answer !== 'A' && answer !== 'B')) return
    this._answers[current.id] = answer
    const total = this.data.total
    const answeredCount = Object.keys(this._answers).length
    this.setData({
      selected: answer,
      percent: Math.round((answeredCount / total) * 100),
      allAnswered: answeredCount === total
    })
    this.saveProgress()
    if (this._advanceTimer) {
      clearTimeout(this._advanceTimer)
      this._advanceTimer = null
    }
    if (this._index < total - 1) {
      this._advanceTimer = setTimeout(() => {
        this._advanceTimer = null
        if (this._index < this._questions.length - 1) {
          this.renderIndex(this._index + 1)
        }
      }, 180)
    } else {
      this._advanceTimer = setTimeout(() => {
        this._advanceTimer = null
        this.submitAnswers()
      }, 260)
    }
  },

  prevQuestion() {
    if (this.data.submitting) return
    if (this._advanceTimer) {
      clearTimeout(this._advanceTimer)
      this._advanceTimer = null
    }
    if (this._index > 0) {
      this.renderIndex(this._index - 1)
    }
  },

  submitAnswers() {
    if (this.data.submitting) return
    const total = this._questions.length
    if (Object.keys(this._answers).length !== total) {
      wx.showToast({ title: '还有题目没有作答哦', icon: 'none' })
      return
    }
    const answers = this._questions.map((q) => ({
      questionId: Number(q.id),
      answer: this._answers[q.id]
    }))
    const durationSeconds = Math.max(0, Math.round((Date.now() - this._startAt) / 1000))
    this.setData({ submitting: true })
    api.submitPersonality({ answers: answers, durationSeconds: durationSeconds })
      .then((data) => {
        wx.removeStorageSync(PROGRESS_KEY)
        wx.redirectTo({ url: '/pages/personality/result?id=' + data.id })
      })
      .catch((err) => {
        this.setData({ submitting: false })
        wx.showToast({
          title: (err && err.message) || '提交失败，请稍后重试',
          icon: 'none',
          duration: 2500
        })
      })
  }
})
