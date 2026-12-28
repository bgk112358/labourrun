const format = require('./format')

const FILL_STATE_TEXT = {
  draft: '草稿',
  not_started: '未开始',
  open: '进行中',
  ended: '已结束',
  closed: '已停止'
}

const FILL_STATE_CLASS = {
  draft: 'gray',
  not_started: 'warn',
  open: 'success',
  ended: 'gray',
  closed: 'danger'
}

const QUESTION_TYPE_TEXT = {
  single: '单选题',
  multiple: '多选题',
  text: '单行填空',
  textarea: '多行文本'
}

function resolveState(item) {
  if (!item) return 'open'
  if (item.fillState) return item.fillState
  if (item.status === 'draft') return 'draft'
  if (item.status === 'closed') return 'closed'
  return 'open'
}

function ruleText(item) {
  const parts = [item.requireLogin ? '需登录' : '匿名可填']
  if (item.limitOnePerUser) parts.push('限填 1 次')
  return parts.join(' · ')
}

function timeText(item) {
  const state = resolveState(item)
  if (state === 'not_started' && item.startAt) {
    return '开始：' + format.formatDateTime(item.startAt)
  }
  if (state === 'ended' && item.endAt) {
    return '结束：' + format.formatDateTime(item.endAt)
  }
  if (item.endAt) return '截止：' + format.formatDateTime(item.endAt)
  if (item.startAt) return '开始：' + format.formatDateTime(item.startAt)
  return '长期有效'
}

function actionText(item, state) {
  if (item.mySubmitted) return '已填写'
  if (state === 'not_started') return '未开始'
  if (state === 'ended') return '已结束'
  if (state === 'closed') return '已停止'
  if (item.canSubmit === false) return '暂不可填'
  return '立即填写'
}

function decorateSurvey(item) {
  const data = Object.assign({}, item)
  const state = resolveState(data)
  const canSubmit = data.canSubmit !== undefined
    ? Boolean(data.canSubmit)
    : state === 'open' && !(data.limitOnePerUser && data.mySubmitted)
  data.fillState = state
  data.stateText = FILL_STATE_TEXT[state] || state
  data.stateClass = FILL_STATE_CLASS[state] || 'gray'
  data.ruleText = ruleText(data)
  data.timeText = timeText(data)
  data.actionText = actionText(data, state)
  data.canSubmit = canSubmit
  data.questionCount = data.questionCount || (data.questions ? data.questions.length : 0)
  return data
}

function decorateQuestion(question, index) {
  const options = (question.options || []).map((option) => ({
    key: option.key,
    label: option.label,
    checked: false
  }))
  return {
    id: question.id,
    questionType: question.questionType,
    title: question.title || '',
    description: question.description || '',
    required: Boolean(question.required),
    options: options,
    index: index + 1,
    typeText: QUESTION_TYPE_TEXT[question.questionType] || question.questionType,
    selectedKey: '',
    textValue: ''
  }
}

function decorateDetail(data) {
  const survey = decorateSurvey(data)
  survey.questions = (data.questions || []).map(decorateQuestion)
  survey.questionCount = survey.questions.length
  return survey
}

function readonlyInfo(survey) {
  if (!survey) return { title: '问卷不可用', desc: '请稍后再试' }
  if (survey.hasSubmitted) {
    return {
      title: '您已提交过该问卷',
      desc: survey.limitOnePerUser
        ? '该问卷每人限填 1 次，感谢您的参与。'
        : '感谢您的参与，您的回答已记录。'
    }
  }
  if (survey.fillState === 'not_started') {
    return {
      title: '问卷尚未开始',
      desc: survey.startAt
        ? '开始时间：' + format.formatDateTime(survey.startAt) + '，请到时间后再来填写。'
        : '请稍后再来填写。'
    }
  }
  if (survey.fillState === 'ended') {
    return {
      title: '问卷已结束',
      desc: survey.endAt
        ? '结束时间：' + format.formatDateTime(survey.endAt) + '，感谢关注。'
        : '该问卷收集已结束，感谢关注。'
    }
  }
  if (survey.fillState === 'closed') {
    return { title: '问卷已停止收集', desc: '该问卷已停止收集，感谢关注。' }
  }
  return { title: '当前不可填写', desc: '请稍后再试。' }
}

module.exports = {
  FILL_STATE_TEXT,
  FILL_STATE_CLASS,
  QUESTION_TYPE_TEXT,
  resolveState,
  ruleText,
  timeText,
  decorateSurvey,
  decorateDetail,
  readonlyInfo
}
