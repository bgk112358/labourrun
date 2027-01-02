const api = require('../../utils/api')

const SYMBOLS = {
  aries: '♈',
  taurus: '♉',
  gemini: '♊',
  cancer: '♋',
  leo: '♌',
  virgo: '♍',
  libra: '♎',
  scorpio: '♏',
  sagittarius: '♐',
  capricorn: '♑',
  aquarius: '♒',
  pisces: '♓'
}

Page({
  data: {
    loading: true,
    error: '',
    signs: [],
    selected: null
  },

  onLoad() {
    this.loadSigns()
  },

  loadSigns() {
    this.setData({ loading: true, error: '' })
    api.getDivinationSigns()
      .then((data) => {
        const signs = (data.list || []).map((item) => Object.assign({}, item, {
          symbol: SYMBOLS[item.code] || '✦'
        }))
        this.setData({
          loading: false,
          signs: signs,
          selected: signs.length ? signs[0] : null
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
    this.loadSigns()
  },

  selectSign(e) {
    const code = e.currentTarget.dataset.code
    const item = (this.data.signs || []).find((row) => row.code === code)
    if (item) this.setData({ selected: item })
  },

  onShareAppMessage() {
    const selected = this.data.selected
    return {
      title: selected ? '十二星座 · ' + selected.nameCn : '十二星座解读',
      path: '/pages/divination/zodiac'
    }
  }
})
