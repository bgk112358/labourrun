const api = require('../../utils/api')

const LETTERS = ['A', 'B', 'C', 'D']

function buildParagraphs(content, hints) {
  const paragraphs = []
  const blankLoc = {}
  const lines = String(content || '').split(/\n+/)
  lines.forEach((line, pi) => {
    if (!line.trim()) return
    const segments = []
    const parts = line.split(/(\[\[\d+\]\])/g)
    parts.forEach((part) => {
      const match = part.match(/^\[\[(\d+)\]\]$/)
      if (match) {
        const blankNo = Number(match[1])
        blankLoc[blankNo] = { p: paragraphs.length, s: segments.length }
        segments.push({
          type: 'blank',
          text: '(' + blankNo + ')',
          blankNo: blankNo,
          answered: false,
          hint: null
        })
        return
      }
      const pieces = part.split(/([A-Za-z][A-Za-z'-]*)/g)
      pieces.forEach((piece) => {
        if (!piece) return
        if (/^[A-Za-z][A-Za-z'-]*$/.test(piece)) {
          const lower = piece.toLowerCase()
          segments.push({
            type: 'word',
            text: piece,
            hint: (hints && hints[lower]) || null,
            blankNo: 0,
            answered: false
          })
        } else {
          segments.push({
            type: 'text',
            text: piece,
            hint: null,
            blankNo: 0,
            answered: false
          })
        }
      })
    })
    if (segments.length) {
      paragraphs.push(segments)
    }
  })
  return { paragraphs, blankLoc }
}

Page({
  data: {
    loading: true,
    error: '',
    passage: null,
    paragraphs: [],
    questions: [],
    revealed: false,
    sheetMode: '',
    answeredCount: 0,
    vocabVisible: false,
    vocabWord: '',
    vocabLevel: '',
    vocabPos: '',
    vocabDef: ''
  },

  onLoad(options) {
    this.passageId = options && options.id ? String(options.id) : ''
    this._blankLoc = {}
    if (!this.passageId) {
      this.setData({ loading: false, error: '文章不存在' })
      return
    }
    this.loadDetail()
  },

  loadDetail() {
    this.setData({ loading: true, error: '' })
    api.getEnglishPassage(this.passageId)
      .then((data) => {
        const built = buildParagraphs(data.content, data.vocabHints || {})
        this._blankLoc = built.blankLoc
        const questions = (data.questions || []).map((item) => {
          const options = (item.options || []).map((text, idx) => ({
            letter: LETTERS[idx] || 'A',
            text: text
          }))
          const correct = options.find((opt) => opt.letter === item.answer)
          return Object.assign({}, item, {
            options: options,
            selected: '',
            answerText: correct ? correct.text : ''
          })
        })
        this.setData({
          loading: false,
          error: '',
          passage: data,
          paragraphs: built.paragraphs,
          questions: questions,
          revealed: false,
          sheetMode: '',
          answeredCount: 0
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
    this.loadDetail()
  },

  onSegmentTap(e) {
    const pi = Number(e.currentTarget.dataset.pi)
    const si = Number(e.currentTarget.dataset.si)
    const paragraph = this.data.paragraphs[pi]
    const segment = paragraph && paragraph[si]
    if (!segment) return
    if (segment.hint) {
      this.setData({
        vocabVisible: true,
        vocabWord: segment.hint.word || segment.text,
        vocabLevel: segment.hint.level || '',
        vocabPos: segment.hint.pos || '',
        vocabDef: segment.hint.definition || ''
      })
      return
    }
    if (segment.type === 'blank' && segment.blankNo) {
      wx.pageScrollTo({
        selector: '#q-' + segment.blankNo,
        duration: 250,
        fail() {}
      })
    }
  },

  closeVocab() {
    this.setData({ vocabVisible: false })
  },

  noop() {},

  chooseOption(e) {
    const qi = Number(e.currentTarget.dataset.qi)
    const letter = e.currentTarget.dataset.letter
    const question = this.data.questions[qi]
    if (!question || !letter) return
    const updates = {}
    updates['questions[' + qi + '].selected'] = letter
    if (this.data.passage && this.data.passage.questionType === 'cloze') {
      const loc = this._blankLoc[question.seq]
      if (loc) {
        updates['paragraphs[' + loc.p + '][' + loc.s + '].text'] = '(' + question.seq + ') ' + letter
        updates['paragraphs[' + loc.p + '][' + loc.s + '].answered'] = true
      }
    }
    const answeredCount = this.data.questions.filter((item, idx) => {
      return idx === qi ? true : Boolean(item.selected)
    }).length
    updates.answeredCount = answeredCount
    this.setData(updates)
  },

  toggleSheet(e) {
    const mode = e.currentTarget.dataset.mode
    if (!mode) return
    if (this.data.sheetMode === mode) {
      this.setData({ sheetMode: '' })
      return
    }
    const updates = { sheetMode: mode }
    if (mode === 'answers') updates.revealed = true
    this.setData(updates)
  },

  closeSheet() {
    this.setData({ sheetMode: '' })
  },

  onShareAppMessage() {
    const passage = this.data.passage
    return {
      title: passage ? passage.title + ' · 单向历' : '单向历',
      path: '/pages/english/index'
    }
  }
})
