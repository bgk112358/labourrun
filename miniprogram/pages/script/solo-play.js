const api = require('../../utils/api')
const auth = require('../../utils/auth')
const scriptUtil = require('../../utils/script')

Page({
  data: {
    id: '',
    loading: true,
    error: '',
    script: null,
    questions: [],
    currentIndex: 0,
    currentQuestion: null,
    answeredCount: 0,
    totalCount: 0,
    progressPercent: 0,
    submitting: false,
    result: null,
    resultItems: [],
    caseSheetVisible: false
  },

  onLoad(options) {
    this._loaded = false
    this._answers = {}
    this._questionsRaw = []
    this._draftKey = ''
    const id = (options && options.id) || ''
    this.setData({ id: id })
    if (!id) {
      this.setData({ loading: false, error: '剧本不存在或已下架' })
      return
    }
    auth.ensureLogin()
      .then(() => this.load())
      .catch((err) => {
        this.setData({ loading: false, error: (err && err.message) || '登录失败' })
      })
  },

  normalizeQuestions(rawQuestions) {
    return (rawQuestions || []).map((question, index) => {
      let options = Array.isArray(question.options)
        ? question.options
          .filter((item) => item && item.key !== undefined && item.key !== null)
          .map((item) => ({
            key: String(item.key),
            text: item.text !== undefined && item.text !== null ? String(item.text) : String(item.key)
          }))
        : []
      if (question.questionType === 'judge' && !options.length) {
        options = [
          { key: 'true', text: '正确' },
          { key: 'false', text: '错误' }
        ]
      }
      return {
        id: String(question.id),
        index: index,
        number: index + 1,
        questionType: question.questionType,
        typeText: scriptUtil.QUESTION_TYPE_TEXT[question.questionType] || '题目',
        prompt: question.prompt || '',
        score: Number(question.score) || 0,
        options: options,
        answerHint: question.questionType === 'multiple'
          ? '多选题，可选择多个选项'
          : (question.questionType === 'judge' ? '判断题，请选择正确或错误' : '单选题，请选择一个选项')
      }
    })
  },

  answerToKeys(questionType, value) {
    if (value === undefined || value === null) return []
    if (Array.isArray(value)) return value.map((item) => String(item))
    const text = String(value)
    return text ? [text] : []
  },

  normalizeSavedAnswer(raw, saved) {
    if (saved === undefined || saved === null) return null
    const validKeys = raw.options.map((item) => item.key)
    if (raw.questionType === 'multiple') {
      if (!Array.isArray(saved)) return null
      const list = []
      saved.forEach((item) => {
        const key = String(item)
        if (validKeys.indexOf(key) > -1 && list.indexOf(key) < 0) list.push(key)
      })
      return list.length ? list : null
    }
    let key
    if (typeof saved === 'boolean') key = saved ? 'true' : 'false'
    else key = String(saved)
    if (raw.questionType === 'judge') {
      if (key !== 'true' && key !== 'false') return null
      return key
    }
    return validKeys.indexOf(key) > -1 ? key : null
  },

  buildQuestions() {
    return (this._questionsRaw || []).map((raw) => {
      const keys = this.answerToKeys(raw.questionType, this._answers[raw.id])
      const options = raw.options.map((option) => ({
        key: option.key,
        text: option.text,
        selected: keys.indexOf(option.key) > -1
      }))
      return {
        id: raw.id,
        index: raw.index,
        number: raw.number,
        questionType: raw.questionType,
        typeText: raw.typeText,
        prompt: raw.prompt,
        score: raw.score,
        answerHint: raw.answerHint,
        options: options,
        answered: keys.length > 0
      }
    })
  },

  load() {
    if (!this.data.id) return
    this.setData({ loading: true, error: '' })
    api.getScriptDetail(this.data.id)
      .then((data) => {
        if (!data || data.gameMode !== 'solo') {
          wx.redirectTo({
            url: '/pages/script/detail?id=' + this.data.id,
            fail: () => {
              this.setData({ loading: false, error: '该剧本不是单人推理' })
            }
          })
          return
        }
        const user = auth.getUser() || {}
        this._draftKey = 'solo_draft_' + (user.id ? user.id + '_' : '') + this.data.id
        this._questionsRaw = this.normalizeQuestions(data.questions || [])
        if (!this._questionsRaw.length) {
          this.setData({ loading: false, error: '该剧本暂无题目' })
          return
        }
        this._answers = {}
        let restoreIndex = 0
        try {
          const draft = wx.getStorageSync(this._draftKey)
          if (draft && typeof draft === 'object' && draft.answers && typeof draft.answers === 'object') {
            this._questionsRaw.forEach((raw) => {
              const normalized = this.normalizeSavedAnswer(raw, draft.answers[raw.id])
              if (normalized !== null) this._answers[raw.id] = normalized
            })
            if (typeof draft.currentIndex === 'number' &&
              draft.currentIndex >= 0 && draft.currentIndex < this._questionsRaw.length) {
              restoreIndex = Math.floor(draft.currentIndex)
            }
          }
        } catch (e) {
          this._answers = {}
          restoreIndex = 0
        }
        this._loaded = true
        const questions = this.buildQuestions()
        this.setData({
          loading: false,
          error: '',
          script: scriptUtil.decorateSoloDetail(data),
          questions: questions,
          currentIndex: restoreIndex,
          currentQuestion: questions[restoreIndex] || null,
          totalCount: questions.length,
          answeredCount: questions.filter((item) => item.answered).length,
          progressPercent: questions.length
            ? Math.round(questions.filter((item) => item.answered).length / questions.length * 100)
            : 0
        })
      })
      .catch((err) => {
        this.setData({
          loading: false,
          error: (err && err.message) || '加载失败'
        })
      })
  },

  retryLoad() {
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.load())
  },

  saveDraft() {
    if (!this._draftKey || this.data.result) return
    try {
      wx.setStorageSync(this._draftKey, {
        answers: this._answers,
        currentIndex: this.data.currentIndex
      })
    } catch (e) {}
  },

  clearDraft() {
    if (!this._draftKey) return
    try {
      wx.removeStorageSync(this._draftKey)
    } catch (e) {}
  },

  updateCurrent(index) {
    const questions = this.buildQuestions()
    let target = index
    if (target < 0) target = 0
    if (target >= questions.length) target = questions.length - 1
    const answeredCount = questions.filter((item) => item.answered).length
    const totalCount = questions.length
    this.setData({
      questions: questions,
      currentIndex: target,
      currentQuestion: questions[target] || null,
      answeredCount: answeredCount,
      totalCount: totalCount,
      progressPercent: totalCount ? Math.round(answeredCount / totalCount * 100) : 0
    })
    this.saveDraft()
  },

  selectOption(e) {
    if (this.data.submitting || this.data.result) return
    const questionId = e.currentTarget.dataset.questionId
    const key = e.currentTarget.dataset.key
    if (!questionId || key === undefined || key === null) return
    const raw = (this._questionsRaw || []).find((item) => item.id === questionId)
    if (!raw) return
    const validKeys = raw.options.map((item) => item.key)
    if (validKeys.indexOf(key) < 0) return
    if (raw.questionType === 'multiple') {
      const current = this.answerToKeys(raw.questionType, this._answers[questionId])
      const pos = current.indexOf(key)
      if (pos > -1) current.splice(pos, 1)
      else current.push(key)
      const ordered = raw.options.map((item) => item.key).filter((item) => current.indexOf(item) > -1)
      if (ordered.length) this._answers[questionId] = ordered
      else delete this._answers[questionId]
    } else {
      this._answers[questionId] = key
    }
    this.updateCurrent(this.data.currentIndex)
  },

  jumpQuestion(e) {
    if (this.data.result) return
    const index = Number(e.currentTarget.dataset.index)
    if (isNaN(index)) return
    this.updateCurrent(index)
    this.scrollTop()
  },

  prevQuestion() {
    if (this.data.result || this.data.currentIndex <= 0) return
    this.updateCurrent(this.data.currentIndex - 1)
    this.scrollTop()
  },

  nextQuestion() {
    if (this.data.result) return
    if (this.data.currentIndex >= this.data.totalCount - 1) {
      this.submitAnswers()
      return
    }
    this.updateCurrent(this.data.currentIndex + 1)
    this.scrollTop()
  },

  scrollTop() {
    if (typeof wx.pageScrollTo === 'function') {
      wx.pageScrollTo({ scrollTop: 0, duration: 150 })
    }
  },

  submitAnswers() {
    if (this.data.submitting || this.data.result) return
    const rawList = this._questionsRaw || []
    if (!rawList.length) return
    let firstMissing = -1
    let missingCount = 0
    rawList.forEach((raw, index) => {
      const keys = this.answerToKeys(raw.questionType, this._answers[raw.id])
      const answered = raw.questionType === 'multiple' ? keys.length > 0 : keys.length === 1
      if (!answered) {
        if (firstMissing < 0) firstMissing = index
        missingCount++
      }
    })
    if (missingCount > 0) {
      if (firstMissing !== this.data.currentIndex) {
        this.updateCurrent(firstMissing)
        this.scrollTop()
      }
      wx.showToast({
        title: '还有' + missingCount + '题未作答，已跳到第' + (firstMissing + 1) + '题',
        icon: 'none'
      })
      return
    }
    const payload = {}
    rawList.forEach((raw) => {
      const keys = this.answerToKeys(raw.questionType, this._answers[raw.id])
      const ordered = raw.options.map((item) => item.key).filter((item) => keys.indexOf(item) > -1)
      if (raw.questionType === 'multiple') {
        payload[raw.id] = ordered
      } else {
        payload[raw.id] = ordered[0] || keys[0]
      }
    })
    this.setData({ submitting: true })
    api.submitSoloScript(this.data.id, payload)
      .then((response) => {
        this.clearDraft()
        this.applyResult(response)
        this.scrollTop()
      })
      .catch((err) => {
        wx.showToast({ title: (err && err.message) || '提交失败', icon: 'none' })
      })
      .finally(() => {
        this.setData({ submitting: false })
      })
  },

  answerText(raw, keys) {
    const list = keys || []
    if (!list.length) return '未作答'
    let orderedKeys = raw.options.map((item) => item.key).filter((item) => list.indexOf(item) > -1)
    if (!orderedKeys.length) orderedKeys = list.slice()
    return orderedKeys.map((key) => {
      const option = raw.options.find((item) => item.key === key)
      if (!option) return key
      if (raw.questionType === 'judge') return option.text
      return option.key + '. ' + option.text
    }).join('；')
  },

  applyResult(response) {
    const rawList = this._questionsRaw || []
    const itemMap = {}
    ;(response.items || []).forEach((item) => {
      itemMap[String(item.questionId)] = item
    })
    const resultItems = rawList.map((raw) => {
      const item = itemMap[raw.id] || {}
      const myKeys = this.answerToKeys(raw.questionType, item.myAnswer)
      const correctKeys = this.answerToKeys(raw.questionType, item.correctAnswer)
      const options = raw.options.map((option) => {
        const isCorrectAnswer = correctKeys.indexOf(option.key) > -1
        const isSelected = myKeys.indexOf(option.key) > -1
        let state = ''
        let tag = ''
        if (isCorrectAnswer && isSelected) {
          state = 'correct'
          tag = '答对'
        } else if (isCorrectAnswer && !isSelected) {
          state = 'correct missing'
          tag = '正确答案'
        } else if (!isCorrectAnswer && isSelected) {
          state = 'wrong'
          tag = '错选'
        }
        return {
          key: option.key,
          text: option.text,
          isCorrectAnswer: isCorrectAnswer,
          isSelected: isSelected,
          state: state,
          tag: tag
        }
      })
      const correct = !!item.correct
      const gainedScore = item.gainedScore !== undefined && item.gainedScore !== null
        ? Number(item.gainedScore)
        : 0
      return {
        id: raw.id,
        number: raw.number,
        questionType: raw.questionType,
        typeText: raw.typeText,
        prompt: raw.prompt,
        score: raw.score,
        correct: correct,
        gainedScore: gainedScore,
        scoreBadge: correct ? '答对 +' + gainedScore + ' 分' : '答错 +0 分',
        myAnswerText: this.answerText(raw, myKeys),
        correctAnswerText: this.answerText(raw, correctKeys),
        explanation: item.explanation || '',
        options: options
      }
    })
    const totalScore = Number(response.totalScore) || 0
    const score = Number(response.score) || 0
    const percent = totalScore > 0 ? Math.round(score / totalScore * 100) : 0
    let comment = '线索还能再挖掘，看看解析后再来一次吧'
    if (totalScore > 0 && score >= totalScore) comment = '完美破案，所有题目全部答对！'
    else if (percent >= 60) comment = '表现出色，再核对一下关键细节吧'
    this.setData({
      result: {
        attemptId: response.attemptId || '',
        score: score,
        totalScore: totalScore,
        correctCount: Number(response.correctCount) || 0,
        questionCount: Number(response.questionCount) || rawList.length,
        truthContent: response.truthContent || '',
        scorePercent: percent,
        comment: comment
      },
      resultItems: resultItems
    })
  },

  restart() {
    this._answers = {}
    this.setData({ result: null, resultItems: [], submitting: false })
    this.updateCurrent(0)
    this.clearDraft()
    this.scrollTop()
  },

  goDetail() {
    if (typeof getCurrentPages === 'function' && getCurrentPages().length > 1) {
      wx.navigateBack({
        fail: () => {
          wx.redirectTo({ url: '/pages/script/solo-detail?id=' + this.data.id })
        }
      })
    } else {
      wx.redirectTo({ url: '/pages/script/solo-detail?id=' + this.data.id })
    }
  },

  openCaseSheet() {
    if (!this.data.script) return
    this.setData({ caseSheetVisible: true })
  },

  closeCaseSheet() {
    this.setData({ caseSheetVisible: false })
  },

  previewImages(urls, current) {
    if (!urls || !urls.length) return
    if (typeof wx.previewImage === 'function') {
      wx.previewImage({ current: current || urls[0], urls: urls })
    }
  },

  previewCaseClueImage(e) {
    const clueIndex = Number(e.currentTarget.dataset.clueIndex)
    const imageIndex = Number(e.currentTarget.dataset.imageIndex) || 0
    const script = this.data.script
    const clues = script && script.soloClues ? script.soloClues : []
    const clue = clues[clueIndex]
    const urls = clue && clue.imageUrls ? clue.imageUrls : []
    if (!urls.length) return
    const safeIndex = Math.min(Math.max(imageIndex, 0), urls.length - 1)
    this.previewImages(urls, urls[safeIndex])
  },

  stopPropagation() {},

  goIndex() {
    wx.switchTab({ url: '/pages/script/index' })
  },

  onShareAppMessage() {
    const script = this.data.script
    const payload = {
      title: script ? script.title : '单人推理',
      path: '/pages/script/solo-detail?id=' + this.data.id
    }
    if (script && script.coverUrl) payload.imageUrl = script.coverUrl
    return payload
  }
})
