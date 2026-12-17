const api = require('../../utils/api')
const auth = require('../../utils/auth')
const format = require('../../utils/format')
const scriptUtil = require('../../utils/script')

function buildPhaseBanner(room, hasVotes, isHost) {
  if (!room) return ''
  if (room.status === 'finished') return '游戏已结束，可查看投票结果、结局与真相复盘。'
  const phase = room.phase
  if (phase === 'reading') return '阅读阶段：请阅读本幕剧情与角色本，阅读完成后等待房主进入搜证。'
  if (phase === 'search') return '搜证阶段：前往“搜证”搜查线索，搜到的线索可在“线索”中查看或公开。'
  if (phase === 'discussion') {
    return hasVotes
      ? '讨论阶段：结合剧情与线索进行讨论，等待房主开启投票。'
      : '讨论阶段：结合剧情与线索进行讨论，等待房主揭晓。'
  }
  if (phase === 'voting') return '投票阶段：请在“投票”中选出答案，揭晓前可修改。'
  if (phase === 'reveal') {
    return isHost
      ? '揭晓阶段：可查看复盘，并前往“主持台”进入下一幕。'
      : '揭晓阶段：查看复盘结果，等待房主进入下一幕。'
  }
  return ''
}

function buildHostPhaseDesc(phase, hasVotes, isLastAct) {
  if (phase === 'reading') {
    return '玩家正在阅读本幕剧情与角色本。确认所有人阅读完毕后，进入搜证阶段。'
  }
  if (phase === 'search') {
    return '玩家正在搜证。确认大家搜证完毕后，进入讨论阶段。'
  }
  if (phase === 'discussion') {
    if (hasVotes) return '玩家正在讨论。讨论结束后进入投票阶段，所有玩家投票后进入揭晓。'
    return isLastAct
      ? '本幕没有投票题，讨论结束后直接进入揭晓并结束游戏。'
      : '本幕没有投票题，讨论结束后直接进入揭晓。'
  }
  if (phase === 'voting') {
    return '玩家正在投票，下方可查看提交进度。进入揭晓后不可再修改投票。'
  }
  if (phase === 'reveal') {
    return isLastAct
      ? '游戏已结束，可组织玩家查看复盘与真相。'
      : '本幕已揭晓，确认后进入下一幕。'
  }
  return ''
}

Page({
  data: {
    id: '',
    navHeight: 64,
    loading: true,
    error: '',
    room: null,
    script: null,
    players: [],
    roles: [],
    myRole: null,
    act: null,
    phaseLabel: '',
    headerPhaseText: '',
    phaseBanner: '',
    statusText: '',
    isHost: false,
    isPlaying: false,
    isFinished: false,
    isLastAct: false,
    tabs: [],
    activeTab: 'story',
    search: null,
    searchTargets: [],
    canSearch: false,
    searchTip: '',
    clueScope: 'all',
    clueGroups: [],
    clueTotal: 0,
    votes: [],
    votingOpen: false,
    voteNotice: '',
    revealVotes: [],
    revealNotice: '',
    ending: null,
    hostGuide: '',
    hostTips: '',
    hostPhaseDesc: '',
    nextPhaseLabel: '',
    canAdvance: false,
    hostPanelVisible: false,
    taskDoneCount: 0,
    clueDialogVisible: false,
    clueDialog: null,
    acting: false,
    version: null
  },

  onLoad(options) {
    this._timer = null
    this._fetching = false
    this._navigated = false
    this._loaded = false
    this._pageHidden = false
    this._loggingIn = false
    this._loginReady = false
    this._pollErrorShown = false
    this._voteDrafts = {}
    this._votesRaw = []
    this._clueRaw = { public: [], private: [], mine: [], shared: [] }
    this._clueImageMap = {}
    this._myUserId = ''

    const app = getApp()
    const g = (app && app.globalData) || {}
    const navHeight = (g.statusBarHeight || 20) + (g.navContentHeight || 44)
    const id = (options && options.id) || ''
    this.setData({ id: id, navHeight: navHeight })
    if (!id) {
      this.setData({ loading: false, error: '房间不存在' })
      return
    }
    this.initLogin()
  },

  onShow() {
    this._pageHidden = false
    if (!this.data.id) {
      this.setData({ loading: false, error: '房间不存在' })
      return
    }
    if (this._loginReady) {
      this._navigated = false
      this.startPolling()
    }
  },

  onHide() {
    this._pageHidden = true
    this.stopPolling()
  },

  onUnload() {
    this._pageHidden = true
    this.stopPolling()
  },

  initLogin() {
    if (this._loggingIn) return
    this._loggingIn = true
    auth.ensureLogin()
      .then(() => {
        this._loggingIn = false
        this._loginReady = true
        if (!this._pageHidden) this.startPolling()
      })
      .catch((err) => {
        this._loggingIn = false
        this.setData({ loading: false, error: (err && err.message) || '登录失败' })
      })
  },

  startPolling() {
    this.stopPolling()
    this.fetchState(!this._loaded)
    this._timer = setInterval(() => {
      this.fetchState(false)
    }, 2000)
  },

  stopPolling() {
    if (this._timer) {
      clearInterval(this._timer)
      this._timer = null
    }
  },

  fetchState(initial) {
    if (this._fetching || this._navigated) return
    this._fetching = true
    const version = initial
      ? undefined
      : (this.data.version === null ? undefined : this.data.version)
    api.getScriptRoomState(this.data.id, version)
      .then((data) => {
        this._pollErrorShown = false
        if (initial) this.setData({ loading: false, error: '' })
        if (data && data.changed !== false) {
          this.applyState(data)
        }
      })
      .catch((err) => {
        const message = (err && err.message) || '加载房间失败'
        if (initial) {
          this.stopPolling()
          this.setData({ loading: false, error: message })
          return
        }
        if (this._navigated) return
        if (this.isFatalRoomError(message)) {
          this.exitRoom(message)
          return
        }
        if (!this._pollErrorShown) {
          this._pollErrorShown = true
          wx.showToast({ title: '网络波动，正在重连', icon: 'none' })
        }
      })
      .finally(() => {
        this._fetching = false
      })
  },

  isFatalRoomError(message) {
    return message.indexOf('无权访问') > -1 ||
      message.indexOf('房间不存在') > -1 ||
      message.indexOf('房间已解散') > -1
  },

  exitRoom(message) {
    if (this._navigated) return
    this._navigated = true
    this.stopPolling()
    wx.showModal({
      title: '提示',
      content: message || '无法访问房间',
      showCancel: false,
      success: () => {
        wx.switchTab({ url: '/pages/script/index' })
      }
    })
  },

  refreshSilently() {
    if (!this.data.id || this._navigated) return
    const version = this.data.version === null ? undefined : this.data.version
    api.getScriptRoomState(this.data.id, version)
      .then((data) => {
        if (data && data.changed !== false) this.applyState(data)
      })
      .catch(() => {})
  },

  buildClueGroups(scope, playing, actNo) {
    const raw = this._clueRaw || { public: [], private: [], mine: [], shared: [] }
    const myId = this._myUserId || ''
    const matchAct = (item) => scope !== 'current' || item.actNo === actNo
    this._clueImageMap = {}
    const base = (item, groupKey) => {
      const imageUrls = (Array.isArray(item.imageUrls) ? item.imageUrls : [])
        .map((url) => format.resolveImageUrl(url))
        .filter(Boolean)
      const imgKey = groupKey + '-' + item.id
      this._clueImageMap[imgKey] = imageUrls
      return {
        id: item.id,
        actNo: item.actNo,
        title: item.title || '未命名线索',
        content: item.content || '',
        imageUrls: imageUrls,
        imgKey: imgKey,
        searchId: item.searchId || '',
        isShared: !!item.isShared,
        searchTarget: item.searchTarget || ''
      }
    }
    const publicItems = (raw.public || []).filter(matchAct).map((item) => Object.assign(base(item, 'public'), {
      sourceText: '公共线索'
    }))
    const privateItems = (raw.private || []).filter(matchAct).map((item) => Object.assign(base(item, 'private'), {
      sourceText: '仅自己可见'
    }))
    const mineItems = (raw.mine || []).filter(matchAct).map((item) => Object.assign(base(item, 'mine'), {
      sourceText: item.searchTarget ? '搜自：' + item.searchTarget : '我搜到的线索',
      canShare: playing && !item.isShared
    }))
    const sharedItems = (raw.shared || [])
      .filter((item) => item.sharedByUserId !== myId)
      .filter(matchAct)
      .map((item) => Object.assign(base(item, 'shared'), {
        sourceText: '由 ' + (item.sharedByNickname || '其他玩家') + ' 公开'
      }))
    const groups = []
    if (publicItems.length) groups.push({ key: 'public', title: '公共线索', items: publicItems })
    if (privateItems.length) groups.push({ key: 'private', title: '我的私密线索', items: privateItems })
    if (mineItems.length) groups.push({ key: 'mine', title: '我搜到的线索', items: mineItems })
    if (sharedItems.length) groups.push({ key: 'shared', title: '其他玩家公开的线索', items: sharedItems })
    return groups
  },

  buildVotesView(rawVotes, roles, room) {
    const phase = room ? room.phase : ''
    const votingOpen = !!room && room.status === 'playing' && phase === 'voting'
    const drafts = this._voteDrafts || {}
    return (rawVotes || []).map((vote) => {
      const serverSelected = vote.mySubmitted
        ? (vote.myAbstained ? 'abstain' : (vote.myTargetCharacterId || ''))
        : ''
      const hasDraft = Object.prototype.hasOwnProperty.call(drafts, vote.voteId)
      const selected = hasDraft ? drafts[vote.voteId] : serverSelected
      const targetRole = (roles || []).find((role) => role.id === vote.myTargetCharacterId)
      let statusText = '尚未提交'
      if (vote.mySubmitted) {
        statusText = vote.myAbstained
          ? '已提交：弃权'
          : '已提交：' + (targetRole ? targetRole.name : '')
      }
      const options = (roles || []).map((role) => ({
        id: role.id,
        name: role.name,
        emoji: role.emoji || '🎭',
        isAbstain: false
      }))
      if (vote.allowAbstain) {
        options.push({ id: 'abstain', name: '弃权', emoji: '🚫', isAbstain: true })
      }
      const changed = selected !== serverSelected
      const canSubmit = votingOpen && selected !== '' && changed
      let submitLabel = '提交投票'
      if (vote.mySubmitted) submitLabel = changed ? '修改投票' : '已提交'
      const progressPercent = vote.totalPlayers > 0
        ? Math.min(100, Math.round(vote.submittedCount / vote.totalPlayers * 100))
        : 0
      return Object.assign({}, vote, {
        selected: selected,
        options: options,
        statusText: statusText,
        changed: changed,
        canSubmit: canSubmit,
        submitLabel: submitLabel,
        progressPercent: progressPercent
      })
    })
  },

  defaultTab(room, hasVotes) {
    if (!room) return 'story'
    if (room.status === 'finished') return 'reveal'
    if (room.phase === 'reveal') return 'reveal'
    if (room.phase === 'voting') return hasVotes ? 'vote' : 'reveal'
    if (room.phase === 'search') return 'search'
    if (room.phase === 'discussion') return 'clues'
    return 'story'
  },

  applyState(data) {
    if (!data) return
    const room = data.room
    if (!room) return
    if (room.status === 'dissolved') {
      this.exitRoom('房间已解散')
      return
    }
    if (room.status === 'waiting') {
      if (this._navigated) return
      this._navigated = true
      this.stopPolling()
      wx.redirectTo({
        url: '/pages/script/room?id=' + (room.id || this.data.id),
        fail: () => {
          this._navigated = false
        }
      })
      return
    }

    const prevRoom = this.data.room
    const viewChanged = !prevRoom ||
      prevRoom.phase !== room.phase ||
      prevRoom.currentActNo !== room.currentActNo ||
      prevRoom.status !== room.status
    if (viewChanged) this._voteDrafts = {}

    const status = room.status
    const phase = room.phase
    const isPlaying = status === 'playing'
    const isFinished = status === 'finished'
    const isHost = !!room.isHost
    const totalActs = room.totalActs || 0
    const currentActNo = room.currentActNo || 0
    const isLastAct = totalActs > 0 && currentActNo >= totalActs
    const roomView = {
      id: room.id || this.data.id,
      roomCode: room.roomCode || '',
      status: status,
      phase: phase,
      currentActNo: currentActNo,
      totalActs: totalActs,
      isHost: isHost,
      startedAt: room.startedAt || null,
      finishedAt: room.finishedAt || null
    }

    const currentUser = auth.getUser() || {}
    const rawPlayers = data.players || []
    const me = rawPlayers.find((item) => item.isSelf)
    const myUserId = me ? me.userId : String(currentUser.id || '')
    this._myUserId = myUserId
    const players = rawPlayers.map((item) => ({
      userId: item.userId,
      nickname: item.nickname || '微信用户',
      avatarUrl: item.avatarUrl || '',
      avatarDisplayUrl: format.resolveImageUrl(item.avatarUrl),
      avatarText: String(item.nickname || '微').slice(0, 1),
      characterId: item.characterId || '',
      characterName: item.characterName || '',
      roleText: item.characterName || '未选角',
      isHost: !!item.isHost,
      isSelf: !!item.isSelf
    }))
    const rawRoles = data.roles || []
    const roles = rawRoles.map((role) => {
      const occupant = players.find((item) => item.userId === role.takenBy)
      return {
        id: role.id,
        name: role.name || '未命名角色',
        emoji: role.emoji || '🎭',
        avatarUrl: format.resolveImageUrl(role.avatarUrl),
        publicProfile: role.publicProfile || '',
        takenBy: role.takenBy || '',
        occupantName: occupant ? occupant.nickname : '',
        isMine: !!role.takenBy && role.takenBy === myUserId
      }
    })
    const rawScript = data.script || {}
    const script = {
      id: rawScript.id || '',
      title: rawScript.title || '剧本杀',
      coverUrl: format.resolveImageUrl(rawScript.coverUrl || ''),
      roleCount: rawScript.roleCount || rawRoles.length
    }

    const rawAct = data.act
    const act = rawAct ? {
      actNo: rawAct.actNo || currentActNo,
      title: rawAct.title || '',
      publicContent: rawAct.publicContent || '',
      hostTips: rawAct.hostTips || ''
    } : null

    const rawMyRole = data.myRole
    const myRole = rawMyRole ? {
      characterId: rawMyRole.characterId || '',
      name: rawMyRole.name || '',
      emoji: rawMyRole.emoji || '🎭',
      avatarUrl: format.resolveImageUrl(rawMyRole.avatarUrl),
      content: rawMyRole.content || '',
      tasks: (rawMyRole.tasks || []).map((task) => ({
        taskId: task.taskId,
        actNo: task.actNo || currentActNo,
        title: task.title || '',
        description: task.description || '',
        completed: !!task.completed
      }))
    } : null
    const tasks = myRole ? myRole.tasks : []
    const taskDoneCount = tasks.filter((task) => task.completed).length

    const rawSearch = data.search
    const canSearch = isPlaying && phase === 'search'
    const search = rawSearch ? {
      pointsTotal: rawSearch.pointsTotal || 0,
      pointsUsed: rawSearch.pointsUsed || 0,
      pointsRemaining: rawSearch.pointsRemaining || 0,
      targets: rawSearch.targets || []
    } : null
    const pointsLeft = search ? search.pointsRemaining : 0
    const searchTargets = search ? search.targets.map((target) => ({
      name: target.name,
      searchLimit: target.searchLimit || 0,
      foundCount: target.foundCount || 0,
      remaining: target.remaining || 0,
      searched: !!target.searched,
      actionText: target.searched
        ? '已搜尽'
        : (canSearch ? (pointsLeft > 0 ? '搜查' : '无次数') : '剩余 ' + (target.remaining || 0)),
      disabled: !!target.searched || !canSearch || pointsLeft <= 0
    })) : []
    let searchTip = ''
    if (search) {
      if (isFinished) searchTip = '游戏已结束，无法继续搜证。'
      else if (phase === 'reading') searchTip = '当前为阅读阶段，进入搜证阶段后才能搜查线索。'
      else if (phase === 'discussion') searchTip = '搜证阶段已结束，当前为讨论阶段。'
      else if (phase === 'voting') searchTip = '当前为投票阶段，不能发起搜证。'
      else if (phase === 'reveal') searchTip = '本幕已揭晓，不能发起搜证。'
      else if (phase === 'search' && pointsLeft <= 0) searchTip = '本幕搜证次数已用完，可查看已有线索。'
      else if (phase === 'search') searchTip = '点击搜查对象将消耗 1 次搜证机会，每个对象可搜次数有限。'
    }

    const rawClues = data.clues || {}
    this._clueRaw = {
      public: rawClues.public || [],
      private: rawClues.private || [],
      mine: rawClues.mine || [],
      shared: rawClues.shared || []
    }
    const clueScope = this.data.clueScope || 'all'
    const clueGroups = this.buildClueGroups(clueScope, isPlaying, currentActNo)
    const sharedOthers = this._clueRaw.shared.filter((item) => item.sharedByUserId !== myUserId).length
    const clueTotal = this._clueRaw.public.length + this._clueRaw.private.length +
      this._clueRaw.mine.length + sharedOthers

    this._votesRaw = (data.votes || []).map((vote) => Object.assign({}, vote))
    const votes = this.buildVotesView(this._votesRaw, roles, roomView)
    const votingOpen = isPlaying && phase === 'voting'
    let voteNotice = ''
    if (!votingOpen) {
      if (isFinished || phase === 'reveal') voteNotice = '投票已结束，结果请查看“复盘”。'
      else if (phase === 'voting') voteNotice = '本幕没有投票题。'
      else voteNotice = '进入投票阶段后才能投票。'
    }

    const hasVotes = votes.length > 0
    const tabs = [
      { key: 'story', label: '剧情', badge: '' },
      {
        key: 'search',
        label: '搜证',
        badge: phase === 'search' && search ? '剩' + search.pointsRemaining : ''
      },
      { key: 'clues', label: '线索', badge: clueTotal > 0 ? String(clueTotal) : '' },
      { key: 'tasks', label: '任务', badge: tasks.length ? taskDoneCount + '/' + tasks.length : '' }
    ]
    if (hasVotes) tabs.push({ key: 'vote', label: '投票', badge: '' })
    tabs.push({ key: 'reveal', label: '复盘', badge: '' })
    const tabKeys = tabs.map((tab) => tab.key)
    let activeTab = this.data.activeTab || 'story'
    if (viewChanged || tabKeys.indexOf(activeTab) < 0) {
      activeTab = this.defaultTab(roomView, hasVotes)
      if (tabKeys.indexOf(activeTab) < 0) activeTab = tabKeys[0] || 'story'
    }

    const rawReveal = data.reveal
    let revealVotes = []
    if (rawReveal && phase === 'reveal') {
      revealVotes = (rawReveal.votes || []).map((vote) => {
        const total = vote.totalPlayers || 0
        const counts = (vote.counts || []).slice()
          .sort((a, b) => (b.votes || 0) - (a.votes || 0))
        const maxVotes = counts.reduce((max, item) => Math.max(max, item.votes || 0), 0)
        return {
          voteId: vote.voteId,
          actNo: vote.actNo || currentActNo,
          title: vote.title || '投票',
          description: vote.description || '',
          totalPlayers: total,
          submittedCount: vote.submittedCount || 0,
          abstainCount: vote.abstainCount || 0,
          notVotedCount: vote.notVotedCount || 0,
          counts: counts.map((item) => {
            const count = item.votes || 0
            const percent = total > 0 ? Math.round(count / total * 100) : 0
            return {
              characterId: item.characterId,
              characterName: item.characterName || '',
              votes: count,
              percent: percent,
              barWidth: count > 0 ? Math.max(percent, 6) : 0,
              isTop: maxVotes > 0 && count === maxVotes
            }
          })
        }
      })
    }

    const rawEnding = data.ending
    const ending = rawEnding ? {
      resultType: rawEnding.resultType || 'wrong',
      resultText: rawEnding.resultType === 'correct' ? '正确结局' : '错误结局',
      endingTitle: rawEnding.endingTitle || '',
      endingContent: rawEnding.endingContent || '',
      truthContent: rawEnding.truthContent || ''
    } : null

    let revealNotice = ''
    if (phase === 'reveal' && !isFinished) {
      revealNotice = isHost
        ? '本幕已揭晓，请前往“主持台”进入下一幕。'
        : '等待房主进入下一幕。'
    }

    const hostGuide = isHost ? (data.hostGuide || '') : ''
    const hostTips = isHost && act ? (act.hostTips || '') : ''
    let nextPhaseLabel = ''
    if (isPlaying) {
      if (phase === 'reading') nextPhaseLabel = '进入搜证'
      else if (phase === 'search') nextPhaseLabel = '进入讨论'
      else if (phase === 'discussion') {
        if (hasVotes) nextPhaseLabel = '进入投票'
        else nextPhaseLabel = isLastAct ? '进入揭晓并结束' : '进入揭晓'
      } else if (phase === 'voting') {
        nextPhaseLabel = isLastAct ? '进入揭晓并结束' : '进入揭晓'
      } else if (phase === 'reveal') {
        nextPhaseLabel = isLastAct ? '' : '进入下一幕'
      }
    }
    const canAdvance = isHost && isPlaying && !!nextPhaseLabel
    const hostPhaseDesc = buildHostPhaseDesc(phase, hasVotes, isLastAct)
    const phaseLabel = scriptUtil.phaseText(phase)
    const headerPhaseText = isFinished ? '游戏已结束' : phaseLabel
    const phaseBanner = buildPhaseBanner(roomView, hasVotes, isHost)

    this._loaded = true
    this.setData({
      loading: false,
      error: '',
      room: roomView,
      script: script,
      players: players,
      roles: roles,
      myRole: myRole,
      act: act,
      phaseLabel: phaseLabel,
      headerPhaseText: headerPhaseText,
      phaseBanner: phaseBanner,
      statusText: scriptUtil.ROOM_STATUS_TEXT[status] || status,
      isHost: isHost,
      isPlaying: isPlaying,
      isFinished: isFinished,
      isLastAct: isLastAct,
      tabs: tabs,
      activeTab: activeTab,
      search: search,
      searchTargets: searchTargets,
      canSearch: canSearch,
      searchTip: searchTip,
      clueScope: clueScope,
      clueGroups: clueGroups,
      clueTotal: clueTotal,
      votes: votes,
      votingOpen: votingOpen,
      voteNotice: voteNotice,
      revealVotes: revealVotes,
      revealNotice: revealNotice,
      ending: ending,
      hostGuide: hostGuide,
      hostTips: hostTips,
      hostPhaseDesc: hostPhaseDesc,
      nextPhaseLabel: nextPhaseLabel,
      canAdvance: canAdvance,
      taskDoneCount: taskDoneCount,
      version: data.version !== undefined && data.version !== null
        ? data.version
        : this.data.version
    })
  },

  refreshVotesView() {
    const votes = this.buildVotesView(this._votesRaw, this.data.roles, this.data.room)
    this.setData({ votes: votes })
  },

  switchTab(e) {
    const key = e.currentTarget.dataset.tab
    if (!key || key === this.data.activeTab) return
    const exists = (this.data.tabs || []).some((tab) => tab.key === key)
    if (!exists) return
    this.setData({ activeTab: key })
    if (typeof wx.pageScrollTo === 'function') {
      wx.pageScrollTo({ scrollTop: 0, duration: 0 })
    }
  },

  selectClueScope(e) {
    const scope = e.currentTarget.dataset.scope
    if (!scope || scope === this.data.clueScope) return
    const room = this.data.room || {}
    const clueGroups = this.buildClueGroups(scope, !!this.data.isPlaying, room.currentActNo || 0)
    this.setData({ clueScope: scope, clueGroups: clueGroups })
  },

  toggleTask(e) {
    if (this.data.acting) return
    const taskId = e.currentTarget.dataset.taskId
    const myRole = this.data.myRole
    if (!myRole) return
    const task = (myRole.tasks || []).find((item) => item.taskId === taskId)
    if (!task) return
    if (!this.data.isPlaying) {
      wx.showToast({ title: '游戏已结束，无法修改任务', icon: 'none' })
      return
    }
    this.setData({ acting: true })
    api.toggleScriptTask(this.data.id, taskId, !task.completed)
      .then((state) => {
        this.applyState(state)
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '任务更新失败', icon: 'none' })
        this.refreshSilently()
      })
      .finally(() => {
        this.setData({ acting: false })
      })
  },

  tapSearchTarget(e) {
    if (this.data.acting) return
    const name = e.currentTarget.dataset.name
    if (!name) return
    if (!this.data.isPlaying) {
      wx.showToast({ title: '游戏已结束，无法搜证', icon: 'none' })
      return
    }
    if (!this.data.canSearch) {
      wx.showToast({ title: this.data.searchTip || '当前阶段不能搜证', icon: 'none' })
      return
    }
    const target = this.data.searchTargets.find((item) => item.name === name)
    if (!target) return
    if (target.searched) {
      wx.showToast({ title: '这里已经搜不到新线索了', icon: 'none' })
      return
    }
    const search = this.data.search
    if (!search || search.pointsRemaining <= 0) {
      wx.showToast({ title: '本幕搜证次数已用完', icon: 'none' })
      return
    }
    wx.showModal({
      title: '搜查「' + name + '」',
      content: '将消耗 1 次搜证机会，当前本幕剩余 ' + search.pointsRemaining + ' 次。确认搜查吗？',
      confirmText: '搜查',
      success: (res) => {
        if (res.confirm) this.doSearch(name)
      }
    })
  },

  doSearch(name) {
    if (this.data.acting) return
    this.setData({ acting: true })
    api.searchScriptClue(this.data.id, name)
      .then((state) => {
        const result = state && state.searchResult
        this.applyState(state)
        if (result) {
          this.setData({
            clueDialogVisible: true,
            clueDialog: {
              searchId: result.searchId || '',
              clueId: result.clueId || '',
              title: result.title || '未命名线索',
              content: result.content || '',
              imageUrls: (Array.isArray(result.imageUrls) ? result.imageUrls : [])
                .map((url) => format.resolveImageUrl(url))
                .filter(Boolean),
              searchTarget: result.searchTarget || name,
              isShared: !!result.isShared
            }
          })
        }
        wx.showToast({ title: '搜证成功', icon: 'success' })
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '搜证失败', icon: 'none' })
        this.refreshSilently()
      })
      .finally(() => {
        this.setData({ acting: false })
      })
  },

  previewImages(urls, current) {
    if (!urls || !urls.length) return
    if (typeof wx.previewImage === 'function') {
      wx.previewImage({ current: current || urls[0], urls: urls })
    }
  },

  previewClueImage(e) {
    const key = e.currentTarget.dataset.key
    const index = Number(e.currentTarget.dataset.index) || 0
    const urls = (this._clueImageMap || {})[key] || []
    if (!urls.length) return
    const safeIndex = Math.min(Math.max(index, 0), urls.length - 1)
    this.previewImages(urls, urls[safeIndex])
  },

  previewDialogImage(e) {
    const dialog = this.data.clueDialog
    if (!dialog) return
    const urls = dialog.imageUrls || []
    if (!urls.length) return
    const index = Number(e.currentTarget.dataset.index) || 0
    const safeIndex = Math.min(Math.max(index, 0), urls.length - 1)
    this.previewImages(urls, urls[safeIndex])
  },

  closeClueDialog() {
    this.setData({ clueDialogVisible: false, clueDialog: null })
  },

  shareClue(e) {
    if (this.data.acting) return
    const searchId = e.currentTarget.dataset.searchId
    if (!searchId) return
    this.confirmShareClue(searchId, false)
  },

  shareClueDialog() {
    if (this.data.acting) return
    const dialog = this.data.clueDialog
    if (!dialog || !dialog.searchId || dialog.isShared) return
    this.confirmShareClue(dialog.searchId, true)
  },

  confirmShareClue(searchId, fromDialog) {
    if (!this.data.isPlaying) {
      wx.showToast({ title: '游戏已结束，无法公开线索', icon: 'none' })
      return
    }
    wx.showModal({
      title: '公开线索',
      content: '公开后房间内所有玩家都能看到这条线索，确认公开吗？',
      confirmText: '公开',
      success: (res) => {
        if (res.confirm) this.doShareClue(searchId, fromDialog)
      }
    })
  },

  doShareClue(searchId, fromDialog) {
    if (this.data.acting) return
    this.setData({ acting: true })
    api.shareScriptSearch(this.data.id, searchId)
      .then((state) => {
        this.applyState(state)
        if (fromDialog) this.setData({ 'clueDialog.isShared': true })
        wx.showToast({ title: '线索已公开', icon: 'success' })
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '公开失败', icon: 'none' })
        this.refreshSilently()
      })
      .finally(() => {
        this.setData({ acting: false })
      })
  },

  selectVoteOption(e) {
    if (!this.data.votingOpen) {
      wx.showToast({ title: this.data.voteNotice || '当前阶段不能投票', icon: 'none' })
      return
    }
    const voteId = e.currentTarget.dataset.voteId
    const value = e.currentTarget.dataset.value
    if (!voteId || value === undefined) return
    const vote = (this._votesRaw || []).find((item) => item.voteId === voteId)
    if (!vote) return
    const serverSelected = vote.mySubmitted
      ? (vote.myAbstained ? 'abstain' : (vote.myTargetCharacterId || ''))
      : ''
    this._voteDrafts = this._voteDrafts || {}
    if (value === serverSelected) delete this._voteDrafts[voteId]
    else this._voteDrafts[voteId] = value
    this.refreshVotesView()
  },

  submitVote(e) {
    if (this.data.acting) return
    const voteId = e.currentTarget.dataset.voteId
    const vote = (this.data.votes || []).find((item) => item.voteId === voteId)
    if (!vote) return
    if (!this.data.votingOpen) {
      wx.showToast({ title: this.data.voteNotice || '当前阶段不能投票', icon: 'none' })
      return
    }
    if (!vote.selected) {
      wx.showToast({ title: '请选择投票对象', icon: 'none' })
      return
    }
    if (vote.mySubmitted && !vote.changed) {
      wx.showToast({ title: '已提交，揭晓前可修改', icon: 'none' })
      return
    }
    this.setData({ acting: true })
    const target = vote.selected === 'abstain' ? null : vote.selected
    const isAbstain = vote.selected === 'abstain'
    api.voteScriptRoom(this.data.id, voteId, target)
      .then((state) => {
        this._voteDrafts = this._voteDrafts || {}
        delete this._voteDrafts[voteId]
        this.applyState(state)
        wx.showToast({ title: isAbstain ? '已提交弃权' : '投票已提交', icon: 'success' })
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '投票失败', icon: 'none' })
        this.refreshSilently()
      })
      .finally(() => {
        this.setData({ acting: false })
      })
  },

  openHostPanel() {
    if (!this.data.isHost || !this.data.room) return
    this.setData({ hostPanelVisible: true })
  },

  closeHostPanel() {
    this.setData({ hostPanelVisible: false })
  },

  stopPropagation() {},

  advancePhase() {
    if (this.data.acting) return
    if (!this.data.isHost || !this.data.canAdvance) return
    const room = this.data.room
    const label = this.data.nextPhaseLabel
    let content = '确认执行“' + label + '”吗？'
    if (room.phase === 'voting') {
      const votes = this.data.votes || []
      const pending = votes.some((vote) => vote.submittedCount < vote.totalPlayers)
      if (pending) {
        content = '还有玩家未提交投票，未投票玩家将视为弃权。确认进入揭晓' +
          (this.data.isLastAct ? '并结束游戏吗？' : '吗？')
      } else {
        content = '所有玩家已提交投票，确认进入揭晓' +
          (this.data.isLastAct ? '并结束游戏吗？' : '吗？')
      }
    } else if (room.phase === 'discussion' && !(this.data.votes || []).length) {
      content = this.data.isLastAct
        ? '本幕没有投票题，确认直接进入揭晓并结束游戏吗？'
        : '本幕没有投票题，确认直接进入揭晓吗？'
    } else if (room.phase === 'reveal') {
      content = '确认进入第 ' + ((room.currentActNo || 0) + 1) + ' 幕吗？'
    } else if (room.phase === 'reading') {
      content = '确认所有玩家已阅读完毕，进入搜证阶段吗？'
    } else if (room.phase === 'search') {
      content = '确认搜证阶段结束，进入讨论阶段吗？'
    } else if (room.phase === 'discussion') {
      content = '确认讨论结束，进入投票阶段吗？'
    }
    wx.showModal({
      title: label,
      content: content,
      confirmText: '确认',
      success: (res) => {
        if (res.confirm) this.doAdvance()
      }
    })
  },

  doAdvance() {
    if (this.data.acting) return
    this.setData({ acting: true })
    api.nextScriptPhase(this.data.id)
      .then((state) => {
        this.applyState(state)
        this.setData({ hostPanelVisible: false })
        wx.showToast({ title: '阶段已推进', icon: 'success' })
      })
      .catch((err) => {
        wx.showToast({ title: err.message || '操作失败', icon: 'none' })
        this.refreshSilently()
      })
      .finally(() => {
        this.setData({ acting: false })
      })
  },

  retryLoad() {
    this._navigated = false
    this._loaded = false
    this._pollErrorShown = false
    this.setData({ loading: true, error: '' })
    if (this._loginReady) this.startPolling()
    else this.initLogin()
  },

  goIndex() {
    wx.switchTab({ url: '/pages/script/index' })
  },

  onShareAppMessage() {
    const script = this.data.script
    if (script && script.id) {
      const payload = {
        title: '《' + script.title + '》剧本杀',
        path: '/pages/script/detail?id=' + script.id
      }
      if (script.coverUrl) payload.imageUrl = script.coverUrl
      return payload
    }
    return {
      title: '剧本杀 · 和好友一起入戏',
      path: '/pages/script/index'
    }
  }
})
