const api = require('../../utils/api')
const auth = require('../../utils/auth')

const MODULES = [
  { key: 'tarot', name: '塔罗牌', icon: '🃏', desc: '真实牌面 · 洗牌翻开，解读当下提醒', url: '/pages/divination/tarot' },
  { key: 'astrology', name: '占星术', icon: '🪐', desc: '出生星盘 · 双人合盘解读', url: '/pages/divination/astrology' },
  { key: 'zodiac', name: '星座', icon: '✨', desc: '十二星座性格与关系解读', url: '/pages/divination/zodiac' },
  { key: 'iching', name: '周易', icon: '☯️', desc: '铜钱起卦与六十四卦', url: '/pages/divination/iching' },
  { key: 'fortune', name: '玄武解签', icon: '🎋', desc: '静心摇签 · 三十六签详解', url: '/pages/divination/fortune' },
  { key: 'dream', name: '周公解梦', icon: '🌙', desc: '输入梦境 · 传统与心理双视角', url: '/pages/divination/dream' }
]

Page({
  data: {
    modules: MODULES,
    cultureList: [],
    expandedCultureId: ''
  },

  onLoad() {
    auth.ensureLogin().catch(() => {})
    api.getDivinationCulture()
      .then((data) => {
        this.setData({ cultureList: data.list || [] })
      })
      .catch(() => {})
  },

  toggleCulture(e) {
    const id = e.currentTarget.dataset.id
    if (!id) return
    this.setData({
      expandedCultureId: this.data.expandedCultureId === id ? '' : id
    })
  },

  openModule(e) {
    const url = e.currentTarget.dataset.url
    if (!url) return
    wx.navigateTo({ url: url })
  },

  openRecords() {
    wx.navigateTo({ url: '/pages/divination/records' })
  },

  onShareAppMessage() {
    return {
      title: '算什么 · 东西方文化趣味探索',
      path: '/pages/divination/index'
    }
  }
})
