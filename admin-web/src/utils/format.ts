export function formatDateTime(value?: string | null): string {
  if (!value) return '-'
  return value.replace('T', ' ').slice(0, 16)
}

export function formatMoney(cents?: number | null): string {
  if (cents === null || cents === undefined) return '-'
  return (cents / 100).toFixed(2)
}

export const activityStatusText: Record<string, string> = {
  draft: '草稿',
  published: '已发布',
  offline: '已下架',
  cancelled: '已取消',
}

export const displayStatusText: Record<string, string> = {
  not_started: '未开始',
  signup_open: '报名中',
  full: '已满',
  waitlist_available: '可候补',
  signup_closed: '报名截止',
  ongoing: '进行中',
  finished: '已结束',
  cancelled: '已取消',
  draft: '草稿',
  offline: '已下架',
}

export const registrationStatusText: Record<string, string> = {
  pending: '待审核',
  entered: '待抽签',
  waitlisted: '候补中',
  pending_payment: '待支付',
  approved: '报名成功',
  rejected: '审核未通过',
  lost: '未中签',
  cancelled: '已取消',
  checked_in: '已签到',
}

export const modeText: Record<string, string> = {
  fcfs: '先到先得',
  audit: '审核制',
  lottery: '抽签制',
}

export const methodText: Record<string, string> = {
  qrcode: '扫码',
  location: '定位',
  code: '签到码',
  manual: '手动',
}

export const adminActivityStatusText: Record<string, string> = {
  preparing: '准备中',
  pending_publish: '待发布',
  published: '已发布',
  registration: '报名中',
  signup_closed: '截止报名',
  ongoing: '进行中',
  finished: '已结束',
  frozen: '已冻结',
  offline: '已下架',
  cancelled: '已取消',
}

export function adminActivityStatusType(status: string): string {
  if (status === 'registration') return 'success'
  if (status === 'published' || status === 'pending_publish') return 'primary'
  if (status === 'signup_closed') return 'warning'
  if (status === 'ongoing') return 'success'
  if (status === 'finished') return 'info'
  if (status === 'frozen' || status === 'cancelled') return 'danger'
  return 'info'
}
