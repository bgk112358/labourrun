const format = require('./format')

const GAME_MODE_TEXT = {
  multi: '多人剧本',
  solo: '单人推理'
}

const DIFFICULTY_TEXT = {
  easy: '简单',
  medium: '中等',
  hard: '困难'
}

const ROOM_STATUS_TEXT = {
  waiting: '等待中',
  playing: '游戏中',
  finished: '已结束',
  dissolved: '已解散'
}

const PHASE_TEXT = {
  lobby: '大厅',
  reading: '阅读剧情',
  search: '搜证',
  discussion: '讨论',
  voting: '投票',
  reveal: '揭晓'
}

const QUESTION_TYPE_TEXT = {
  single: '单选题',
  multiple: '多选题',
  judge: '判断题'
}

function decorateScript(item) {
  const data = Object.assign({}, item)
  data.coverUrl = format.resolveImageUrl(item.coverUrl)
  data.difficultyText = DIFFICULTY_TEXT[item.difficulty] || item.difficulty || ''
  data.gameModeText = GAME_MODE_TEXT[item.gameMode] || item.gameMode || ''
  data.durationText = item.durationMinutes ? item.durationMinutes + '分钟' : ''
  if (item.gameMode === 'solo') {
    data.playerLabel = item.questionCount ? '单人推理 · ' + item.questionCount + '题' : '单人推理'
    const hasBest = item.myAttemptCount > 0 && item.myBestScore !== null && item.myBestScore !== undefined
    data.bestScoreText = hasBest ? '历史最高 ' + item.myBestScore + ' 分' : ''
  } else {
    const count = item.roleCount || item.maxPlayers || 0
    data.playerLabel = count ? count + '人本' : '多人本'
    data.bestScoreText = ''
  }
  data.tags = item.tags || []
  return data
}

function formatElapsed(seconds) {
  const total = Math.max(0, Math.floor(Number(seconds) || 0))
  if (total < 60) return '刚刚开始'
  const minutes = Math.floor(total / 60)
  const hours = Math.floor(minutes / 60)
  const mins = minutes % 60
  if (hours > 0) return '已进行 ' + hours + '小时' + mins + '分钟'
  return '已进行 ' + minutes + '分钟'
}

function resolveImageUrls(list) {
  return (Array.isArray(list) ? list : [])
    .map((url) => format.resolveImageUrl(url))
    .filter(Boolean)
}

function decorateSoloDetail(item) {
  const data = decorateScript(item)
  data.background = item.background || ''
  data.notice = item.notice || ''
  data.soloClues = (item.soloClues || []).map((clue, index) => ({
    id: clue.id,
    number: index + 1,
    title: clue.title || '线索',
    content: clue.content || '',
    imageUrls: resolveImageUrls(clue.imageUrls)
  }))
  data.questions = item.questions || []
  data.questionCount = item.questionCount || data.questions.length
  data.totalScore = item.totalScore || 0
  data.myBestScore = item.myBestScore
  data.myAttemptCount = item.myAttemptCount || 0
  data.hasAttempt = data.myAttemptCount > 0 &&
    data.myBestScore !== null && data.myBestScore !== undefined
  data.bestScoreText = data.hasAttempt
    ? data.myBestScore + ' / ' + data.totalScore + ' 分'
    : ''
  data.questionLabel = data.questionCount
    ? '共 ' + data.questionCount + ' 题 · 满分 ' + data.totalScore + ' 分'
    : ''
  return data
}

function decorateScriptDetail(item) {
  const data = decorateScript(item)
  data.background = item.background || ''
  data.notice = item.notice || ''
  data.roles = (item.roles || []).map((role) => Object.assign({}, role, {
    emoji: role.emoji || '🎭',
    avatarUrl: format.resolveImageUrl(role.avatarUrl)
  }))
  return data
}

function roomProgressText(item) {
  if (item.status === 'dissolved') return '房间已解散'
  if (item.status === 'finished') return '游戏已结束'
  if (item.status === 'waiting') return '等待开始'
  const phase = PHASE_TEXT[item.phase] || item.phase || ''
  if (item.currentActNo && item.totalActs) {
    return phase + ' · 第' + item.currentActNo + '/' + item.totalActs + '幕'
  }
  return phase
}

function decorateMyRoom(item) {
  const data = Object.assign({}, item)
  data.coverUrl = format.resolveImageUrl(item.coverUrl)
  data.statusText = ROOM_STATUS_TEXT[item.status] || item.status || ''
  data.phaseText = PHASE_TEXT[item.phase] || item.phase || ''
  data.progressText = roomProgressText(item)
  data.myRoleText = item.myRole && item.myRole.name
    ? (item.myRole.emoji || '🎭') + ' ' + item.myRole.name
    : '未选角'
  data.updatedText = format.formatDateTime(item.updatedAt || item.createdAt)
  return data
}

function phaseText(phase) {
  return PHASE_TEXT[phase] || phase || ''
}

module.exports = {
  GAME_MODE_TEXT,
  DIFFICULTY_TEXT,
  ROOM_STATUS_TEXT,
  PHASE_TEXT,
  QUESTION_TYPE_TEXT,
  formatElapsed,
  resolveImageUrls,
  decorateScript,
  decorateScriptDetail,
  decorateSoloDetail,
  decorateMyRoom,
  roomProgressText,
  phaseText
}
