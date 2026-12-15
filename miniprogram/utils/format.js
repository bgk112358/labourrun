const config = require('../config')

const STATUS_TEXT = {
  pending: '待审核',
  entered: '待抽签',
  waitlisted: '候补中',
  pending_payment: '待支付',
  approved: '报名成功',
  rejected: '审核未通过',
  lost: '未中签',
  cancelled: '已取消',
  checked_in: '已签到'
}

const STATUS_CLASS = {
  pending: 'warn',
  entered: 'blue',
  waitlisted: 'warn',
  pending_payment: 'warn',
  approved: 'success',
  rejected: 'danger',
  lost: 'gray',
  cancelled: 'gray',
  checked_in: 'success'
}

const MODE_TEXT = {
  fcfs: '先到先得',
  audit: '审核制',
  lottery: '抽签制'
}

const DISPLAY_STATUS_TEXT = {
  not_started: '未开始',
  signup_open: '报名中',
  full: '已满',
  waitlist_available: '可候补',
  signup_closed: '报名截止',
  ongoing: '进行中',
  finished: '已结束',
  cancelled: '已取消',
  draft: '草稿',
  offline: '已下架'
}

function pad(num) {
  return String(num).padStart(2, '0')
}

function parseDate(value) {
  if (!value) return null
  if (value instanceof Date) return value
  const normalized = String(value).replace(/-/g, '/').replace('T', ' ')
  const date = new Date(normalized)
  return isNaN(date.getTime()) ? null : date
}

function formatDate(value) {
  const date = parseDate(value)
  if (!date) return ''
  return `${date.getMonth() + 1}月${date.getDate()}日`
}

function formatDateTime(value) {
  const date = parseDate(value)
  if (!date) return ''
  return `${date.getMonth() + 1}月${date.getDate()}日 ${pad(date.getHours())}:${pad(date.getMinutes())}`
}

function formatMoney(cents) {
  if (cents === null || cents === undefined) return ''
  if (cents === 0) return '免费'
  const amount = cents / 100
  return amount % 1 === 0 ? `¥${amount}` : `¥${amount.toFixed(2)}`
}

function resolveImageUrl(value) {
  if (!value) return ''
  if (/^https?:\/\//i.test(value)) return value
  const origin = config.baseUrl.replace(/\/api\/v1\/?$/, '')
  if (value.charAt(0) === '/') return origin + value
  return origin + '/' + value
}

function statusText(status) {
  return STATUS_TEXT[status] || status || ''
}

function statusClass(status) {
  return STATUS_CLASS[status] || 'gray'
}

function modeText(mode) {
  return MODE_TEXT[mode] || ''
}

function displayStatusText(status) {
  return DISPLAY_STATUS_TEXT[status] || status || ''
}

function progressPercent(approved, quota) {
  if (!quota) return 0
  return Math.min(100, Math.round((approved / quota) * 100))
}

const THEME_BY_CATEGORY = {
  '1': { theme: 'sport', emoji: '🏃' },
  '2': { theme: 'flower', emoji: '🌸' },
  '3': { theme: 'lecture', emoji: '🧘' },
  '4': { theme: 'volunteer', emoji: '🤝' }
}

function themeForCategory(categoryId, categoryName) {
  const item = THEME_BY_CATEGORY[String(categoryId || '')]
  if (item) return item
  if (categoryName === '体育') return { theme: 'sport', emoji: '🏃' }
  if (categoryName === '文娱') return { theme: 'flower', emoji: '🌸' }
  if (categoryName === '培训') return { theme: 'lecture', emoji: '🧘' }
  if (categoryName === '志愿服务') return { theme: 'volunteer', emoji: '🤝' }
  return { theme: 'sport', emoji: '📋' }
}

module.exports = {
  formatDate,
  formatDateTime,
  formatMoney,
  statusText,
  statusClass,
  modeText,
  displayStatusText,
  progressPercent,
  themeForCategory,
  resolveImageUrl
}
