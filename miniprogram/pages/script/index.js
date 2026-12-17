const api = require('../../utils/api')
const auth = require('../../utils/auth')
const scriptUtil = require('../../utils/script')

const DIFFICULTY_OPTIONS = [
  { value: '', label: '全部难度' },
  { value: 'easy', label: '简单' },
  { value: 'medium', label: '中等' },
  { value: 'hard', label: '困难' }
]

const PLAYER_OPTIONS = [
  { value: '', label: '全部人数' },
  { value: '4', label: '4人本' },
  { value: '6', label: '6人本' },
  { value: '8', label: '8人本' }
]

Page({
  data: {
    activeTab: 'multi',
    keyword: '',
    difficulty: '',
    players: '',
    difficultyOptions: DIFFICULTY_OPTIONS,
    playerOptions: PLAYER_OPTIONS,
    scripts: [],
    loading: true,
    loadingMore: false,
    hasMore: true,
    page: 1,
    pageSize: 10,
    roomCodeInput: '',
    error: ''
  },

  onLoad() {
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.loadScripts(true))
  },

  onShow() {
    if (typeof this.getTabBar === 'function' && this.getTabBar()) {
      this.getTabBar().setData({ selected: 1 })
    }
  },

  switchTab(e) {
    const tab = e.currentTarget.dataset.tab
    if (!tab || tab === this.data.activeTab) return
    if (tab !== 'multi' && tab !== 'solo') return
    this.setData({
      activeTab: tab,
      keyword: '',
      difficulty: '',
      players: '',
      scripts: [],
      page: 1,
      hasMore: true,
      error: ''
    })
    this.loadScripts(true)
  },

  loadScripts(reset) {
    if (!reset && this.data.loadingMore) return
    const tab = this.data.activeTab
    const page = reset ? 1 : this.data.page
    if (reset) {
      this.setData({ loading: true, page: 1, error: '' })
    } else {
      this.setData({ loadingMore: true })
    }
    const params = {
      gameMode: tab,
      keyword: this.data.keyword.trim(),
      difficulty: this.data.difficulty,
      page: page,
      pageSize: this.data.pageSize
    }
    if (tab === 'multi') params.players = this.data.players
    api.getScripts(params)
      .then((data) => {
        if (this.data.activeTab !== tab) return
        const list = (data.list || []).map(scriptUtil.decorateScript)
        const merged = reset ? list : this.data.scripts.concat(list)
        const hasMore = data.hasMore !== undefined
          ? data.hasMore
          : merged.length < (data.total || 0)
        this.setData({
          scripts: merged,
          loading: false,
          loadingMore: false,
          hasMore: hasMore,
          page: page,
          error: ''
        })
      })
      .catch((err) => {
        if (this.data.activeTab !== tab) return
        this.setData({
          loading: false,
          loadingMore: false,
          error: err.message || '加载失败'
        })
        wx.showToast({ title: err.message || '加载失败', icon: 'none' })
      })
  },

  retryLoad() {
    this.loadScripts(true)
  },

  onKeywordInput(e) {
    this.setData({ keyword: e.detail.value })
  },

  onSearch() {
    this.loadScripts(true)
  },

  clearSearch() {
    this.setData({ keyword: '' })
    this.loadScripts(true)
  },

  selectDifficulty(e) {
    const value = e.currentTarget.dataset.value || ''
    if (value === this.data.difficulty) return
    this.setData({ difficulty: value })
    this.loadScripts(true)
  },

  selectPlayers(e) {
    const value = e.currentTarget.dataset.value || ''
    if (value === this.data.players) return
    this.setData({ players: value })
    this.loadScripts(true)
  },

  onRoomCodeInput(e) {
    this.setData({ roomCodeInput: e.detail.value })
  },

  joinByCode() {
    const code = String(this.data.roomCodeInput || '').trim().toUpperCase()
    if (!code) {
      wx.showToast({ title: '请输入房间码', icon: 'none' })
      return
    }
    wx.navigateTo({ url: '/pages/script/join?code=' + encodeURIComponent(code) })
  },

  goDetail(e) {
    const id = e.currentTarget.dataset.id
    const item = (this.data.scripts || []).find((row) => row.id === id)
    const isSolo = item ? item.gameMode === 'solo' : this.data.activeTab === 'solo'
    const base = isSolo ? '/pages/script/solo-detail?id=' : '/pages/script/detail?id='
    wx.navigateTo({ url: base + id })
  },

  goPublicRooms() {
    wx.navigateTo({ url: '/pages/script/public-rooms' })
  },

  goMyRooms() {
    wx.navigateTo({ url: '/pages/script/rooms' })
  },

  onPullDownRefresh() {
    this.loadScripts(true)
    setTimeout(() => wx.stopPullDownRefresh(), 600)
  },

  onReachBottom() {
    if (!this.data.hasMore || this.data.loading || this.data.loadingMore) return
    this.setData({ page: this.data.page + 1 })
    this.loadScripts(false)
  },

  onShareAppMessage() {
    return {
      title: '剧本杀 · 和好友一起入戏',
      path: '/pages/script/index'
    }
  }
})
