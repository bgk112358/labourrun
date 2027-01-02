const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')
const tarot = require('../../utils/tarot')

const CATEGORIES = [
  { key: 'tarot', label: '塔罗牌' },
  { key: 'astrology', label: '占星术' },
  { key: 'iching', label: '周易' },
  { key: 'fortune', label: '玄武解签' },
  { key: 'dream', label: '周公解梦' }
]

function decorateRecord(item) {
  const result = item.result || {}
  let summary = ''
  let thumbs = []
  if (item.category === 'tarot') {
    summary = (result.cards || [])
      .map((card) => card.nameCn + '（' + card.orientationText + '）')
      .join(' · ')
    thumbs = (result.cards || []).map((card, index) => ({
      key: index + '-' + card.cardNo,
      image: tarot.cardImagePath(card.cardNo),
      reversed: card.orientation === 'reversed'
    }))
  } else if (item.category === 'astrology') {
    summary = result.summary || ''
  } else if (item.category === 'iching') {
    summary = result.original
      ? result.original.fullName + (result.changed ? ' → ' + result.changed.fullName : '')
      : ''
  } else if (item.category === 'fortune') {
    summary = '第' + (result.signNo || '-') + '签 · ' + (result.title || '') + '（' + (result.level || '') + '）'
  } else if (item.category === 'dream') {
    const symbols = result.symbols || []
    summary = (symbols.length ? '梦象：' + symbols.join('、') : '梦境解析') +
      (result.luckLevel ? ' · ' + result.luckLevel : '')
  }
  return Object.assign({}, item, {
    summary: summary,
    thumbs: thumbs,
    kind: result.kind || '',
    timeText: item.createdAt ? format.formatDateTime(item.createdAt) : ''
  })
}

Page({
  data: {
    categories: CATEGORIES,
    category: 'tarot',
    loading: true,
    error: '',
    list: []
  },

  onLoad(options) {
    const category = options && options.category ? options.category : 'tarot'
    this.setData({ category: CATEGORY_VALID(category) ? category : 'tarot' })
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.loadList())
  },

  onShow() {
    if (this._loaded) this.loadList()
  },

  loadList() {
    this.setData({ loading: true, error: '' })
    api.getDivinationRecords(this.data.category)
      .then((data) => {
        this._loaded = true
        this.setData({
          loading: false,
          list: (data.list || []).map(decorateRecord)
        })
      })
      .catch((err) => {
        this._loaded = true
        this.setData({
          loading: false,
          error: (err && err.message) || '加载失败'
        })
      })
  },

  retryLoad() {
    this.loadList()
  },

  switchCategory(e) {
    const category = e.currentTarget.dataset.category
    if (!category || category === this.data.category) return
    this.setData({ category: category })
    this.loadList()
  },

  openRecord(e) {
    const id = e.currentTarget.dataset.id
    const category = e.currentTarget.dataset.category
    if (!id) return
    let url = ''
    if (category === 'tarot') url = '/pages/divination/tarot?recordId=' + id
    else if (category === 'astrology') {
      const item = (this.data.list || []).find((row) => row.id === id)
      if (item && item.kind === 'synastry') url = '/pages/divination/synastry?recordId=' + id
      else url = '/pages/divination/astrology?recordId=' + id
    }
    else if (category === 'fortune') url = '/pages/divination/fortune?recordId=' + id
    else if (category === 'dream') url = '/pages/divination/dream?recordId=' + id
    else url = '/pages/divination/iching?recordId=' + id
    wx.navigateTo({ url: url })
  },

  deleteRecord(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    wx.showModal({
      title: '删除记录',
      content: '确认删除这条记录吗？',
      confirmText: '删除',
      confirmColor: '#E93B33',
      success: (res) => {
        if (!res.confirm) return
        api.deleteDivinationRecord(id)
          .then(() => {
            wx.showToast({ title: '已删除', icon: 'success' })
            this.loadList()
          })
          .catch((err) => {
            wx.showToast({ title: (err && err.message) || '删除失败', icon: 'none' })
          })
      }
    })
  },

  onShareAppMessage() {
    return {
      title: '算什么 · 我的记录',
      path: '/pages/divination/index'
    }
  }
})

function CATEGORY_VALID(value) {
  return value === 'tarot' || value === 'astrology' || value === 'iching' ||
    value === 'fortune' || value === 'dream'
}
