const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')
const surveyUtil = require('../../utils/survey')

Page({
  data: {
    loading: true,
    error: '',
    survey: null,
    questions: [],
    readonlyTitle: '',
    readonlyDesc: '',
    submitting: false,
    submitted: false,
    submittedAtText: ''
  },

  onLoad(options) {
    this.surveyId = options && options.id ? String(options.id) : ''
    if (!this.surveyId) {
      this.setData({ loading: false, error: '问卷不存在' })
      return
    }
    this.loadDetail()
  },

  loadDetail() {
    if (!this.surveyId) return
    this.setData({ loading: true, error: '' })
    api.getSurveyDetail(this.surveyId)
      .then((data) => {
        const survey = surveyUtil.decorateDetail(data)
        const info = surveyUtil.readonlyInfo(survey)
        this.setData({
          loading: false,
          error: '',
          survey: survey,
          questions: survey.questions,
          readonlyTitle: info.title,
          readonlyDesc: info.desc,
          submitting: false,
          submitted: false,
          submittedAtText: ''
        })
      })
      .catch((err) => {
        this.setData({
          loading: false,
          error: err.message || '加载失败'
        })
      })
  },

  retryLoad() {
    this.loadDetail()
  },

  onSingleSelect(e) {
    const survey = this.data.survey
    if (!survey || !survey.canSubmit) return
    const qi = Number(e.currentTarget.dataset.qi)
    const key = e.currentTarget.dataset.key
    if (!key || isNaN(qi)) return
    this.setData({
      ['questions[' + qi + '].selectedKey']: key
    })
  },

  onMultipleToggle(e) {
    const survey = this.data.survey
    if (!survey || !survey.canSubmit) return
    const qi = Number(e.currentTarget.dataset.qi)
    const oi = Number(e.currentTarget.dataset.oi)
    if (isNaN(qi) || isNaN(oi)) return
    const question = this.data.questions[qi]
    if (!question || !question.options || !question.options[oi]) return
    const checked = !question.options[oi].checked
    this.setData({
      ['questions[' + qi + '].options[' + oi + '].checked']: checked
    })
  },

  onTextInput(e) {
    const qi = Number(e.currentTarget.dataset.qi)
    if (isNaN(qi)) return
    this.setData({
      ['questions[' + qi + '].textValue']: e.detail.value
    })
  },

  findMissingQuestion() {
    const questions = this.data.questions || []
    for (let i = 0; i < questions.length; i += 1) {
      const q = questions[i]
      if (!q.required) continue
      if (q.questionType === 'single') {
        if (!q.selectedKey) return i
      } else if (q.questionType === 'multiple') {
        const answered = (q.options || []).some((item) => item.checked)
        if (!answered) return i
      } else if (!String(q.textValue || '').trim()) {
        return i
      }
    }
    return -1
  },

  collectAnswers() {
    return (this.data.questions || []).map((q) => {
      if (q.questionType === 'single') {
        return {
          questionId: q.id,
          selectedKeys: q.selectedKey ? [q.selectedKey] : []
        }
      }
      if (q.questionType === 'multiple') {
        return {
          questionId: q.id,
          selectedKeys: (q.options || []).filter((item) => item.checked).map((item) => item.key)
        }
      }
      return {
        questionId: q.id,
        text: String(q.textValue || '').trim()
      }
    })
  },

  submitSurvey() {
    if (this.data.submitting || !this.data.survey) return
    const survey = this.data.survey
    if (!survey.canSubmit) {
      wx.showToast({ title: this.data.readonlyTitle || '当前不可填写', icon: 'none' })
      return
    }
    const missing = this.findMissingQuestion()
    if (missing !== -1) {
      wx.showToast({ title: '请完成第 ' + (missing + 1) + ' 题', icon: 'none' })
      wx.pageScrollTo({ selector: '#question-' + missing, duration: 200, fail() {} })
      return
    }
    const answers = this.collectAnswers()
    const doSubmit = () => {
      this.setData({ submitting: true })
      api.submitSurvey(this.surveyId, { answers: answers })
        .then((data) => {
          this.setData({
            submitting: false,
            submitted: true,
            submittedAtText: data && data.submittedAt ? format.formatDateTime(data.submittedAt) : ''
          })
          wx.pageScrollTo({ scrollTop: 0, duration: 200 })
          wx.showToast({ title: '提交成功', icon: 'success' })
        })
        .catch((err) => {
          this.setData({ submitting: false })
          const message = err.message || '提交失败'
          wx.showToast({ title: message, icon: 'none' })
          if (/已提交|已停止|已结束|尚未开始|不存在|失效/.test(message)) {
            setTimeout(() => this.loadDetail(), 800)
          }
        })
    }
    if (survey.requireLogin) {
      auth.ensureLogin()
        .then(doSubmit)
        .catch((err) => wx.showToast({ title: err.message || '请先登录', icon: 'none' }))
      return
    }
    doSubmit()
  },

  goList() {
    const pages = getCurrentPages()
    const prev = pages.length > 1 ? pages[pages.length - 2] : null
    if (prev && prev.route === 'pages/survey/index') {
      wx.navigateBack({ fail() {} })
      return
    }
    wx.redirectTo({
      url: '/pages/survey/index',
      fail() {
        wx.switchTab({ url: '/pages/index/index', fail() {} })
      }
    })
  },

  onShareAppMessage() {
    const survey = this.data.survey
    return {
      title: survey ? ('邀请您填写问卷：' + survey.title) : '问卷调查',
      path: '/pages/survey/detail?id=' + (this.surveyId || '')
    }
  }
})
