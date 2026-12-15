const format = require('./format')

const CATEGORIES = [
  { id: 'all', name: '全部' },
  { id: '1', name: '体育' },
  { id: '2', name: '文娱' },
  { id: '3', name: '培训' },
  { id: '4', name: '志愿服务' }
]

function localISO(days, hour, minute) {
  const date = new Date()
  date.setDate(date.getDate() + days)
  date.setHours(hour || 9, minute || 0, 0, 0)
  const p = (n) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${p(date.getMonth() + 1)}-${p(date.getDate())}T${p(date.getHours())}:${p(date.getMinutes())}:00`
}

const FORMS = {
  a1: {
    formId: 'f1',
    version: 1,
    title: '报名信息',
    description: '请如实填写，用于活动组织与保险',
    fields: [
      { key: 'name', type: 'text', label: '姓名', placeholder: '请输入真实姓名', required: true, sort: 1 },
      { key: 'phone', type: 'phone', label: '手机号', placeholder: '请输入手机号', required: true, sort: 2 },
      { key: 'department', type: 'text', label: '部门/单位', placeholder: '请输入部门或单位', required: true, sort: 3 },
      {
        key: 'meal',
        type: 'radio',
        label: '用餐选择',
        required: true,
        sort: 4,
        options: [
          { label: '需要', value: 'yes' },
          { label: '不需要', value: 'no' }
        ]
      },
      { key: 'remark', type: 'textarea', label: '备注', placeholder: '如有特殊情况请说明', required: false, sort: 5 }
    ]
  },
  a2: {
    formId: 'f2',
    version: 1,
    title: '插花课报名',
    description: '名额有限，审核通过后请按时参加',
    fields: [
      { key: 'name', type: 'text', label: '姓名', placeholder: '请输入真实姓名', required: true, sort: 1 },
      { key: 'phone', type: 'phone', label: '手机号', placeholder: '请输入手机号', required: true, sort: 2 },
      {
        key: 'experience',
        type: 'select',
        label: '插花基础',
        required: true,
        sort: 3,
        options: [
          { label: '零基础', value: 'none' },
          { label: '有基础', value: 'basic' }
        ]
      },
      { key: 'agreement', type: 'agreement', label: '我已阅读并同意课程须知', required: true, sort: 4 }
    ]
  },
  a3: {
    formId: 'f3',
    version: 1,
    title: '志愿者报名',
    description: '报名后统一抽签，中签后短信通知',
    fields: [
      { key: 'name', type: 'text', label: '姓名', placeholder: '请输入真实姓名', required: true, sort: 1 },
      { key: 'phone', type: 'phone', label: '手机号', placeholder: '请输入手机号', required: true, sort: 2 },
      {
        key: 'serviceTime',
        type: 'radio',
        label: '服务时段',
        required: true,
        sort: 3,
        options: [
          { label: '上午 9:00-12:00', value: 'am' },
          { label: '下午 14:00-17:00', value: 'pm' }
        ]
      },
      { key: 'remark', type: 'textarea', label: '备注', placeholder: '可填写志愿服务经历', required: false, sort: 4 }
    ]
  },
  a4: {
    formId: 'f4',
    version: 1,
    title: '讲座报名',
    description: '请提前 15 分钟到场',
    fields: [
      { key: 'name', type: 'text', label: '姓名', placeholder: '请输入真实姓名', required: true, sort: 1 },
      { key: 'phone', type: 'phone', label: '手机号', placeholder: '请输入手机号', required: true, sort: 2 },
      { key: 'department', type: 'text', label: '部门/单位', placeholder: '请输入部门或单位', required: true, sort: 3 }
    ]
  }
}

const ACTIVITIES = [
  {
    id: 'a1',
    formId: 'f1',
    title: '2026 职工趣味运动会',
    subtitle: '全员参与 · 健康同行',
    categoryId: '1',
    categoryName: '体育',
    emoji: '🏃',
    theme: 'sport',
    status: 'published',
    displayStatus: 'signup_open',
    signupStartAt: localISO(-1, 9),
    signupEndAt: localISO(7, 18),
    startAt: localISO(10, 9),
    endAt: localISO(10, 17),
    locationName: '市体育中心',
    address: '工人路 18 号',
    quota: 120,
    approvedCount: 86,
    fee: 0,
    registrationMode: 'fcfs',
    waitlistEnabled: true,
    requireMemberNo: false,
    organizer: '市总工会',
    contactName: '李老师',
    contactPhone: '13800000000',
    checkin: { enabled: true, methods: ['qrcode'] },
    content:
      '<p>为丰富职工文化生活，增强团队凝聚力，市总工会举办 2026 年职工趣味运动会。</p><p>项目包括：拔河、旱地冰壶、趣味接力、同心鼓等。</p><p>请穿着运动服和运动鞋，提前 30 分钟到场签到。</p>',
    sessions: [
      { id: 's1', name: '上午场', startAt: localISO(10, 9), endAt: localISO(10, 12), quota: 60, approvedCount: 50, remaining: 10, status: 1 },
      { id: 's2', name: '下午场', startAt: localISO(10, 14), endAt: localISO(10, 17), quota: 60, approvedCount: 36, remaining: 24, status: 1 }
    ]
  },
  {
    id: 'a2',
    formId: 'f2',
    title: '周末插花体验课',
    subtitle: '把春天带回家',
    categoryId: '2',
    categoryName: '文娱',
    emoji: '🌸',
    theme: 'flower',
    status: 'published',
    displayStatus: 'waitlist_available',
    signupStartAt: localISO(-2, 9),
    signupEndAt: localISO(2, 18),
    startAt: localISO(5, 14),
    endAt: localISO(5, 16),
    locationName: '职工文化宫 3 楼',
    address: '文化路 6 号',
    quota: 30,
    approvedCount: 30,
    fee: 5000,
    registrationMode: 'audit',
    waitlistEnabled: true,
    requireMemberNo: true,
    organizer: '职工文化宫',
    contactName: '王老师',
    contactPhone: '13900000000',
    checkin: { enabled: true, methods: ['qrcode'] },
    content:
      '<p>零基础也能参加的插花体验课，花材和工具由主办方提供。</p><p>课程时长约 2 小时，完成作品可带走。</p>',
    sessions: []
  },
  {
    id: 'a3',
    formId: 'f3',
    title: '社区志愿服务：冬日送暖',
    subtitle: '一起把温暖送进社区',
    categoryId: '4',
    categoryName: '志愿服务',
    emoji: '🤝',
    theme: 'volunteer',
    status: 'published',
    displayStatus: 'signup_open',
    signupStartAt: localISO(-3, 9),
    signupEndAt: localISO(4, 18),
    startAt: localISO(12, 9),
    endAt: localISO(12, 17),
    locationName: '幸福社区服务中心',
    address: '幸福路 2 号',
    quota: 50,
    approvedCount: 50,
    fee: 0,
    registrationMode: 'lottery',
    waitlistEnabled: false,
    requireMemberNo: false,
    organizer: '市总工会志愿服务队',
    contactName: '张老师',
    contactPhone: '13700000000',
    checkin: { enabled: true, methods: ['qrcode'] },
    content:
      '<p>为社区独居老人送温暖，开展陪伴聊天、家电检修、健康测量等志愿服务。</p><p>报名截止后统一抽签，中签结果将在「我的报名」中展示。</p>',
    sessions: []
  },
  {
    id: 'a4',
    formId: 'f4',
    title: '职工健康讲座：颈椎养护',
    subtitle: '久坐族的自我修复',
    categoryId: '3',
    categoryName: '培训',
    emoji: '🧘',
    theme: 'lecture',
    status: 'published',
    displayStatus: 'signup_open',
    signupStartAt: localISO(-1, 9),
    signupEndAt: localISO(10, 18),
    startAt: localISO(15, 19),
    endAt: localISO(15, 20),
    locationName: '工会大厦 12 楼会议室',
    address: '中山路 9 号',
    quota: 80,
    approvedCount: 45,
    fee: 0,
    registrationMode: 'fcfs',
    waitlistEnabled: false,
    requireMemberNo: false,
    organizer: '市总工会',
    contactName: '陈老师',
    contactPhone: '13600000000',
    checkin: { enabled: true, methods: ['qrcode'] },
    content:
      '<p>邀请康复科医生讲解颈椎病的预防与日常养护，现场提供简单评估。</p><p>请提前 15 分钟到场。</p>',
    sessions: []
  }
]

function activityEnrich(activity) {
  const copy = Object.assign({}, activity)
  copy.startText = format.formatDate(activity.startAt)
  copy.startTimeText = format.formatDateTime(activity.startAt)
  copy.signupEndText = format.formatDate(activity.signupEndAt)
  copy.feeText = format.formatMoney(activity.fee)
  copy.modeText = format.modeText(activity.registrationMode)
  copy.displayStatusText = format.displayStatusText(activity.displayStatus)
  copy.progress = format.progressPercent(activity.approvedCount, activity.quota)
  copy.sessions = (activity.sessions || []).map((session) => {
    const item = Object.assign({}, session)
    item.startText = format.formatDateTime(session.startAt)
    item.endText = format.formatDateTime(session.endAt)
    item.remaining = Math.max(0, session.quota - session.approvedCount)
    return item
  })
  return copy
}

function loadUser() {
  const user = wx.getStorageSync('mock_user')
  if (user) return user
  const defaultUser = {
    id: 'u1',
    nickname: '微信用户',
    avatarUrl: '',
    phone: '',
    realName: '',
    memberNo: ''
  }
  wx.setStorageSync('mock_user', defaultUser)
  return defaultUser
}

function loadRegistrations() {
  const registrations = wx.getStorageSync('mock_registrations')
  if (Array.isArray(registrations) && registrations.length) return registrations

  const defaults = [
    {
      id: 'r1',
      registrationNo: 'M202612100001',
      activityId: 'a1',
      sessionId: 's1',
      sessionName: '上午场',
      status: 'approved',
      formSnapshot: Object.assign({}, FORMS.a1),
      formData: { name: '张三', phone: '13800000000', department: '综合办公室', meal: 'yes', remark: '' },
      submittedAt: localISO(-2, 10),
      checkinCode: 'A1-8899',
      auditRemark: ''
    },
    {
      id: 'r2',
      registrationNo: 'M202612100002',
      activityId: 'a2',
      sessionId: '',
      sessionName: '',
      status: 'pending',
      formSnapshot: Object.assign({}, FORMS.a2),
      formData: { name: '张三', phone: '13800000000', experience: 'none', agreement: true },
      submittedAt: localISO(-1, 15),
      checkinCode: '',
      auditRemark: ''
    },
    {
      id: 'r3',
      registrationNo: 'M202612100003',
      activityId: 'a4',
      sessionId: '',
      sessionName: '',
      status: 'checked_in',
      formSnapshot: Object.assign({}, FORMS.a4),
      formData: { name: '张三', phone: '13800000000', department: '综合办公室' },
      submittedAt: localISO(-3, 9),
      checkedInAt: localISO(-1, 18),
      checkinCode: 'A4-2026',
      auditRemark: ''
    }
  ]
  wx.setStorageSync('mock_registrations', defaults)
  return defaults
}

function saveRegistrations(registrations) {
  wx.setStorageSync('mock_registrations', registrations)
}

function delay(data, ms) {
  return new Promise((resolve) => {
    setTimeout(() => resolve(data), ms || 220)
  })
}

function enrichRegistration(registration) {
  const activity = ACTIVITIES.find((item) => item.id === registration.activityId)
  const copy = Object.assign({}, registration)
  copy.activityTitle = activity ? activity.title : '活动已删除'
  copy.activityEmoji = activity ? activity.emoji : '📋'
  copy.activityTheme = activity ? activity.theme : 'sport'
  copy.activityStartText = activity ? format.formatDateTime(activity.startAt) : ''
  copy.activityLocation = activity ? activity.locationName : ''
  copy.statusText = format.statusText(registration.status)
  copy.statusClass = format.statusClass(registration.status)
  copy.submittedText = format.formatDateTime(registration.submittedAt)
  copy.canCancel = ['pending', 'waitlisted', 'pending_payment', 'approved'].indexOf(registration.status) > -1
  return copy
}

function getMockCategories() {
  return delay(CATEGORIES.map((item) => Object.assign({}, item)))
}

function getMockActivities(params) {
  const query = params || {}
  let list = ACTIVITIES.filter((item) => item.status === 'published')
  if (query.categoryId && query.categoryId !== 'all') {
    list = list.filter((item) => item.categoryId === query.categoryId)
  }
  if (query.keyword) {
    const keyword = String(query.keyword).trim()
    list = list.filter((item) => item.title.indexOf(keyword) > -1)
  }
  const page = query.page || 1
  const pageSize = query.pageSize || 10
  const start = (page - 1) * pageSize
  const pageList = list.slice(start, start + pageSize).map(activityEnrich)
  return delay({
    list: pageList,
    page,
    pageSize,
    total: list.length,
    hasMore: start + pageSize < list.length
  })
}

function getMockActivity(id) {
  const activity = ACTIVITIES.find((item) => item.id === id)
  if (!activity) return Promise.reject(new Error('活动不存在'))
  const detail = activityEnrich(activity)
  detail.formId = activity.formId
  detail.registrationRule = {
    mode: activity.registrationMode,
    waitlistEnabled: activity.waitlistEnabled,
    requireMemberNo: activity.requireMemberNo,
    fee: activity.fee
  }
  return delay(detail)
}

function getMockForm(activityId) {
  const form = FORMS[activityId]
  if (!form) return Promise.reject(new Error('表单不存在'))
  return delay(Object.assign({}, form, { fields: form.fields.map((field) => Object.assign({}, field)) }))
}

function mockLogin() {
  const user = loadUser()
  wx.setStorageSync('token', 'mock-token')
  wx.setStorageSync('user', user)
  return delay({ token: 'mock-token', expiresIn: 7200, user })
}

function mockGetProfile() {
  return delay(loadUser())
}

function mockUpdateProfile(data) {
  const user = Object.assign({}, loadUser(), data)
  wx.setStorageSync('mock_user', user)
  wx.setStorageSync('user', user)
  return delay(user)
}

function mockBindPhone(phone) {
  return mockUpdateProfile({ phone: phone || '13800000000' })
}

function mockGetRegistrations(params) {
  const query = params || {}
  let list = loadRegistrations().slice()
  if (query.status && query.status !== 'all') {
    list = list.filter((item) => item.status === query.status)
  }
  if (query.activityId) {
    list = list.filter((item) => item.activityId === query.activityId)
  }
  list.sort((a, b) => String(b.submittedAt).localeCompare(String(a.submittedAt)))
  const page = query.page || 1
  const pageSize = query.pageSize || 20
  const start = (page - 1) * pageSize
  return delay({
    list: list.slice(start, start + pageSize).map(enrichRegistration),
    page,
    pageSize,
    total: list.length,
    hasMore: start + pageSize < list.length
  })
}

function mockGetRegistration(id) {
  const registration = loadRegistrations().find((item) => item.id === id)
  if (!registration) return Promise.reject(new Error('报名不存在'))
  return delay(enrichRegistration(registration))
}

function mockSubmitRegistration(activityId, payload) {
  const activity = ACTIVITIES.find((item) => item.id === activityId)
  if (!activity) return Promise.reject(new Error('活动不存在'))
  const form = FORMS[activityId]
  if (!form) return Promise.reject(new Error('表单不存在'))

  const current = loadRegistrations()
  if (current.some((item) => item.activityId === activityId && ['pending', 'approved', 'waitlisted', 'pending_payment', 'checked_in'].indexOf(item.status) > -1)) {
    return Promise.reject(new Error('请勿重复报名'))
  }

  const full = activity.approvedCount >= activity.quota
  if (full && activity.registrationMode !== 'lottery' && !activity.waitlistEnabled) {
    return Promise.reject(new Error('名额已满'))
  }

  let status = 'approved'
  if (activity.registrationMode === 'audit') status = 'pending'
  if (activity.registrationMode === 'lottery') status = 'entered'
  if (activity.fee > 0) status = 'pending_payment'
  if (full && activity.waitlistEnabled && activity.registrationMode !== 'lottery') status = 'waitlisted'

  const session = activity.sessions.find((item) => item.id === payload.sessionId)
  const registration = {
    id: 'r' + Date.now(),
    registrationNo: 'M' + Date.now(),
    activityId: activityId,
    sessionId: payload.sessionId || '',
    sessionName: session ? session.name : '',
    status: status,
    formSnapshot: Object.assign({}, form),
    formData: payload.formData || {},
    submittedAt: new Date().toISOString(),
    checkinCode: status === 'approved' ? activity.emoji + '-2026' : '',
    auditRemark: ''
  }
  current.unshift(registration)
  saveRegistrations(current)
  return delay(registration, 300)
}

function mockCancelRegistration(id) {
  const registrations = loadRegistrations()
  const index = registrations.findIndex((item) => item.id === id)
  if (index < 0) return Promise.reject(new Error('报名不存在'))
  registrations[index].status = 'cancelled'
  saveRegistrations(registrations)
  return delay(enrichRegistration(registrations[index]))
}

module.exports = {
  getMockCategories,
  getMockActivities,
  getMockActivity,
  getMockForm,
  mockLogin,
  mockGetProfile,
  mockUpdateProfile,
  mockBindPhone,
  mockGetRegistrations,
  mockGetRegistration,
  mockSubmitRegistration,
  mockCancelRegistration
}
