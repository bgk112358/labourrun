const api = require('../../utils/api')
const auth = require('../../utils/auth')
const buzzerUtil = require('../../utils/buzzer')
const format = require('../../utils/format')

const OPTION_KEYS = ['A', 'B', 'C', 'D']
const ACTIVE_STATUSES = ['ready', 'running', 'judging']

function decorateMembers(list) {
  return (list || []).map((item) => Object.assign({}, item, {
    initial: String(item.nickname || '微').slice(0, 1),
    avatarUrl: format.resolveImageUrl(item.avatarUrl)
  }))
}

function decorateRound(round) {
  if (!round) return round
  const data = Object.assign({}, round)
  if (data.winnerAvatarUrl) data.winnerAvatarUrl = format.resolveImageUrl(data.winnerAvatarUrl)
  if (Array.isArray(data.answers)) {
    data.answers = data.answers.map((item) => Object.assign({}, item, {
      avatarUrl: format.resolveImageUrl(item.avatarUrl)
    }))
  }
  return data
}

function decorateHistory(list) {
  return (list || []).map((item) => {
    const parts = []
    parts.push(item.winnerName ? '答对：' + item.winnerName : '无人答对')
    if (item.correctOption) parts.push('正确答案：' + item.correctOption)
    if (item.correctAnswerText) parts.push('答案：' + item.correctAnswerText)
    return Object.assign({}, item, {
      typeText: item.type === 'text' ? '文字题' : '选择题',
      resultText: parts.join(' · ')
    })
  })
}

function makeOptionRows(values) {
  return OPTION_KEYS.map((key, idx) => ({ key: key, value: values && values[idx] ? values[idx] : '' }))
}

Page({
  data: {
    loading: true,
    error: '',
    channelId: '',
    wsConnected: false,
    wsText: '连接中...',
    wsError: '',
    channel: null,
    members: [],
    leaderboard: [],
    round: null,
    history: [],
    viewer: {},
    myState: {},
    isOwner: false,
    isInitiator: false,
    isSpectator: false,
    activeRound: false,
    answerDraft: '',
    buzzLoading: false,
    submitLoading: false,
    remainSec: 0,
    lockRemainSec: 0,
    lockLabel: '',
    destroyRemainSec: 0,
    lightGreen: false,
    optionItems: [],
    showQuestionForm: false,
    qType: 'text',
    qQuestion: '',
    qOptions: makeOptionRows(),
    qOptionKeys: ['A', 'B'],
    qCorrect: 'A',
    qDuration: '60',
    qSubmitting: false,
    showMemberPicker: false,
    pickerMode: 'initiator',
    pickerTitle: '',
    pickerMembers: []
  },

  onLoad(options) {
    this._unloaded = false
    this._started = false
    this._channelGone = false
    this._wsTask = null
    this._reconnectTimer = null
    this._heartbeatTimer = null
    this._connectTimer = null
    this._tickTimer = null
    this._pollTimer = null
    this._refreshing = false
    this._serverOffset = 0
    this._optionSig = ''
    const id = options && options.id ? String(options.id) : ''
    this.setData({ channelId: id })
    if (!id) {
      this.setData({ loading: false, error: '缺少频道信息' })
      return
    }
    auth.ensureLogin()
      .catch(() => {})
      .then(() => this.enterRoom())
  },

  onShow() {
    if (this._started && !this._unloaded && !this._channelGone) {
      this.refreshAndReconnect()
    }
  },

  onHide() {
    this.closeWs()
  },

  onUnload() {
    this._unloaded = true
    this.stopTimers()
    this.closeWs()
  },

  enterRoom() {
    api.joinBuzzerChannel({ channelId: this.data.channelId })
      .then((state) => {
        if (this._unloaded) return
        this._started = true
        this.applyState(state)
        this.startTimers()
        this.connectWs()
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({
          loading: false,
          error: (err && err.message) || '进入频道失败'
        })
      })
  },

  refreshAndReconnect() {
    if (!this.data.channelId) return
    api.getBuzzerChannel(this.data.channelId)
      .then((state) => {
        if (this._unloaded) return
        this.applyState(state)
        if (!this._wsTask) this.connectWs()
      })
      .catch((err) => {
        if (this._unloaded) return
        const msg = (err && err.message) || ''
        if (msg.indexOf('销毁') > -1 || msg.indexOf('不存在') > -1) {
          this.handleChannelDeleted({ reason: 'deleted' })
          return
        }
        api.joinBuzzerChannel({ channelId: this.data.channelId })
          .then((state) => {
            if (this._unloaded) return
            this.applyState(state)
            if (!this._wsTask) this.connectWs()
          })
          .catch((err2) => {
            if (this._unloaded) return
            const msg2 = (err2 && err2.message) || ''
            if (msg2.indexOf('销毁') > -1 || msg2.indexOf('不存在') > -1) {
              this.handleChannelDeleted({ reason: 'deleted' })
            }
          })
      })
  },

  backToLobby() {
    const pages = getCurrentPages()
    if (pages && pages.length > 1) wx.navigateBack()
    else wx.redirectTo({ url: '/pages/buzzer/index' })
  },

  // ---------------- WebSocket ----------------

  connectWs() {
    if (this._unloaded || this._channelGone) return
    this.closeWs()
    const token = wx.getStorageSync('token') || ''
    const url = buzzerUtil.buildWsUrl(this.data.channelId, token)
    if (typeof wx.connectSocket !== 'function') {
      this.setData({ wsConnected: false, wsText: '当前环境不支持实时连接，定时刷新中' })
      return
    }
    const task = wx.connectSocket({ url: url, timeout: 10000 })
    this._wsTask = task
    this.setData({ wsText: '连接中...' })
    this._connectTimer = setTimeout(() => {
      if (this._wsTask !== task || this.data.wsConnected) return
      this.handleWsFailure(task, '连接超时')
    }, 8000)
    task.onOpen(() => {
      if (this._wsTask !== task) return
      this.clearConnectTimer()
      this.setData({ wsConnected: true, wsError: '', wsText: '实时同步中' })
      this.startHeartbeat()
    })
    task.onMessage((res) => {
      if (this._wsTask !== task) return
      this.handleWsMessage(res.data)
    })
    task.onClose(() => {
      if (this._wsTask !== task) return
      this._wsTask = null
      this.clearConnectTimer()
      this.stopHeartbeat()
      if (this._channelGone) return
      this.setData({ wsConnected: false, wsText: '连接断开，重连中...' })
      this.scheduleReconnect()
    })
    task.onError((err) => {
      if (this._wsTask !== task) return
      this.handleWsFailure(task, (err && err.errMsg) || '连接失败')
    })
  },

  handleWsFailure(task, reason) {
    if (this._wsTask !== task) return
    this._wsTask = null
    this.clearConnectTimer()
    this.stopHeartbeat()
    try {
      task.close({ code: 1000 })
    } catch (e) {}
    if (this._channelGone) return
    this.setData({
      wsConnected: false,
      wsError: reason || '连接失败',
      wsText: '实时同步未连接，已切换定时刷新'
    })
    this.scheduleReconnect()
  },

  clearConnectTimer() {
    if (this._connectTimer) {
      clearTimeout(this._connectTimer)
      this._connectTimer = null
    }
  },

  closeWs() {
    this.clearConnectTimer()
    this.stopHeartbeat()
    if (this._reconnectTimer) {
      clearTimeout(this._reconnectTimer)
      this._reconnectTimer = null
    }
    const task = this._wsTask
    this._wsTask = null
    if (task) {
      try {
        task.close({ code: 1000, reason: 'page hidden' })
      } catch (e) {}
    }
  },

  startHeartbeat() {
    this.stopHeartbeat()
    this._heartbeatTimer = setInterval(() => {
      const task = this._wsTask
      if (!task) return
      try {
        task.send({ data: JSON.stringify({ type: 'ping' }) })
      } catch (e) {}
    }, 20000)
  },

  stopHeartbeat() {
    if (this._heartbeatTimer) {
      clearInterval(this._heartbeatTimer)
      this._heartbeatTimer = null
    }
  },

  scheduleReconnect() {
    if (this._unloaded || this._channelGone || !this._started) return
    if (this._reconnectTimer) clearTimeout(this._reconnectTimer)
    this._reconnectTimer = setTimeout(() => {
      this._reconnectTimer = null
      this.refreshAndReconnect()
    }, 2000)
  },

  handleWsMessage(raw) {
    let message = null
    try {
      message = typeof raw === 'string' ? JSON.parse(raw) : raw
    } catch (e) {
      return
    }
    if (!message || !message.type) return
    if (message.type === 'state' && message.data) {
      this.applyState(message.data)
      return
    }
    if (message.type === 'channel_deleted') {
      this.handleChannelDeleted(message.data || {})
      return
    }
    if (message.type === 'error' && message.data && message.data.message) {
      wx.showToast({ title: message.data.message, icon: 'none' })
    }
  },

  handleChannelDeleted(data) {
    if (this._channelGone) return
    this._channelGone = true
    this._started = false
    this.stopTimers()
    this.closeWs()
    const reasonMap = {
      owner: '创建人已解散频道',
      all_confirmed: '所有成员已确认销毁',
      force_timeout: '销毁确认超时，频道已强制销毁',
      admin_empty: '频道已销毁'
    }
    const content = reasonMap[data.reason] || '频道已销毁'
    wx.showModal({
      title: '频道已销毁',
      content: content + '，即将返回频道大厅',
      showCancel: false,
      confirmText: '返回大厅',
      success: () => this.backToLobby()
    })
  },

  // ---------------- 状态同步 ----------------

  applyState(state) {
    if (!state || !state.channel) return
    this._serverOffset = Number(state.serverTimeMs || Date.now()) - Date.now()
    const round = decorateRound(state.round || null)
    const prevRoundId = this.data.round ? this.data.round.id : ''
    const newRoundId = round ? round.id : ''
    const viewer = state.viewer || {}
    const myState = (round && round.myState) ? round.myState : {}
    const channel = state.channel
    const isOwner = !!viewer.isOwner
    const isInitiator = !!viewer.isInitiator
    const activeRound = !!(round && ACTIVE_STATUSES.indexOf(round.status) > -1)
    const eligible = !!myState.eligible
    const isSpectator = !!(round && round.status !== 'finished' && !isInitiator && !eligible)
    const members = decorateMembers(state.members || [])
    const leaderboard = decorateMembers(state.leaderboard || [])
    const history = decorateHistory(state.history || [])
    const patch = {
      loading: false,
      error: '',
      channel: channel,
      members: members,
      leaderboard: leaderboard,
      round: round,
      history: history,
      viewer: viewer,
      myState: myState,
      isOwner: isOwner,
      isInitiator: isInitiator,
      isSpectator: isSpectator,
      activeRound: activeRound
    }
    if (newRoundId !== prevRoundId) {
      patch.answerDraft = ''
      patch.showQuestionForm = false
      patch.qSubmitting = false
    }
    if (this.data.showMemberPicker) {
      patch.pickerMembers = this.buildPickerMembers(members, this.data.pickerMode, viewer)
    }
    if (!isOwner && this.data.pickerMode === 'transfer') {
      patch.showMemberPicker = false
    }
    this.setData(patch, () => this.computeTimed())
  },

  buildPickerMembers(members, mode, viewer) {
    const viewerId = viewer && viewer.userId
    return (members || [])
      .filter((item) => (mode === 'transfer' ? item.userId !== viewerId : true))
      .map((item) => Object.assign({}, item, { isSelf: item.userId === viewerId }))
  },

  startTimers() {
    this.stopTimers()
    this._tickTimer = setInterval(() => this.computeTimed(), 200)
    this._pollTimer = setInterval(() => {
      if (this._unloaded || this._channelGone) return
      if (!this.data.wsConnected && this.data.channel && !this.data.qSubmitting) {
        this.refreshSilent()
      }
    }, 3000)
  },

  stopTimers() {
    if (this._tickTimer) {
      clearInterval(this._tickTimer)
      this._tickTimer = null
    }
    if (this._pollTimer) {
      clearInterval(this._pollTimer)
      this._pollTimer = null
    }
  },

  computeTimed() {
    if (this._unloaded) return
    const now = Date.now() + (this._serverOffset || 0)
    const round = this.data.round
    const myState = this.data.myState || {}
    let remainSec = 0
    let lockRemainSec = 0
    let lightGreen = false
    if (round) {
      lightGreen = round.status === 'running'
      if (round.status === 'running' && round.endAtMs) {
        remainSec = Math.max(0, Math.ceil((round.endAtMs - now) / 1000))
      }
      if (round.myState && round.myState.lockedUntilMs) {
        lockRemainSec = Math.max(0, Math.ceil((round.myState.lockedUntilMs - now) / 1000))
      }
    }
    let destroyRemainSec = 0
    const channel = this.data.channel
    if (channel && channel.destroy && channel.destroy.forceAtMs) {
      destroyRemainSec = Math.max(0, Math.ceil((channel.destroy.forceAtMs - now) / 1000))
    }
    let lockLabel = ''
    if (lockRemainSec > 0) {
      const wrong = myState.wrongOptions || []
      if (wrong.length) lockLabel = '答错罚时中'
      else if (myState.earlyPenaltyMs) lockLabel = '抢跑罚时中'
      else lockLabel = '罚时中'
    }
    let optionItems = []
    if (round && round.type === 'choice' && Array.isArray(round.options)) {
      const wrong = myState.wrongOptions || []
      const running = round.status === 'running'
      const baseDisabled = !running || this.data.isInitiator || !myState.eligible || lockRemainSec > 0
      optionItems = round.options.map((opt) => {
        const isWrong = wrong.indexOf(opt.key) > -1
        return {
          key: opt.key,
          text: opt.text,
          wrong: isWrong,
          showCorrect: round.status === 'finished' && round.correctOption === opt.key,
          correctNow: running && this.data.isInitiator && round.correctOption === opt.key,
          disabled: running ? (baseDisabled || isWrong) : false
        }
      })
    }
    const patch = {}
    if (remainSec !== this.data.remainSec) patch.remainSec = remainSec
    if (lockRemainSec !== this.data.lockRemainSec) patch.lockRemainSec = lockRemainSec
    if (lockLabel !== this.data.lockLabel) patch.lockLabel = lockLabel
    if (lightGreen !== this.data.lightGreen) patch.lightGreen = lightGreen
    if (destroyRemainSec !== this.data.destroyRemainSec) patch.destroyRemainSec = destroyRemainSec
    const optionSig = JSON.stringify(optionItems)
    if (optionSig !== this._optionSig) {
      this._optionSig = optionSig
      patch.optionItems = optionItems
    }
    if (Object.keys(patch).length) this.setData(patch)
  },

  applyActionState(data) {
    if (data && data.channel) this.applyState(data)
  },

  refreshSilent() {
    if (this._refreshing || this._unloaded || this._channelGone) return
    this._refreshing = true
    api.getBuzzerChannel(this.data.channelId)
      .then((state) => {
        this._refreshing = false
        if (!this._unloaded) this.applyState(state)
      })
      .catch((err) => {
        this._refreshing = false
        const msg = (err && err.message) || ''
        if (msg.indexOf('销毁') > -1 || msg.indexOf('不存在') > -1) {
          this.handleChannelDeleted({ reason: 'deleted' })
        }
      })
  },

  // ---------------- 抢答操作 ----------------

  onLightTap() {
    const round = this.data.round
    if (!round || this.data.buzzLoading) return
    if (this.data.isInitiator) return
    if (!this.data.myState.eligible) return
    if (round.status === 'running' && round.type === 'text' && this.data.myState.buzzedMs) return
    if (round.status !== 'ready' && !(round.status === 'running' && round.type === 'text')) return
    this.setData({ buzzLoading: true })
    api.buzzBuzzerRound(this.data.channelId, round.id)
      .then((data) => {
        if (this._unloaded) return
        this.setData({ buzzLoading: false })
        this.applyActionState(data)
        const res = data.actionResult || {}
        if (res.earlyPenalty) {
          wx.showToast({ title: '抢跑罚时 1 秒', icon: 'none' })
        } else if (res.buzzed) {
          wx.showToast({ title: '抢答成功，请填写答案', icon: 'none' })
        }
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ buzzLoading: false })
        wx.showToast({ title: (err && err.message) || '操作失败', icon: 'none' })
        this.refreshSilent()
      })
  },

  onAnswerInput(e) {
    this.setData({ answerDraft: e.detail.value || '' })
  },

  submitTextAnswer() {
    const round = this.data.round
    if (!round || this.data.submitLoading) return
    const answer = (this.data.answerDraft || '').trim()
    if (!answer) {
      wx.showToast({ title: '请填写答案', icon: 'none' })
      return
    }
    this.setData({ submitLoading: true })
    api.submitBuzzerAnswer(this.data.channelId, round.id, { answer: answer })
      .then((data) => {
        if (this._unloaded) return
        this.setData({ submitLoading: false })
        this.applyActionState(data)
        wx.showToast({ title: '答案已提交，等待揭晓', icon: 'none' })
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ submitLoading: false })
        wx.showToast({ title: (err && err.message) || '提交失败', icon: 'none' })
        this.refreshSilent()
      })
  },

  chooseOption(e) {
    const key = e.currentTarget.dataset.key
    const round = this.data.round
    if (!round || round.type !== 'choice' || round.status !== 'running') return
    if (this.data.submitLoading || this.data.isInitiator) return
    if (!this.data.myState.eligible) return
    if (this.data.lockRemainSec > 0) {
      wx.showToast({ title: '罚时中，请稍候', icon: 'none' })
      return
    }
    const wrong = this.data.myState.wrongOptions || []
    if (wrong.indexOf(key) > -1) {
      wx.showToast({ title: '该选项已答错，请选其他选项', icon: 'none' })
      return
    }
    this.setData({ submitLoading: true })
    api.submitBuzzerAnswer(this.data.channelId, round.id, { option: key })
      .then((data) => {
        if (this._unloaded) return
        this.setData({ submitLoading: false })
        this.applyActionState(data)
        const res = data.actionResult || {}
        if (res.correct) {
          wx.showToast({ title: '回答正确！', icon: 'success' })
        } else if (res.correct === false) {
          wx.showToast({ title: '回答错误，罚时 3 秒', icon: 'none' })
        }
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ submitLoading: false })
        wx.showToast({ title: (err && err.message) || '提交失败', icon: 'none' })
        this.refreshSilent()
      })
  },

  startRound() {
    const round = this.data.round
    if (!round || !this.data.isInitiator) return
    api.startBuzzerRound(this.data.channelId, round.id)
      .then((data) => {
        if (this._unloaded) return
        this.applyActionState(data)
        wx.showToast({ title: '抢答开始！', icon: 'none' })
      })
      .catch((err) => {
        if (this._unloaded) return
        wx.showToast({ title: (err && err.message) || '操作失败', icon: 'none' })
      })
  },

  revealRound() {
    const round = this.data.round
    if (!round || !this.data.isInitiator) return
    wx.showModal({
      title: '提前揭晓',
      content: '确认提前揭晓答案并停止接收新答案吗？',
      success: (res) => {
        if (!res.confirm) return
        api.revealBuzzerRound(this.data.channelId, round.id)
          .then((data) => {
            if (this._unloaded) return
            this.applyActionState(data)
            wx.showToast({ title: '已揭晓答案', icon: 'none' })
          })
          .catch((err) => {
            if (this._unloaded) return
            wx.showToast({ title: (err && err.message) || '操作失败', icon: 'none' })
          })
      }
    })
  },

  judgeAnswer(e) {
    const answerId = e.currentTarget.dataset.id
    const round = this.data.round
    if (!round || !answerId || !this.data.isInitiator) return
    wx.showModal({
      title: '判定正确用户',
      content: '确认将该答案选为正确答案吗？提交后本题结束，不能再修改。',
      success: (res) => {
        if (!res.confirm) return
        api.judgeBuzzerRound(this.data.channelId, round.id, { answerId: answerId })
          .then((data) => {
            if (this._unloaded) return
            this.applyActionState(data)
            wx.showToast({ title: '已判定', icon: 'none' })
          })
          .catch((err) => {
            if (this._unloaded) return
            wx.showToast({ title: (err && err.message) || '操作失败', icon: 'none' })
          })
      }
    })
  },

  judgeNone() {
    const round = this.data.round
    if (!round || !this.data.isInitiator) return
    wx.showModal({
      title: '无人答对',
      content: '确认本题无人答对并结束吗？结束后不能再修改。',
      success: (res) => {
        if (!res.confirm) return
        api.judgeBuzzerRound(this.data.channelId, round.id, { none: true })
          .then((data) => {
            if (this._unloaded) return
            this.applyActionState(data)
            wx.showToast({ title: '本题已结束', icon: 'none' })
          })
          .catch((err) => {
            if (this._unloaded) return
            wx.showToast({ title: (err && err.message) || '操作失败', icon: 'none' })
          })
      }
    })
  },

  // ---------------- 出题 ----------------

  openQuestionForm() {
    if (!this.data.isInitiator || this.data.activeRound) return
    this.setData({
      showQuestionForm: true,
      qType: 'text',
      qQuestion: '',
      qOptions: makeOptionRows(),
      qOptionKeys: ['A', 'B'],
      qCorrect: 'A',
      qDuration: '60',
      qSubmitting: false
    })
  },

  closeQuestionForm() {
    if (this.data.qSubmitting) return
    this.setData({ showQuestionForm: false })
  },

  onQTypeTap(e) {
    const type = e.currentTarget.dataset.type
    if (type) this.setData({ qType: type })
  },

  onQQuestionInput(e) {
    this.setData({ qQuestion: e.detail.value || '' })
  },

  onQOptionInput(e) {
    const index = Number(e.currentTarget.dataset.index)
    const rows = (this.data.qOptions || []).map((row) => Object.assign({}, row))
    if (!rows[index]) return
    rows[index].value = e.detail.value || ''
    const todayKeys = []
    for (let i = 0; i < rows.length; i += 1) {
      if (!String(rows[i].value || '').trim()) break
      todayKeys.push(rows[i].key)
    }
    let correct = this.data.qCorrect
    if (todayKeys.indexOf(correct) < 0) correct = todayKeys[0] || 'A'
    this.setData({ qOptions: rows, qOptionKeys: todayKeys.length ? todayKeys : ['A'], qCorrect: correct })
  },

  onQCorrectTap(e) {
    const key = e.currentTarget.dataset.key
    if (!key) return
    if ((this.data.qOptionKeys || []).indexOf(key) < 0) return
    this.setData({ qCorrect: key })
  },

  onQDurationInput(e) {
    this.setData({ qDuration: e.detail.value || '' })
  },

  submitQuestion() {
    if (this.data.qSubmitting) return
    const type = this.data.qType
    const question = (this.data.qQuestion || '').trim()
    if (!question) {
      wx.showToast({ title: '请输入题目内容', icon: 'none' })
      return
    }
    const duration = Number(this.data.qDuration)
    if (!duration || duration < 10 || duration > 300) {
      wx.showToast({ title: '答题时长请输入 10-300 秒', icon: 'none' })
      return
    }
    const payload = {
      type: type,
      question: question,
      durationSeconds: Math.floor(duration)
    }
    if (type === 'choice') {
      const values = (this.data.qOptions || []).map((row) => String(row.value || '').trim())
      const options = values.slice()
      while (options.length && !options[options.length - 1]) options.pop()
      if (options.length < 2) {
        wx.showToast({ title: '选择题至少填写 2 个选项', icon: 'none' })
        return
      }
      if (options.some((item) => !item)) {
        wx.showToast({ title: '选项需从 A 开始连续填写', icon: 'none' })
        return
      }
      if (options.some((item) => item.length > 100)) {
        wx.showToast({ title: '单个选项不能超过 100 字', icon: 'none' })
        return
      }
      const correct = String(this.data.qCorrect || 'A').toUpperCase()
      if (OPTION_KEYS.slice(0, options.length).indexOf(correct) < 0) {
        wx.showToast({ title: '请选择正确答案', icon: 'none' })
        return
      }
      payload.options = options
      payload.correctOption = correct
    }
    this.setData({ qSubmitting: true })
    api.createBuzzerRound(this.data.channelId, payload)
      .then((data) => {
        if (this._unloaded) return
        this.setData({ qSubmitting: false, showQuestionForm: false })
        this.applyActionState(data)
        wx.showToast({ title: '题目已发布，等待开始', icon: 'none' })
      })
      .catch((err) => {
        if (this._unloaded) return
        this.setData({ qSubmitting: false })
        wx.showToast({ title: (err && err.message) || '发布失败', icon: 'none' })
      })
  },

  // ---------------- 频道管理 ----------------

  copyCode() {
    const channel = this.data.channel
    if (!channel || !channel.code) return
    wx.setClipboardData({ data: channel.code })
  },

  openInitiatorPicker() {
    if (!this.data.isOwner || this.data.activeRound) return
    const members = this.buildPickerMembers(this.data.members, 'initiator', this.data.viewer)
    this.setData({
      showMemberPicker: true,
      pickerMode: 'initiator',
      pickerTitle: '指定发起人',
      pickerMembers: members
    })
  },

  openTransferPicker() {
    if (!this.data.isOwner) return
    const members = this.buildPickerMembers(this.data.members, 'transfer', this.data.viewer)
    if (!members.length) {
      wx.showToast({ title: '频道内暂无其他成员', icon: 'none' })
      return
    }
    this.setData({
      showMemberPicker: true,
      pickerMode: 'transfer',
      pickerTitle: '转让创建人',
      pickerMembers: members
    })
  },

  closeMemberPicker() {
    this.setData({ showMemberPicker: false })
  },

  pickMember(e) {
    const userId = e.currentTarget.dataset.userId
    if (!userId) return
    const mode = this.data.pickerMode
    this.setData({ showMemberPicker: false })
    if (mode === 'transfer') {
      wx.showModal({
        title: '转让创建人',
        content: '确认将创建人转让给该成员吗？转让后你将成为普通成员。',
        success: (res) => {
          if (!res.confirm) return
          api.transferBuzzerOwner(this.data.channelId, { userId: userId })
            .then((data) => {
              if (this._unloaded) return
              this.applyActionState(data)
              wx.showToast({ title: '创建人已转让', icon: 'none' })
            })
            .catch((err) => {
              if (this._unloaded) return
              wx.showToast({ title: (err && err.message) || '操作失败', icon: 'none' })
            })
        }
      })
      return
    }
    api.setBuzzerInitiator(this.data.channelId, { userId: userId })
      .then((data) => {
        if (this._unloaded) return
        this.applyActionState(data)
        wx.showToast({ title: '发起人已指定', icon: 'none' })
      })
      .catch((err) => {
        if (this._unloaded) return
        wx.showToast({ title: (err && err.message) || '操作失败', icon: 'none' })
      })
  },

  clearInitiator() {
    this.setData({ showMemberPicker: false })
    api.setBuzzerInitiator(this.data.channelId, { userId: null })
      .then((data) => {
        if (this._unloaded) return
        this.applyActionState(data)
        wx.showToast({ title: '已收回发起人', icon: 'none' })
      })
      .catch((err) => {
        if (this._unloaded) return
        wx.showToast({ title: (err && err.message) || '操作失败', icon: 'none' })
      })
  },

  leaveChannel() {
    if (this.data.isOwner) return
    wx.showModal({
      title: '退出频道',
      content: '确认退出该频道吗？退出后不再显示在积分榜中。',
      success: (res) => {
        if (!res.confirm) return
        api.leaveBuzzerChannel(this.data.channelId)
          .then(() => {
            if (this._unloaded) return
            this._channelGone = true
            this.stopTimers()
            this.closeWs()
            this.backToLobby()
          })
          .catch((err) => {
            if (this._unloaded) return
            wx.showToast({ title: (err && err.message) || '退出失败', icon: 'none' })
          })
      }
    })
  },

  dissolveChannel() {
    if (!this.data.isOwner) return
    wx.showModal({
      title: '解散频道',
      content: '确认解散频道吗？解散后所有成员将退出，频道无法恢复。',
      confirmText: '解散',
      confirmColor: '#E64340',
      success: (res) => {
        if (!res.confirm) return
        api.dissolveBuzzerChannel(this.data.channelId)
          .then(() => {
            if (this._unloaded) return
            this.handleChannelDeleted({ reason: 'owner' })
          })
          .catch((err) => {
            if (this._unloaded) return
            wx.showToast({ title: (err && err.message) || '解散失败', icon: 'none' })
          })
      }
    })
  },

  confirmDestroy() {
    api.confirmBuzzerDestroy(this.data.channelId)
      .then((data) => {
        if (this._unloaded) return
        if (data && data.destroyed) {
          this.handleChannelDeleted({ reason: 'all_confirmed' })
          return
        }
        this.applyState(data)
        wx.showToast({ title: '已确认销毁', icon: 'none' })
      })
      .catch((err) => {
        if (this._unloaded) return
        wx.showToast({ title: (err && err.message) || '操作失败', icon: 'none' })
      })
  },

  noop() {},

  onShareAppMessage() {
    const channel = this.data.channel
    return {
      title: channel ? '快抢答 · ' + channel.name + '，来一起抢答吧' : '快抢答',
      path: '/pages/buzzer/room?id=' + this.data.channelId
    }
  }
})
