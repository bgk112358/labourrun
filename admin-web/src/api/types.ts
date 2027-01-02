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
  submitListVisibility?: string
  submitDisplayTiming?: string
  submitDisplayContent?: string | null
  submitDisplayImages?: string[]
  registrationNotice?: string | null
  maxRegistrationsPerUser?: number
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
  formId?: string | null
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
  remindEnabled?: boolean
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
  activityId?: string | null
  title: string
  description?: string | null
  version: number
  status: string
  isDefault?: boolean
  publishedVersion?: number | null
  hasDraft?: boolean
  fields: FormField[]
  publishedAt?: string | null
  updatedAt?: string | null
}

export interface RegistrationListItem {
  id: string
  registrationNo: string
  batchId?: string | null
  batchSize?: number
  batchFirst?: boolean
  batchLast?: boolean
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
  openidMask?: string | null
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

export interface SurveyOption {
  key: string
  label: string
  count?: number
  percent?: number
}

export interface SurveyTextAnswer {
  responseId?: string
  text: string
  submittedAt?: string | null
}

export interface SurveyQuestionItem {
  id?: string
  questionType: string
  questionTypeText?: string
  title: string
  description?: string | null
  required: boolean
  options?: SurveyOption[] | null
  sortOrder?: number
  answeredCount?: number
  textCount?: number
  textAnswers?: SurveyTextAnswer[]
}

export interface SurveyListItem {
  id: string
  title: string
  description?: string | null
  status: string
  fillState: string
  requireLogin: boolean
  limitOnePerUser: boolean
  startAt?: string | null
  endAt?: string | null
  publishedAt?: string | null
  questionCount: number
  responseCount: number
  createdAt?: string | null
  updatedAt?: string | null
}

export interface SurveyDetail extends SurveyListItem {
  questions: SurveyQuestionItem[]
  canEdit: boolean
  canEditQuestions: boolean
}

export interface SurveyStats {
  survey: SurveyListItem
  responseCount: number
  questionCount: number
  questions: SurveyQuestionItem[]
}

export interface SurveyResponseAnswer {
  questionId: string
  questionTitle: string
  questionType: string
  selectedKeys: string[]
  selectedLabels: string[]
  text?: string | null
}

export interface SurveyResponseItem {
  id: string
  submittedAt?: string | null
  respondentName: string
  isAnonymous: boolean
  phoneMasked?: string | null
  answers: SurveyResponseAnswer[]
}

export interface SurveyResponseList {
  list: SurveyResponseItem[]
  page: number
  pageSize: number
  total: number
  questions: SurveyQuestionItem[]
}

export interface ScriptPublicRoomSetting {
  publicRoomEnabled: boolean
  updatedAt?: string | null
}

export interface ScriptListItem {
  id: string
  gameMode: 'multi' | 'solo' | string
  title: string
  subtitle?: string | null
  coverUrl?: string | null
  author?: string | null
  difficulty: 'easy' | 'medium' | 'hard' | string
  durationMinutes: number
  minPlayers: number
  maxPlayers: number
  tags: string[]
  summary: string
  background?: string | null
  notice?: string | null
  searchPointsPerAct: number
  truthContent?: string | null
  hostGuide?: string | null
  status: 'draft' | 'published' | 'offline' | string
  sortOrder: number
  publishedAt?: string | null
  createdAt?: string | null
  updatedAt?: string | null
  roleCount: number
  questionCount: number
}

export interface ScriptRoleActInfo {
  actNo: number
  content: string
}

export interface ScriptRoleInfo {
  id?: string
  key: string
  name: string
  emoji?: string | null
  avatarUrl?: string | null
  publicProfile: string
  isAnswer: boolean
  sortOrder: number
  actContents: ScriptRoleActInfo[]
}

export interface ScriptActInfo {
  id?: string
  actNo: number
  title: string
  publicContent: string
  hostTips?: string | null
}

export interface ScriptClueInfo {
  id?: string
  actNo: number
  clueType: 'public' | 'searchable' | 'private' | string
  characterId?: string | null
  characterKey?: string | null
  title: string
  content: string
  imageUrls: string[]
  searchTarget?: string | null
  searchLimit: number
  sortOrder: number
}

export interface ScriptTaskInfo {
  id?: string
  actNo: number
  characterId?: string | null
  characterKey?: string | null
  title: string
  description?: string | null
  sortOrder: number
}

export interface ScriptVoteInfo {
  id?: string
  actNo: number
  title: string
  description?: string | null
  allowAbstain: boolean
  isCulpritVote: boolean
  sortOrder: number
}

export interface ScriptEndingInfo {
  id?: string
  endingType: 'correct' | 'wrong' | string
  title: string
  content: string
}

export interface ScriptSoloClueInfo {
  id?: string
  title: string
  content: string
  imageUrls: string[]
  sortOrder: number
}

export interface ScriptSoloOptionInfo {
  key: string
  text: string
}

export interface ScriptSoloQuestionInfo {
  id?: string
  questionType: 'single' | 'multiple' | 'judge' | string
  prompt: string
  options: ScriptSoloOptionInfo[]
  correctAnswer: string | string[]
  explanation: string
  score: number
  sortOrder: number
}

export interface ScriptDetail extends ScriptListItem {
  roles: ScriptRoleInfo[]
  acts: ScriptActInfo[]
  clues: ScriptClueInfo[]
  tasks: ScriptTaskInfo[]
  votes: ScriptVoteInfo[]
  endings: ScriptEndingInfo[]
  soloClues: ScriptSoloClueInfo[]
  soloQuestions: ScriptSoloQuestionInfo[]
}

export interface ScriptRoomHost {
  id: string
  nickname: string
  realName?: string | null
  avatarUrl?: string | null
}

export interface ScriptRoomListItem {
  id: string
  roomCode: string
  scriptId: string
  scriptTitle: string
  coverUrl?: string | null
  status: 'waiting' | 'playing' | 'finished' | 'dissolved' | string
  phase: 'lobby' | 'reading' | 'search' | 'discussion' | 'voting' | 'reveal' | string
  currentActNo: number
  totalActs: number
  playerCount: number
  roleCount: number
  host?: ScriptRoomHost | null
  isPublic?: boolean
  startedAt?: string | null
  finishedAt?: string | null
  lastActiveAt?: string | null
  createdAt?: string | null
  expiresAt?: string | null
  remainingSeconds?: number
  updatedAt?: string | null
}

export interface ScriptRoomPlayerInfo {
  id: string
  userId: string
  nickname: string
  realName?: string | null
  avatarUrl?: string | null
  characterId?: string | null
  characterName?: string | null
  isHost: boolean
  status: string
  joinedAt?: string | null
  leftAt?: string | null
  lastSeenAt?: string | null
}

export interface ScriptRoomSearchInfo {
  id: string
  actNo: number
  userId: string
  nickname: string
  characterName?: string | null
  clueId: string
  clueTitle?: string | null
  clueContent?: string | null
  searchTarget: string
  isShared: boolean
  createdAt?: string | null
}

export interface ScriptRoomVoteCount {
  characterId: string
  characterName: string
  votes: number
}

export interface ScriptRoomVoteDetail {
  userId: string
  nickname: string
  targetCharacterId?: string | null
  targetCharacterName?: string | null
  abstain: boolean
  updatedAt?: string | null
}

export interface ScriptRoomVoteResult {
  voteId: string
  actNo?: number | null
  title: string
  description?: string | null
  isCulpritVote: boolean
  totalPlayers: number
  submittedCount: number
  abstainCount: number
  notVotedCount: number
  counts: ScriptRoomVoteCount[]
  details: ScriptRoomVoteDetail[]
}

export interface ScriptRoomEndingResult {
  resultType: 'correct' | 'wrong' | string
  endingTitle?: string | null
  endingContent?: string | null
  truthContent?: string | null
}

export interface ScriptRoomDetail {
  id: string
  roomCode: string
  scriptId: string
  scriptTitle: string
  coverUrl?: string | null
  status: string
  phase: string
  currentActNo: number
  totalActs: number
  version: number
  host?: ScriptRoomHost | null
  playerCount: number
  roleCount: number
  roles: { id: string; name: string; emoji?: string | null; isAnswer: boolean }[]
  acts: { actNo: number; title: string }[]
  players: ScriptRoomPlayerInfo[]
  searches: ScriptRoomSearchInfo[]
  votes: ScriptRoomVoteResult[]
  result?: ScriptRoomEndingResult | null
  isPublic?: boolean
  startedAt?: string | null
  finishedAt?: string | null
  lastActiveAt?: string | null
  createdAt?: string | null
  expiresAt?: string | null
  remainingSeconds?: number
  updatedAt?: string | null
}

export interface MessageTemplateInfo {
  code: string
  name: string
  templateId: string
  enabled: boolean
  effectiveTemplateId: string
  configured: boolean
  fields: Record<string, string>
}

export interface MessageRecipientUser {
  userId: string
  displayNames: string[]
  nickname: string
  registrationCount: number
  subscribed: boolean
}

export interface MessageRecipientSummary {
  activityId: string
  sessionId?: string | null
  statuses: string[]
  registrationCount: number
  userCount: number
  subscribedUserCount: number
  unsubscribedUserCount: number
  templateConfigured: boolean
  users?: MessageRecipientUser[]
}

export interface MessagePushResult {
  batchId: string
  registrationCount: number
  totalUsers: number
  successCount: number
  failedCount: number
  unsubscribedCount: number
  templateId: string
}

export interface MessageRecordItem {
  id: string
  activityId?: string | null
  activityTitle: string
  sessionId?: string | null
  messageType: string
  messageTypeText: string
  templateCode: string
  templateId: string
  status: string
  statusText: string
  errorCode?: string | null
  errorMsg?: string | null
  createdAt?: string | null
  sentAt?: string | null
  operatorName?: string | null
  user: {
    id: string
    nickname?: string | null
    realName?: string | null
  }
}

export interface RelayListItem {
  id: string
  title: string
  description?: string | null
  remarkExample?: string | null
  visible: boolean
  status: string
  isOpen: boolean
  capacity: number
  phoneRequired: boolean
  activityTime?: string | null
  confirmedCount: number
  waitlistCount: number
  entryCount: number
  isFull: boolean
  sort: number
  createdAt?: string | null
  updatedAt?: string | null
}

export interface RelayEntryItem {
  id: string
  order: number
  orderText: string
  seq: number
  status: string
  statusText: string
  userId?: string | null
  nickname: string
  avatarUrl?: string | null
  remark: string
  phone?: string | null
  isMine: boolean
  createdAt?: string | null
  updatedAt?: string | null
}

export interface RelayActionResult {
  entryId?: string
  status?: string
  statusText?: string
  deleted?: boolean
  promotedCount?: number
  promotedEntryIds?: string[]
}

export interface RelayDetail extends RelayListItem {
  entries: RelayEntryItem[]
  result?: RelayActionResult
}

export interface PersonalityDistributionItem {
  typeCode: string
  typeName: string
  emoji?: string
  count: number
}

export interface PersonalityRecordItem {
  id: string
  userId: string
  nickname: string
  realName?: string | null
  phone?: string | null
  typeCode: string
  typeName: string
  typeEmoji?: string
  summary?: string | null
  durationSeconds?: number | null
  completedAt?: string | null
}

export interface PersonalityRecordsResponse {
  list: PersonalityRecordItem[]
  page: number
  pageSize: number
  total: number
  stats: {
    totalResults: number
    totalUsers: number
    distribution: PersonalityDistributionItem[]
    topType?: PersonalityDistributionItem | null
  }
}

export interface PersonalityDimension {
  key: string
  left: string
  leftName: string
  right: string
  rightName: string
  leftCount: number
  rightCount: number
  leftPercent: number
  rightPercent: number
  preferred: string
  preferredPercent: number
  total: number
  strength: string
}

export interface PersonalityResultDetail {
  id: string
  typeCode: string
  typeName: string
  typeEmoji?: string
  summary?: string | null
  description?: string | null
  traits?: string | null
  strengths?: string | null
  growth?: string | null
  workStyle?: string | null
  relations?: string | null
  careers?: string | null
  dimensions: PersonalityDimension[]
  completedAt?: string | null
  durationSeconds?: number | null
}

export interface PersonalityAnswerDetail {
  questionId: string
  seq: number
  question: string
  answer: string
  answerText: string
  dimension: string
}

export interface PersonalityRecordDetail {
  record: PersonalityRecordItem
  result: PersonalityResultDetail
  answers: PersonalityAnswerDetail[]
}

export interface PersonalityTypeItem {
  code: string
  name: string
  emoji?: string
  summary?: string | null
  description?: string | null
  traits?: string | null
  strengths?: string | null
  growth?: string | null
  workStyle?: string | null
  relations?: string | null
  careers?: string | null
  updatedAt?: string | null
}

export interface PersonalityQuestionItem {
  id: string
  seq: number
  question: string
  optionA: string
  optionB: string
}

export interface ThinkingTrainingRecordItem {
  id: string
  userId: string
  nickname: string
  realName?: string | null
  phone?: string | null
  level: string
  levelText: string
  durationSeconds: number
  createdAt?: string | null
}

export interface ThinkingRecordsResponse {
  list: ThinkingTrainingRecordItem[]
  page: number
  pageSize: number
  total: number
  stats: {
    totalSessions: number
    totalUsers: number
    totalDurationSeconds: number
    todayDurationSeconds: number
    levelDistribution: {
      level: string
      levelText: string
      sessions: number
      durationSeconds: number
    }[]
  }
}

export interface EnglishPassageListItem {
  id: string
  title: string
  level: string
  levelName: string
  questionType: string
  typeText: string
  source?: string | null
  status: boolean
  sort: number
  questionCount: number
  wordCount: number
  createdAt?: string | null
  updatedAt?: string | null
}

export interface EnglishQuestionItem {
  id?: string
  seq: number
  prompt: string
  options: string[]
  answer: string
  explanation?: string | null
}

export interface EnglishPassageDetail extends EnglishPassageListItem {
  content: string
  translation?: string | null
  questions: EnglishQuestionItem[]
}

export interface EnglishVocabItem {
  word: string
  level: string
  pos?: string | null
  definition?: string | null
  hasDefinition: boolean
  updatedAt?: string | null
}

export interface DivinationRecordAdminItem {
  id: string
  userId: string
  nickname: string
  realName?: string | null
  phone?: string | null
  category: string
  categoryText: string
  title: string
  question?: string | null
  createdAt?: string | null
}

export interface DivinationRecordsResponse {
  list: DivinationRecordAdminItem[]
  page: number
  pageSize: number
  total: number
  stats: { category: string; categoryText: string; count: number }[]
}

export interface DivinationRecordAdminDetail extends DivinationRecordAdminItem {
  input: Record<string, unknown>
  result: Record<string, unknown>
}

export interface TarotCardAdminItem {
  cardNo: number
  nameCn: string
  nameEn: string
  arcana: string
  suit?: string | null
  suitCn?: string | null
  number?: number | null
  keyword?: string | null
  keywordsUpright?: string | null
  meaningUpright?: string | null
  meaningReversed?: string | null
  element?: string | null
  astrology?: string | null
}

export interface TarotSpreadAdminItem {
  code: string
  name: string
  description?: string | null
  positions: string[]
  cardCount: number
  enabled: boolean
  sort: number
}

export interface AstroSignAdminItem {
  code: string
  nameCn: string
  nameEn: string
  dates?: string | null
  element?: string | null
  modality?: string | null
  keywords?: string | null
  description?: string | null
  personality?: string | null
  love?: string | null
  career?: string | null
  compatibility?: string | null
}

export interface AstroPlanetAdminItem {
  code: string
  nameCn: string
  nameEn: string
  symbol?: string | null
  keywords?: string | null
  meaning?: string | null
  sort: number
}

export interface AstroHouseAdminItem {
  houseNo: number
  name: string
  keywords?: string | null
  description?: string | null
}

export interface AstroAspectAdminItem {
  code: string
  angle: number
  nameCn: string
  symbol?: string | null
  nature?: string | null
  orb: number
  description?: string | null
}

export interface IChingHexagramAdminItem {
  seq: number
  name: string
  fullName: string
  symbol?: string | null
  upperTrigram: string
  lowerTrigram: string
  binary: string
  keywords?: string | null
  interpretation?: string | null
  advice?: string | null
}

export interface DivinationCultureAdminItem {
  id: string
  category: string
  title: string
  subtitle?: string | null
  content: string
  sort: number
  status: boolean
  updatedAt?: string | null
}

export interface FortuneSignAdminItem {
  signNo: number
  title: string
  level: string
  story?: string | null
  poem: string
  poemLines?: string[]
  meaning: string
  advice?: string | null
  keywords?: string | null
  updatedAt?: string | null
}

export interface DreamEntryAdminItem {
  id: string
  keyword: string
  aliases?: string | null
  category: string
  luck: string
  title: string
  traditional: string
  psychology: string
  advice?: string | null
  sort: number
  status: boolean
  updatedAt?: string | null
}

export interface DivinationStats {
  totalRecords: number
  totalUsers: number
  todayRecords: number
  categoryStats: { category: string; categoryText: string; count: number }[]
  trend: { date: string; count: number }[]
  tarotRanking: { name: string; count: number }[]
  astrologyStats: { kind: string; label: string; count: number }[]
  contentCounts: {
    tarotCards: number
    spreads: number
    enabledSpreads: number
    signs: number
    hexagrams: number
    culture: number
    fortuneSigns: number
    dreamEntries: number
  }
}


export interface BuzzerChannelAdminItem {
  id: string
  code: string
  name: string
  status: string
  statusText: string
  ownerId: string
  ownerName: string
  initiatorId?: string | null
  initiatorName?: string | null
  memberCount: number
  onlineCount: number
  roundStatus: string
  roundNo?: number | null
  roundType?: string | null
  roundQuestion?: string | null
  createdAtMs: number
  deletedAtMs?: number | null
  deleteReason?: string | null
  destroy?: {
    requestedAtMs?: number | null
    forceAtMs?: number | null
    requestedBy?: string
    confirmedCount: number
    totalMembers: number
  } | null
}

export interface BuzzerMemberAdminItem {
  userId: string
  nickname: string
  avatarUrl?: string
  online: boolean
  isOwner: boolean
  isInitiator: boolean
  score: number
  totalEffectiveMs: number
  joinedMs: number
}

export interface BuzzerAnswerAdminItem {
  id: string
  userId: string
  nickname: string
  option?: string | null
  answerText?: string | null
  isCorrect: boolean
  penaltyMs: number
  effectiveMs?: number | null
  submittedMs: number
}

export interface BuzzerRoundAdminItem {
  id: string
  no: number
  type: string
  question: string
  options?: { key: string; text: string }[] | null
  correctOption?: string | null
  durationSeconds: number
  status: string
  createdBy: string
  createdByName: string
  createdAtMs: number
  startAtMs?: number | null
  endAtMs?: number | null
  revealedAtMs?: number | null
  finishedAtMs?: number | null
  finishReason?: string | null
  winnerUserId?: string | null
  winnerName?: string | null
  correctAnswerText?: string | null
  answers: BuzzerAnswerAdminItem[]
}

export interface BuzzerChannelAdminDetail extends BuzzerChannelAdminItem {
  members: BuzzerMemberAdminItem[]
  confirms: { userId: string; nickname: string; confirmedAtMs: number }[]
  rounds: BuzzerRoundAdminItem[]
  onlineUserIds: string[]
}
