const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')
const scriptUtil = require('../../utils/script')

Page({
  data: {
    id: '',
    loading: true,
    error: '',
    room: null,
    script: null,
    players: [],
    roles: [],
    roleOptions: [],
    myUserId: '',
    myCharacterId: '',
    isHost: false,
    playerCount: 0,
    roleCount: 0,
    canStart: false,
    startHint: '',
    shareTitle: '剧本杀',
    shareImageUrl: '',
    acting: false,
    elapsedText: '',
    version: null
  },

  onLoad(options) {
    this._timer = null
    this._fetching = false
    this._navigated = false
    this._roomRemaining = 0
    this._roomRemainingAt = 0
    this._roomElapsed = 0
    this._roomElapsedAt = 0
    this._expiryWarned = false
    this.setData({ id: options.id || '' })
  },

  onShow() {
    if (!this.data.id) {
      this.setData({ loading: false, error: '房间不存在' })
      return
    }
    this._navigated = false
    this.startPolling()
  },

  onHide() {
    this.stopPolling()
  },

  onUnload() {
    this.stopPolling()
  },

  startPolling() {
    this.stopPolling()
    this.fetchState(true)
    this._timer = setInterval(() => {
      this.updateElapsedText()
      this.checkExpireWarning()
      this.fetchState(false)
    }, 2000)
  },

  stopPolling() {
    if (this._timer) {
      clearInterval(this._timer)
      this._timer = null
    }
  },

  updateElapsedText() {
    const room = this.data.room
    if (!room || room.status !== 'waiting') {
      if (this.data.elapsedText) this.setData({ elapsedText: '' })
      return
    }
    const elapsed = Math.max(
      0,
      (this._roomElapsed || 0) + Math.floor((Date.now() - (this._roomElapsedAt || Date.now())) / 1000)
    )
    const text = scriptUtil.formatElapsed(elapsed)
    if (text !== this.data.elapsedText) {
      this.setData({ elapsedText: text })
    }
  },

  checkExpireWarning() {
    const room = this.data.room
    if (!room || room.status !== 'waiting' || this._expiryWarned) return
    const elapsed = Math.floor((Date.now() - (this._roomRemainingAt || Date.now())) / 1000)
    const remaining = Math.max(0, (this._roomRemaining || 0) - elapsed)
    if (remaining > 0 && remaining <= 3600) {
      this._expiryWarned = true
      wx.showModal({
        title: '房间即将关闭',
        content: '房间将在约1小时后自动关闭，请尽快开始游戏或重新创建房间。',
        showCancel: false,
        confirmText: '知道了'
      })
    }
  },

  fetchState(initial) {
    if (this._fetching || this._navigated) return
    this._fetching = true
    const version = initial ? undefined : this.data.version
    api.getScriptRoomState(this.data.id, version)
      .then((data) => {
        if (initial) this.setData({ loading: false, error: '' })
        if (!data || data.changed === false) return
        this.applyState(data)
      })
      .catch((err) => {
        if (initial) {
          this.stopPolling()
          this.setData({ loading: false, error: err.message || '加载房间失败' })
          return
        }
        if (this._navigated) return
        this._navigated = true
        this.stopPolling()
        const message = err.message || '无法继续获取房间状态'
        wx.showModal({
          title: message.indexOf('移出') > -1 ? '已被移出房间' : '房间状态已变化',
          content: message,
          showCancel: false,
          success: () => {
            wx.switchTab({ url: '/pages/script/index' })
          }
        })
      })
      .finally(() => {
        this._fetching = false
      })
  },

  applyState(data) {
    const room = data.room
    if (!room) return
    if (room.status === 'playing' || room.status === 'finished') {
      this._navigated = true
      this.stopPolling()
      wx.redirectTo({
        url: '/pages/script/game?id=' + room.id,
        fail: () => {
          this._navigated = false
        }
      })
      return
    }
    if (room.status === 'dissolved') {
      if (!this._navigated) {
        this._navigated = true
        this.stopPolling()
        wx.showModal({
          title: '提示',
          content: '房间已解散',
          showCancel: false,
          success: () => {
            wx.switchTab({ url: '/pages/script/index' })
          }
        })
      }
      return
    }

    const script = data.script || {}
    const rawPlayers = data.players || []
    const me = rawPlayers.find((item) => item.isSelf)
    const currentUser = auth.getUser() || {}
    const myUserId = me ? me.userId : String(currentUser.id || '')

    const players = rawPlayers.map((item) => Object.assign({}, item, {
      avatarDisplayUrl: format.resolveImageUrl(item.avatarUrl),
      avatarText: String(item.nickname || '微').slice(0, 1),
      roleText: item.characterName || '未选角'
    }))
    const playerByUser = {}
    players.forEach((item) => {
      playerByUser[item.userId] = item
    })

    const roles = (data.roles || []).map((role) => {
      const occupant = role.takenBy ? playerByUser[role.takenBy] : null
      return Object.assign({}, role, {
        avatarUrl: format.resolveImageUrl(role.avatarUrl),
        occupant: occupant,
        taken: Boolean(role.takenBy),
        isMine: Boolean(role.takenBy) && role.takenBy === myUserId
      })
    })
    const roleOptions = roles.map((role) => ({
      id: role.id,
      display: (role.emoji || '🎭') + ' ' + (role.name || '角色') +
        (role.occupant ? '（' + (role.occupant.nickname || '玩家') + '）' : '（空闲）')
    }))

    const playerCount = players.length
    const roleCount = roles.length
    const allTaken = roleCount > 0 && roles.every((role) => role.taken)
    const isHost = Boolean(room.isHost)
    let canStart = false
    let startHint = ''
    if (isHost) {
      if (playerCount < roleCount) startHint = '还差 ' + (roleCount - playerCount) + ' 名玩家加入'
      else if (!allTaken) startHint = '还有角色未分配，请先分配角色'
      else if (playerCount > roleCount) startHint = '房间人数异常'
      else {
        canStart = true
        startHint = '所有玩家已就位，可以开始游戏'
      }
    }

    const shareTitle = '一起玩《' + (script.title || '剧本杀') + '》｜房间码 ' + room.roomCode
    const shareImageUrl = format.resolveImageUrl(script.coverUrl || '')
    const roomView = Object.assign({}, room, { isPublic: !!room.isPublic })
    const elapsedSeconds = Math.max(
      0,
      86400 - (Number(roomView.remainingSeconds) || 0)
    )
    const elapsedText = scriptUtil.formatElapsed(elapsedSeconds)
    this.setData({
      room: roomView,
      elapsedText: elapsedText,
      script: Object.assign({}, script, { coverUrl: shareImageUrl }),
      players: players,
      roles: roles,
      roleOptions: roleOptions,
      myUserId: myUserId,
      myCharacterId: me && me.characterId ? me.characterId : '',
      isHost: isHost,
      playerCount: playerCount,
      roleCount: roleCount,
      canStart: canStart,
      startHint: startHint,
      shareTitle: shareTitle,
      shareImageUrl: shareImageUrl,
      version: data.version
    })
    this._roomRemaining = Number(roomView.remainingSeconds) || 0
    this._roomRemainingAt = Date.now()
    this._roomElapsed = elapsedSeconds
    this._roomElapsedAt = Date.now()
    if (this._timer) {
      this.checkExpireWarning()
    }
  },

  copyRoomCode() {
    const code = this.data.room && this.data.room.roomCode
    if (!code) return
    wx.setClipboardData({
      data: code,
      success: () => wx.showToast({ title: '房间码已复制', icon: 'none' })
    })
  },

  claimRole(e) {
    if (this.data.acting) return
    const roleId = e.currentTarget.dataset.roleId
    const role = this.data.roles.find((item) => item.id === roleId)
    if (!role) return
    if (role.taken && !role.isMine) {
      wx.showToast({ title: '角色已被其他玩家选择', icon: 'none' })
      return
    }
    this.setData({ acting: true })
    api.claimScriptRole(this.data.id, roleId)
      .then((state) => {
        this.applyState(state)
        wx.showToast({ title: '已选择角色', icon: 'success' })
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '选择角色失败', icon: 'none' })
      })
      .finally(() => {
        this.setData({ acting: false })
      })
  },

  assignRole(e) {
    if (this.data.acting) return
    const userId = e.currentTarget.dataset.userId
    const index = Number(e.detail.value)
    const role = this.data.roleOptions[index]
    if (!role || !userId) return
    this.setData({ acting: true })
    api.assignScriptRole(this.data.id, userId, role.id)
      .then((state) => {
        this.applyState(state)
        wx.showToast({ title: '角色已分配', icon: 'success' })
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '分配角色失败', icon: 'none' })
      })
      .finally(() => {
        this.setData({ acting: false })
      })
  },

  togglePublic(e) {
    if (this.data.acting) return
    if (!this.data.isHost || !this.data.room) return
    if (this.data.room.status !== 'waiting') {
      wx.showToast({ title: '仅等待开始时可以调整房间公开状态', icon: 'none' })
      return
    }
    const next = Boolean(e.detail && e.detail.value)
    if (next === Boolean(this.data.room.isPublic)) return
    this.setData({ acting: true })
    api.setScriptRoomVisibility(this.data.id, next)
      .then((state) => {
        this.applyState(state)
        wx.showToast({ title: next ? '已公开房间' : '已设为私密', icon: 'none' })
      })
      .catch((err) => {
        this.setData({
          room: Object.assign({}, this.data.room, { isPublic: !next })
        })
        wx.showToast({ title: err.message || '设置失败', icon: 'none' })
      })
      .finally(() => {
        this.setData({ acting: false })
      })
  },

  randomRoles() {
    if (this.data.acting) return
    this.setData({ acting: true })
    api.randomScriptRoles(this.data.id)
      .then((state) => {
        this.applyState(state)
        wx.showToast({ title: '已随机分配角色', icon: 'success' })
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '随机分配失败', icon: 'none' })
      })
      .finally(() => {
        this.setData({ acting: false })
      })
  },

  startGame() {
    if (this.data.acting) return
    if (!this.data.canStart) {
      wx.showToast({ title: this.data.startHint || '还不能开始游戏', icon: 'none' })
      return
    }
    this.setData({ acting: true })
    api.startScriptRoom(this.data.id)
      .then((state) => {
        this.applyState(state)
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '开始游戏失败', icon: 'none' })
        this.setData({ acting: false })
      })
  },

  leaveRoom() {
    wx.showModal({
      title: '退出房间',
      content: '确认退出当前房间？退出后会释放已选择的角色。',
      success: (res) => {
        if (!res.confirm) return
        api.leaveScriptRoom(this.data.id)
          .then(() => {
            this.stopPolling()
            wx.switchTab({ url: '/pages/script/index' })
          })
          .catch((err) => wx.showToast({ title: err.message || '退出失败', icon: 'none' }))
      }
    })
  },

  kickMember(e) {
    if (this.data.acting) return
    if (!this.data.isHost || !this.data.room) return
    if (this.data.room.status !== 'waiting') {
      wx.showToast({ title: '仅等待开始时可以移出成员', icon: 'none' })
      return
    }
    const userId = e.currentTarget.dataset.userId
    const nickname = e.currentTarget.dataset.nickname || '该成员'
    if (!userId) return
    wx.showModal({
      title: '移出成员',
      content: '确认将「' + nickname + '」移出房间？移出后该成员不能再次加入本房间，已选角色会被释放。',
      confirmText: '移出',
      success: (res) => {
        if (!res.confirm) return
        this.setData({ acting: true })
        api.kickScriptRoomMember(this.data.id, userId)
          .then((state) => {
            this.applyState(state)
            wx.showToast({ title: '已移出成员', icon: 'success' })
          })
          .catch((err) => {
            wx.showToast({ title: err.message || '移出失败', icon: 'none' })
            this.fetchState(false)
          })
          .finally(() => {
            this.setData({ acting: false })
          })
      }
    })
  },

  dissolveRoom() {
    wx.showModal({
      title: '解散房间',
      content: '确认解散当前房间？房间内的其他玩家将无法继续游戏。',
      success: (res) => {
        if (!res.confirm) return
        api.dissolveScriptRoom(this.data.id)
          .then(() => {
            this.stopPolling()
            wx.switchTab({ url: '/pages/script/index' })
          })
          .catch((err) => wx.showToast({ title: err.message || '解散失败', icon: 'none' }))
      }
    })
  },

  retryLoad() {
    this._navigated = false
    this.setData({ loading: true, error: '' })
    this.startPolling()
  },

  goIndex() {
    wx.switchTab({ url: '/pages/script/index' })
  },

  onShareAppMessage() {
    const room = this.data.room
    const payload = {
      title: this.data.shareTitle || '剧本杀房间邀请',
      path: '/pages/script/join?code=' + (room ? room.roomCode : '')
    }
    if (this.data.shareImageUrl) payload.imageUrl = this.data.shareImageUrl
    return payload
  }
})
