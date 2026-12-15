export interface AdminProfile {
  id: string
  username: string
  realName?: string | null
  phone?: string | null
  status: string
  mustChangePassword: boolean
  roles: { id: string; name: string; code: string }[]
  permissions: string[]
  dataScope: string
  lastLoginAt?: string | null
  createdAt: string
}

export interface LoginResult {
  token: string
  expiresIn: number
  admin: AdminProfile
}

export interface DashboardStats {
  todayRegistrations: number
  todayApproved: number
  todayPaidAmount: number
  todayCheckins: number
  pendingAudits: number
  pendingRefunds: number
  ongoingActivities: number
  totals: {
    activities: number
    publishedActivities: number
    users: number
    registrations: number
  }
  trend: {
    date: string
    registrations: number
    checkins: number
    paidAmount: number
  }[]
  statusDistribution: Record<string, number>
  activityRanking: {
    id: string
    title: string
    registrationCount: number
    approvedCount: number
    quota: number | null
    startAt?: string | null
  }[]
  todo: {
    type: string
    title: string
    count: number
    path: string
  }[]
}

export interface Category {
  id: string
  name: string
  iconUrl?: string | null
}

export interface ActivityListItem {
  id: string
  title: string
  coverUrl: string
  category: { id: string; name: string }
  status: string
  adminStatus: string
  adminStatusText: string
  displayStatus: string
  registrationMode: string
  fee: number
  quota: number | null
  approvedCount: number
  remaining: number | null
  signupStartAt: string
  signupEndAt: string
  startAt: string
  endAt: string
  locationName: string
  hasSessions: boolean
  sessionCount: number
  requireMemberNo: boolean
  publishedAt?: string | null
  createdBy: { id: string; name: string }
  createdAt: string
  updatedAt: string
}

export interface SessionInfo {
  id: string
  activityId: string
  name: string
  startAt: string
  endAt: string
  locationName?: string | null
  address?: string | null
  latitude?: number | null
  longitude?: number | null
  quota: number
  approvedCount: number
  remaining: number
  sort: number
  status: number
  registrationStatus: string
  coordinateSystem?: string
}

export interface ActivityDetail extends ActivityListItem {
  subtitle?: string | null
  images: string[]
  categoryId: string
  summary?: string | null
  content?: string | null
  organizer?: string | null
  contactName?: string | null
  contactPhone?: string | null
  location: {
    name: string
    address?: string | null
    latitude?: number | null
    longitude?: number | null
    coordinateSystem?: string
  }
  waitlistEnabled: boolean
  pendingOccupiesQuota: boolean
  paymentTimeoutMinutes: number
  refundPolicy?: Record<string, unknown> | null
  checkin: {
    enabled: boolean
    methods: string[]
    beforeMinutes: number
    afterMinutes: number
    radius?: number | null
  }
  remindBeforeMinutes: number
  share: { title?: string | null; imageUrl?: string | null }
  sort: number
  viewCount: number
  form?: { id: string; version: number; status: string } | null
  sessions: SessionInfo[]
  stats: Record<string, number>
  actions: Record<string, boolean>
  version: number
}

export interface FormField {
  id?: string | null
  key: string
  type: string
  label: string
  placeholder?: string | null
  required: boolean
  options?: { label: string; value: string }[] | null
  defaultValue?: string | null
  validation?: Record<string, unknown> | null
  helpText?: string | null
  sort: number
  conditional?: Record<string, unknown> | null
  status?: number
}

export interface FormInfo {
  formId: string | null
  activityId: string
  title: string
  description?: string | null
  version: number
  status: string
  publishedVersion?: number | null
  hasDraft?: boolean
  fields: FormField[]
  publishedAt?: string | null
  updatedAt?: string | null
}

export interface RegistrationListItem {
  id: string
  registrationNo: string
  displayName?: string | null
  displayPhone?: string | null
  user: { id: string; nickname?: string | null; phoneMasked?: string | null }
  activity: { id: string; title: string }
  session?: { id: string; name: string } | null
  status: string
  statusText: string
  paymentStatus: string
  checkinStatus: string
  waitlistNo?: number | null
  lotteryResult: string
  submittedAt: string
  createdAt: string
}

export interface RegistrationDetail {
  id: string
  registrationNo: string
  displayName?: string | null
  displayPhone?: string | null
  user: {
    id: string
    nickname?: string | null
    avatarUrl?: string | null
    phone?: string | null
    realName?: string | null
    memberNo?: string | null
    status: string
  }
  activity: {
    id: string
    title: string
    coverUrl?: string
    startAt?: string
    endAt?: string
    signupEndAt?: string
    locationName?: string
  }
  session?: { id: string; name: string; startAt?: string; endAt?: string; locationName?: string } | null
  status: string
  statusText: string
  paymentStatus: string
  checkinStatus: string
  formSnapshot?: { fields?: FormField[] } | Record<string, unknown> | null
  formData?: Record<string, unknown> | null
  memberNoSnapshot?: string | null
  auditRemark?: string | null
  auditRecords: { id: string; action: string; operator?: { id?: string; name?: string } | null; remark?: string | null; createdAt: string }[]
  payment?: { orderNo: string; amount: number; status: string; expireAt?: string; paidAt?: string | null } | null
  checkin?: { checkInId: string; method: string; checkedInAt: string; operator?: { id?: string; name?: string } | null; distanceM?: number | null } | null
  actions: Record<string, boolean>
  source: string
  submittedAt: string
  createdAt: string
  updatedAt: string
}

export interface CheckinItem {
  id: string
  registrationId: string
  user: { id: string; nickname?: string | null; phoneMasked?: string | null }
  activity: { id: string; title: string }
  session?: { id: string; name: string } | null
  method: string
  checkedInAt: string
  operator?: { id?: string; name?: string } | null
  distanceM?: number | null
}

export interface CheckinStats {
  activityId: string
  approvedCount: number
  checkedInCount: number
  checkinRate: number
  byMethod: Record<string, number>
  bySession: { sessionId: string; name: string; checkedInCount: number }[]
}

export interface PageResult<T> {
  list: T[]
  page: number
  pageSize: number
  total: number
}

export interface BlacklistMatch {
  id: string
  type: 'phone' | 'name' | string
  value: string
  reason?: string | null
}

export interface AdminUserItem {
  id: string
  nickname?: string | null
  realName?: string | null
  phone?: string | null
  memberNo?: string | null
  status: string
  phones: string[]
  names: string[]
  registrationCount: number
  latestRegistrationAt?: string | null
  blacklisted: boolean
  blacklistMatches: BlacklistMatch[]
  createdAt: string
}

export interface RegistrationReportFormField {
  key: string
  label: string
  type: string
  options?: { label: string; value: string }[] | null
  sort: number
}

export interface RegistrationReportSession {
  id: string
  name: string
  startAt?: string | null
  endAt?: string | null
  locationName?: string | null
  sort?: number
  status?: number
}

export interface RegistrationReportRow {
  id: string
  registrationNo: string
  displayName?: string | null
  displayPhone?: string | null
  memberNo?: string | null
  sessionId?: string | null
  sessionName?: string | null
  status: string
  statusText: string
  source: string
  submittedAt?: string | null
  auditRemark?: string | null
  auditedAt?: string | null
  paymentStatus: string
  paymentAmount?: number | null
  paidAt?: string | null
  checkinStatus: string
  checkedInAt?: string | null
  checkinMethod?: string | null
  waitlistNo?: number | null
  lotteryResult: string
  cancelledAt?: string | null
  cancelReason?: string | null
  formVersion?: number | null
  formData: Record<string, unknown>
}

export interface RegistrationReport {
  activity: {
    id: string
    title: string
    subtitle?: string | null
    categoryName?: string | null
    startAt?: string | null
    endAt?: string | null
    signupStartAt?: string | null
    signupEndAt?: string | null
    locationName?: string | null
    registrationMode: string
    fee: number
    quota: number | null
    occupiedCount: number
    remaining: number | null
    waitlistEnabled: boolean
    checkinEnabled: boolean
    hasSessions: boolean
    sessions: RegistrationReportSession[]
    formVersions: number[]
  }
  summary: {
    total: number
    statusCounts: Record<string, number>
    checkedInCount: number
    paidCount: number
    paidAmount: number
    refundedAmount: number
  }
  formFields: RegistrationReportFormField[]
  rows: RegistrationReportRow[]
  generatedAt: string
  generatedBy: string
}

export interface AdminUserRegistration {
  id: string
  registrationNo: string
  activityId: string
  activityTitle?: string | null
  sessionId?: string | null
  sessionName?: string | null
  displayName?: string | null
  displayPhone?: string | null
  status: string
  statusText: string
  submittedAt?: string | null
}

export interface AdminUserDetail extends AdminUserItem {
  registrations: AdminUserRegistration[]
}

export interface BlacklistEntry {
  id: string
  type: 'phone' | 'name' | string
  value: string
  reason?: string | null
  status: number
  createdBy?: { id?: string | null; name?: string | null } | null
  createdAt: string
}

export interface CoverUploadResult {
  url: string
  width: number
  height: number
  size: number
}

export interface AdminAccount {
  id: string
  username: string
  realName?: string | null
  phone?: string | null
  status: string
  roles: { id: string; name: string; code: string }[]
  roleCodes: string[]
  lastLoginAt?: string | null
  createdAt: string
}

export interface ContentBanner {
  id: string
  imageUrl: string
  linkType: 'none' | 'activity' | 'url' | string
  linkValue?: string | null
  sort: number
  status: number
  startAt?: string | null
  endAt?: string | null
  createdAt?: string | null
  updatedAt?: string | null
}

export interface ContentNotice {
  id: string
  title: string
  content: string
  type: 'popup' | 'scroll' | string
  sort: number
  status: number
  publishedAt?: string | null
  createdAt?: string | null
  updatedAt?: string | null
}

export interface ActivityStaffAdmin {
  id: string
  username: string
  realName?: string | null
  phone?: string | null
  status: string
  roleCodes: string[]
}

export interface ActivityStaffAssignment {
  adminId: string
  staffRole: 'manager' | 'checkin' | string
  staffRoleText?: string
  admin?: ActivityStaffAdmin | null
}

export interface ActivityStaffResponse {
  activityId: string
  admins: ActivityStaffAdmin[]
  staff: ActivityStaffAssignment[]
}

export interface LotteryBucket {
  sessionId?: string | null
  sessionName: string
  quota: number | null
  occupiedCount: number
  remainingQuota: number | null
  enteredCount: number
  wonCount: number
  lostCount: number
  canDraw: boolean
}

export interface LotteryDrawRecord {
  id: string
  activityId: string
  sessionId?: string | null
  drawNo: number
  quota: number
  participantCount: number
  winnerCount: number
  randomSeedHash?: string | null
  status: string
  drawnBy: string
  drawnAt?: string | null
}

export interface LotteryState {
  activity: {
    id: string
    title: string
    registrationMode: string
    signupEndAt?: string | null
    hasSessions: boolean
    canDrawAny: boolean
  }
  buckets: LotteryBucket[]
  draws: LotteryDrawRecord[]
}

export interface OperationLogItem {
  id: string
  operatorType: string
  operator?: { id: string; username: string; name: string } | null
  action: string
  targetType?: string | null
  targetId?: string | null
  detail?: Record<string, unknown> | null
  ip?: string | null
  userAgent?: string | null
  createdAt?: string | null
}
