const api = require('../../utils/api')

const LEVEL_NAMES = {
  A1: 'A1 入门',
  A2: 'A2 基础',
  B1: 'B1 中级',
  B2: 'B2 中高级',
  C1: 'C1 高级',
  C2: 'C2 精通'
}

Page({
  data: {
    level: 'A1',
    levelName: 'A1 入门',
    currentType: 'cloze',
    tabs: [
      { key: 'cloze', label: '完形填空' },
      { key: 'reading', label: '阅读理解' }
    ],
    loading: true,
    error: '',
    list: []
  },

  onLoad(options) {
    const level = options && LEVEL_NAMES[options.level] ? options.level : 'A1'
    this.setData({ level: level, levelName: LEVEL_NAMES[level] })
    this.loadList()
  },

  loadList() {
    this.setData({ loading: true, error: '' })
    api.getEnglishPassages(this.data.level, this.data.currentType)
      .then((data) => {
        this.setData({ loading: false, list: data.list || [] })
      })
      .catch((err) => {
        this.setData({
          loading: false,
          error: (err && err.message) || '加载失败'
        })
      })
  },

  switchType(e) {
    const type = e.currentTarget.dataset.type
    if (!type || type === this.data.currentType) return
    this.setData({ currentType: type })
    this.loadList()
  },

  retryLoad() {
    this.loadList()
  },

  openDetail(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    wx.navigateTo({ url: '/pages/english/detail?id=' + id })
  },

  onShareAppMessage() {
    return {
      title: '单向历 · ' + this.data.levelName,
      path: '/pages/english/index'
    }
  }
})
