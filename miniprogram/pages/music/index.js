const { SOUNDS, MAP } = require('../../utils/music-sounds')
const player = require('../../utils/music-engine')

const STORE_KEY = 'music_audio_settings_v1'
const TIMER_OPTIONS = [15, 30, 45, 60, 90, 120]
const TRACK_OPTIONS = [5, 10, 20, 30]

function progressStyle(pct) {
  return 'width: ' + Math.max(0, Math.min(100, pct)).toFixed(1) + '%;'
}

function fmtTime(ms) {
  if (ms < 0) ms = 0
  const total = Math.floor(ms / 1000)
  const h = Math.floor(total / 3600)
  const m = Math.floor((total % 3600) / 60)
  const s = total % 60
  const mm = m < 10 ? '0' + m : '' + m
  const ss = s < 10 ? '0' + s : '' + s
  return h > 0 ? h + ':' + mm + ':' + ss : mm + ':' + ss
}

Page({
  data: {
    sounds: [],
    playlist: [],
    playlistSounds: [],
    currentId: SOUNDS[0].id,
    currentIndex: -1,
    playing: false,
    stopping: false,
    volume: 70,
    mode: 'single', // single | order | shuffle
    trackMinutes: 10,
    timerMinutes: 0,
    timerLeft: '',
    trackLeft: '',
    progress: 0,
    progressStyle: 'width: 0%;',
    sheet: '', // '' | 'timer' | 'list'
    timerOptions: TIMER_OPTIONS,
    trackOptions: TRACK_OPTIONS,
    heroIcon: SOUNDS[0].icon,
    heroName: SOUNDS[0].name,
    heroDesc: SOUNDS[0].desc,
    heroBg: SOUNDS[0].bg,
    accent: SOUNDS[0].c1,
    subText: '选一个声音开始'
  },

  onLoad: function () {
    const saved = wx.getStorageSync(STORE_KEY) || {}
    const playlist = (saved.playlist || []).filter(function (id) {
      return !!MAP[id]
    })
    const volume = typeof saved.volume === 'number' ? saved.volume : 70
    const mode = (saved.mode === 'order' || saved.mode === 'shuffle') && playlist.length ? saved.mode : 'single'
    const trackMinutes = TRACK_OPTIONS.indexOf(saved.trackMinutes) >= 0 ? saved.trackMinutes : 10
    const currentId = saved.currentId && MAP[saved.currentId] ? saved.currentId : playlist[0] || SOUNDS[0].id

    player.setVolume(volume / 100)
    this.setData({
      playlist: playlist,
      mode: mode,
      trackMinutes: trackMinutes,
      volume: volume,
      currentId: currentId,
      currentIndex: playlist.indexOf(currentId)
    })
    this._syncPlaylist()
    this._renderHero()

    if (!player.isSupported()) {
      wx.showToast({
        title: '微信版本过低，不支持音频合成',
        icon: 'none',
        duration: 3000
      })
    }
  },

  onUnload: function () {
    this._stopTicker()
    player.stop(0.4)
    this._save()
  },

  onHide: function () {
    this._save()
  },

  /* ---------------- 内部方法 ---------------- */

  _buildSounds: function (playlist) {
    return SOUNDS.map(function (s) {
      return Object.assign({}, s, { added: playlist.indexOf(s.id) >= 0 })
    })
  },

  _syncPlaylist: function () {
    const playlist = this.data.playlist
    const list = []
    for (let i = 0; i < playlist.length; i++) {
      if (MAP[playlist[i]]) list.push(MAP[playlist[i]])
    }
    this.setData({
      playlistSounds: list,
      sounds: this._buildSounds(playlist),
      currentIndex: playlist.indexOf(this.data.currentId)
    })
  },

  _renderHero: function () {
    const d = this.data
    const cur = MAP[d.currentId] || SOUNDS[0]
    let sub = ''
    if (d.stopping) {
      sub = '定时已到，正在淡出…'
    } else if (d.playing) {
      if (d.mode !== 'single' && d.playlist.length) {
        const pos = d.currentIndex >= 0 ? d.currentIndex + 1 : 1
        sub = '列表播放 · 第 ' + pos + '/' + d.playlist.length + ' 首' + (d.trackLeft ? ' · 剩 ' + d.trackLeft : '')
      } else {
        sub = '单曲循环播放中'
      }
    } else {
      sub = d.currentId ? '已暂停' : '未播放'
    }
    this.setData({
      heroIcon: cur.icon,
      heroName: cur.name,
      heroDesc: cur.desc,
      heroBg: cur.bg,
      accent: cur.c1,
      subText: sub
    })
  },

  _playId: function (id, index) {
    if (!player.isSupported()) {
      wx.showToast({ title: '当前微信不支持音频合成', icon: 'none' })
      return
    }
    const patch = {
      currentId: id,
      playing: true,
      stopping: false,
      currentIndex: typeof index === 'number' ? index : this.data.playlist.indexOf(id)
    }
    this.setData(patch)
    player.play(id, 1.2)
    this._resetTrackTimer()
    this._startTicker()
    this._save()
    this._renderHero()
  },

  _resetTrackTimer: function () {
    const d = this.data
    if (d.mode !== 'single' && d.playlist.length) {
      this._trackEndAt = Date.now() + d.trackMinutes * 60000
      this.setData({ trackLeft: fmtTime(d.trackMinutes * 60000) })
    } else {
      this._trackEndAt = 0
      this.setData({ trackLeft: '' })
    }
  },

  _startTicker: function () {
    if (this._ticker) return
    const self = this
    this._ticker = setInterval(function () {
      self._onTick()
    }, 1000)
  },

  _stopTicker: function () {
    if (this._ticker) {
      clearInterval(this._ticker)
      this._ticker = null
    }
  },

  _onTick: function () {
    const now = Date.now()
    const patch = {}
    const d = this.data

    // 列表播放：每首到点自动切下一首（定时淡出期间不再切换）
    if (d.playing && !d.stopping && d.mode !== 'single' && d.playlist.length && this._trackEndAt) {
      const left = this._trackEndAt - now
      if (left <= 0) {
        this._go(1, true)
        return
      }
      patch.trackLeft = fmtTime(left)
      patch.progress = Math.max(0, Math.min(100, (left / (d.trackMinutes * 60000)) * 100))
      patch.progressStyle = progressStyle(patch.progress)
    }

    // 定时关闭
    if (this._timerEndAt) {
      const left = this._timerEndAt - now
      if (left <= 8000 && d.playing && !d.stopping) {
        patch.stopping = true
        player.stop(8) // 最后 8 秒缓缓淡出
      }
      if (left <= 0) {
        this._timerEndAt = 0
        player.stop(0.4)
        patch.playing = false
        patch.stopping = false
        patch.timerMinutes = 0
        patch.timerLeft = ''
        patch.progress = 0
        patch.progressStyle = progressStyle(0)
        this._stopTicker()
      } else {
        patch.timerLeft = fmtTime(left)
        patch.progress = Math.max(0, Math.min(100, (left / this._timerTotal) * 100))
        patch.progressStyle = progressStyle(patch.progress)
      }
    }

    if (Object.keys(patch).length) {
      this.setData(patch)
      this._renderHero()
    }

    if (!this.data.playing && !this._timerEndAt) this._stopTicker()
  },

  // dir: 1 下一首 / -1 上一首；auto: 是否自动触发
  _go: function (dir, auto) {
    const d = this.data
    if (d.mode !== 'single' && d.playlist.length) {
      let idx = d.currentIndex
      if (d.mode === 'shuffle' && d.playlist.length > 1) {
        let n = idx
        let guard = 0
        while (n === idx && guard < 20) {
          n = Math.floor(Math.random() * d.playlist.length)
          guard++
        }
        idx = n
      } else {
        idx = idx + dir
        if (idx >= d.playlist.length) idx = 0
        if (idx < 0) idx = d.playlist.length - 1
      }
      this._playId(d.playlist[idx], idx)
      return
    }

    // 单曲模式：在全部声音里上下切换
    let i = 0
    for (let k = 0; k < SOUNDS.length; k++) {
      if (SOUNDS[k].id === d.currentId) i = k
    }
    i = i + dir
    if (i >= SOUNDS.length) i = 0
    if (i < 0) i = SOUNDS.length - 1
    this._playId(SOUNDS[i].id, d.playlist.indexOf(SOUNDS[i].id))
  },

  _save: function () {
    wx.setStorageSync(STORE_KEY, {
      volume: this.data.volume,
      mode: this.data.mode,
      trackMinutes: this.data.trackMinutes,
      playlist: this.data.playlist,
      currentId: this.data.currentId
    })
  },

  /* ---------------- 交互 ---------------- */

  onToggle: function () {
    if (this.data.playing) {
      player.stop(0.5)
      this.setData({ playing: false, stopping: false })
      this._renderHero()
    } else {
      this._playId(this.data.currentId || SOUNDS[0].id, this.data.currentIndex)
    }
  },

  onTapSound: function (e) {
    const id = e.currentTarget.dataset.id
    if (id === this.data.currentId && this.data.playing) {
      this.onToggle()
      return
    }
    this._playId(id, this.data.playlist.indexOf(id))
  },

  onPrev: function () {
    if (this.data.playing) {
      this._go(-1)
    } else {
      this._goSilent(-1)
    }
  },

  onNext: function () {
    if (this.data.playing) {
      this._go(1)
    } else {
      this._goSilent(1)
    }
  },

  // 暂停状态下只切换选中项，不发声
  _goSilent: function (dir) {
    const d = this.data
    let nextId = d.currentId
    let idx = d.currentIndex
    if (d.mode !== 'single' && d.playlist.length) {
      idx = d.currentIndex + dir
      if (idx >= d.playlist.length) idx = 0
      if (idx < 0) idx = d.playlist.length - 1
      nextId = d.playlist[idx]
    } else {
      let i = 0
      for (let k = 0; k < SOUNDS.length; k++) {
        if (SOUNDS[k].id === d.currentId) i = k
      }
      i = i + dir
      if (i >= SOUNDS.length) i = 0
      if (i < 0) i = SOUNDS.length - 1
      nextId = SOUNDS[i].id
      idx = d.playlist.indexOf(nextId)
    }
    this.setData({ currentId: nextId, currentIndex: idx })
    this._save()
    this._renderHero()
  },

  onVolume: function (e) {
    const v = e.detail.value
    this.setData({ volume: v })
    player.setVolume(v / 100)
    this._save()
  },

  onToggleAdd: function (e) {
    const id = e.currentTarget.dataset.id
    const list = this.data.playlist.slice()
    const i = list.indexOf(id)
    if (i >= 0) {
      list.splice(i, 1)
      wx.showToast({ title: '已从列表移除', icon: 'none', duration: 1200 })
    } else {
      list.push(id)
      wx.showToast({ title: '已加入列表', icon: 'none', duration: 1200 })
    }
    this.setData({ playlist: list })
    this._syncPlaylist()
    if (!list.length && this.data.mode !== 'single') {
      this.setData({ mode: 'single' })
    }
    this._save()
  },

  openTimer: function () {
    this.setData({ sheet: 'timer' })
  },

  openList: function () {
    this.setData({ sheet: 'list' })
  },

  closeSheet: function () {
    this.setData({ sheet: '' })
  },

  noop: function () {},

  onPickTimer: function (e) {
    const min = Number(e.currentTarget.dataset.min)
    if (!min) {
      this._timerEndAt = 0
      this.setData({ timerMinutes: 0, timerLeft: '', stopping: false, progress: 0, progressStyle: progressStyle(0) })
      wx.showToast({ title: '已取消定时', icon: 'none', duration: 1200 })
      return
    }
    this._timerEndAt = Date.now() + min * 60000
    this._timerTotal = min * 60000
    this.setData({
      timerMinutes: min,
      timerLeft: fmtTime(min * 60000),
      stopping: false,
      progress: 100,
      progressStyle: progressStyle(100)
    })
    this._startTicker()
    this._save()
    wx.showToast({ title: min + ' 分钟后自动停止', icon: 'none', duration: 1600 })
    this.closeSheet()
  },

  onPickMode: function (e) {
    const mode = e.currentTarget.dataset.mode
    if (mode !== 'single' && !this.data.playlist.length) {
      wx.showToast({ title: '列表是空的，先点 + 添加声音', icon: 'none', duration: 1800 })
      return
    }
    this.setData({ mode: mode })
    this._resetTrackTimer()
    this._save()
    if (mode !== 'single' && this.data.playing && this.data.playlist.indexOf(this.data.currentId) < 0) {
      this._playId(this.data.playlist[0], 0)
    }
    this._renderHero()
  },

  onPickTrack: function (e) {
    const min = Number(e.currentTarget.dataset.min)
    this.setData({ trackMinutes: min })
    this._resetTrackTimer()
    this._save()
  },

  onPlayAt: function (e) {
    const idx = Number(e.currentTarget.dataset.index)
    const id = this.data.playlist[idx]
    if (!id) return
    this._playId(id, idx)
  },

  onRemoveAt: function (e) {
    const idx = Number(e.currentTarget.dataset.index)
    const list = this.data.playlist.slice()
    list.splice(idx, 1)
    this.setData({ playlist: list })
    this._syncPlaylist()
    if (!list.length && this.data.mode !== 'single') this.setData({ mode: 'single' })
    this._save()
  },

  onClearPlaylist: function () {
    const self = this
    wx.showModal({
      title: '清空列表',
      content: '确定要清空播放列表吗？',
      success: function (res) {
        if (!res.confirm) return
        self.setData({ playlist: [], mode: 'single', currentIndex: -1 })
        self._syncPlaylist()
        self._resetTrackTimer()
        self._save()
      }
    })
  }
})
