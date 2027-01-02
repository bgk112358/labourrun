import http from './http'
import type {
  ActivityDetail,
  ActivityStaffResponse,
  AdminAccount,
  AdminUserDetail,
  AdminUserItem,
  BlacklistEntry,
  ActivityListItem,
  AdminProfile,
  Category,
  CheckinItem,
  CoverUploadResult,
  CheckinStats,
  ContentBanner,
  ContentNotice,
  DashboardStats,
  DivinationCultureAdminItem,
  DivinationRecordAdminDetail,
  DreamEntryAdminItem,
  FortuneSignAdminItem,
  DivinationStats,
  DivinationRecordsResponse,
  AstroAspectAdminItem,
  AstroHouseAdminItem,
  AstroPlanetAdminItem,
  AstroSignAdminItem,
  BuzzerChannelAdminDetail,
  BuzzerChannelAdminItem,
  IChingHexagramAdminItem,
  TarotCardAdminItem,
  TarotSpreadAdminItem,
  EnglishPassageDetail,
  EnglishPassageListItem,
  EnglishQuestionItem,
  EnglishVocabItem,
  FormInfo,
  LoginResult,
  LotteryState,
  MessagePushResult,
  MessageRecordItem,
  MessageRecipientSummary,
  MessageTemplateInfo,
  OperationLogItem,
  PageResult,
  PersonalityQuestionItem,
  PersonalityRecordDetail,
  PersonalityRecordsResponse,
  PersonalityTypeItem,
  RegistrationDetail,
  RegistrationListItem,
  RegistrationReport,
  RelayDetail,
  RelayListItem,
  ScriptDetail,
  ScriptListItem,
  ScriptPublicRoomSetting,
  ScriptRoomDetail,
  ScriptRoomListItem,
  SessionInfo,
  SurveyDetail,
  SurveyListItem,
  SurveyResponseList,
  SurveyStats,
  ThinkingRecordsResponse,
} from './types'

export async function login(username: string, password: string): Promise<LoginResult> {
  const res = await http.post<LoginResult>('/auth/login', { username, password })
  return res.data
}

export async function getMe(): Promise<AdminProfile> {
  const res = await http.get<AdminProfile>('/auth/me')
  return res.data
}

export async function getDashboard(): Promise<DashboardStats> {
  const res = await http.get<DashboardStats>('/dashboard')
  return res.data
}

export async function getCategories(): Promise<Category[]> {
  const res = await http.get<Category[]>('/categories')
  return res.data
}

export async function getActivities(params: Record<string, unknown>): Promise<{ list: ActivityListItem[]; page: number; pageSize: number; total: number }> {
  const res = await http.get('/activities', { params })
  return res.data
}

export async function getActivity(id: string): Promise<ActivityDetail> {
  const res = await http.get<ActivityDetail>(`/activities/${id}`)
  return res.data
}

export async function createActivity(payload: Record<string, unknown>): Promise<ActivityDetail> {
  const res = await http.post<ActivityDetail>('/activities', payload)
  return res.data
}

export async function updateActivity(id: string, payload: Record<string, unknown>): Promise<ActivityDetail> {
  const res = await http.put<ActivityDetail>(`/activities/${id}`, payload)
  return res.data
}

export async function publishActivity(id: string): Promise<ActivityDetail> {
  const res = await http.post<ActivityDetail>(`/activities/${id}/publish`)
  return res.data
}

export async function offlineActivity(id: string): Promise<ActivityDetail> {
  const res = await http.post<ActivityDetail>(`/activities/${id}/offline`)
  return res.data
}

export async function deleteActivity(id: string): Promise<void> {
  await http.delete(`/activities/${id}`)
}

export async function getSessions(activityId: string): Promise<SessionInfo[]> {
  const res = await http.get<SessionInfo[]>(`/activities/${activityId}/sessions`)
  return res.data
}

export async function createSession(activityId: string, payload: Record<string, unknown>): Promise<SessionInfo> {
  const res = await http.post<SessionInfo>(`/activities/${activityId}/sessions`, payload)
  return res.data
}

export async function updateSession(id: string, payload: Record<string, unknown>): Promise<SessionInfo> {
  const res = await http.put<SessionInfo>(`/sessions/${id}`, payload)
  return res.data
}

export async function deleteSession(id: string): Promise<void> {
  await http.delete(`/sessions/${id}`)
}

export async function getForm(activityId: string): Promise<FormInfo | null> {
  const res = await http.get<FormInfo | null>(`/activities/${activityId}/form`)
  return res.data
}

export async function saveForm(activityId: string, payload: Record<string, unknown>): Promise<FormInfo> {
  const res = await http.put<FormInfo>(`/activities/${activityId}/form`, payload)
  return res.data
}

export async function publishForm(activityId: string): Promise<FormInfo> {
  const res = await http.post<FormInfo>(`/activities/${activityId}/form/publish`)
  return res.data
}

export async function getForms(): Promise<FormInfo[]> {
  const res = await http.get<FormInfo[]>('/forms')
  return res.data
}

export async function createForm(payload: Record<string, unknown>): Promise<FormInfo> {
  const res = await http.post<FormInfo>('/forms', payload)
  return res.data
}

export async function updateForm(formId: string, payload: Record<string, unknown>): Promise<FormInfo> {
  const res = await http.put<FormInfo>(`/forms/${formId}`, payload)
  return res.data
}

export async function deleteForm(formId: string): Promise<void> {
  await http.delete(`/forms/${formId}`)
}

export async function getRegistrations(params: Record<string, unknown>): Promise<{ list: RegistrationListItem[]; page: number; pageSize: number; total: number }> {
  const res = await http.get('/registrations', { params })
  return res.data
}

export async function getRegistrationReport(
  params: Record<string, unknown>,
): Promise<RegistrationReport> {
  const res = await http.get<RegistrationReport>('/registrations/report', { params })
  return res.data
}

export async function exportRegistrationReportExcel(
  params: Record<string, unknown>,
): Promise<{ blob: Blob; filename: string }> {
  const res = await http.get<Blob>('/registrations/report/export', {
    params,
    responseType: 'blob',
  })
  const blob = res.data
  if (blob.type.includes('application/json')) {
    const text = await blob.text()
    let body: { message?: string } = {}
    try {
      body = JSON.parse(text)
    } catch {
      throw new Error('导出失败')
    }
    throw new Error(body.message || '导出失败')
  }
  const disposition = String(res.headers?.['content-disposition'] || '')
  const match = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  const filename = match ? decodeURIComponent(match[1]) : 'registration-report.xlsx'
  return { blob, filename }
}

export async function getRegistration(id: string): Promise<RegistrationDetail> {
  const res = await http.get<RegistrationDetail>(`/registrations/${id}`)
  return res.data
}

export async function auditRegistration(id: string, payload: Record<string, unknown>): Promise<RegistrationDetail> {
  const res = await http.post<RegistrationDetail>(`/registrations/${id}/audit`, payload)
  return res.data
}

export async function cancelRegistration(id: string, payload: Record<string, unknown>): Promise<RegistrationDetail> {
  const res = await http.post<RegistrationDetail>(`/registrations/${id}/cancel`, payload)
  return res.data
}

export async function getCheckins(params: Record<string, unknown>): Promise<{ list: CheckinItem[]; page: number; pageSize: number; total: number }> {
  const res = await http.get('/check-ins', { params })
  return res.data
}

export async function manualCheckin(payload: Record<string, unknown>): Promise<CheckinItem> {
  const res = await http.post<CheckinItem>('/check-ins/manual', payload)
  return res.data
}

export async function getCheckinStats(activityId: string, sessionId?: string): Promise<CheckinStats> {
  const res = await http.get<CheckinStats>(`/activities/${activityId}/checkin-stats`, {
    params: sessionId ? { sessionId } : {},
  })
  return res.data
}

export async function getUsers(params: Record<string, unknown>): Promise<PageResult<AdminUserItem>> {
  const res = await http.get('/users', { params })
  return res.data
}

export async function getUserDetail(id: string): Promise<AdminUserDetail> {
  const res = await http.get<AdminUserDetail>(`/users/${id}`)
  return res.data
}

export async function getBlacklist(params: Record<string, unknown>): Promise<PageResult<BlacklistEntry>> {
  const res = await http.get('/blacklist', { params })
  return res.data
}

export async function addBlacklist(payload: Record<string, unknown>): Promise<BlacklistEntry> {
  const res = await http.post<BlacklistEntry>('/blacklist', payload)
  return res.data
}

export async function removeBlacklist(id: string): Promise<void> {
  await http.delete(`/blacklist/${id}`)
}

export async function uploadActivityCover(file: File): Promise<CoverUploadResult> {
  const form = new FormData()
  form.append('file', file)
  const res = await http.post<CoverUploadResult>('/files/cover', form)
  return res.data
}

export async function uploadActivityGalleryImage(file: File): Promise<CoverUploadResult> {
  const form = new FormData()
  form.append('file', file)
  const res = await http.post<CoverUploadResult>('/files/activity-image', form)
  return res.data
}

export async function uploadActivityDisplayImage(file: File): Promise<CoverUploadResult> {
  const form = new FormData()
  form.append('file', file)
  const res = await http.post<CoverUploadResult>('/files/display-image', form)
  return res.data
}

export async function freezeActivity(id: string): Promise<ActivityDetail> {
  const res = await http.post<ActivityDetail>(`/activities/${id}/freeze`)
  return res.data
}

export async function unfreezeActivity(id: string): Promise<ActivityDetail> {
  const res = await http.post<ActivityDetail>(`/activities/${id}/unfreeze`)
  return res.data
}

export async function getAdmins(): Promise<AdminAccount[]> {
  const res = await http.get<AdminAccount[]>('/admins')
  return res.data
}

export async function updateAdminRoles(id: string, roleCodes: string[]): Promise<AdminAccount> {
  const res = await http.put<AdminAccount>(`/admins/${id}/roles`, { roleCodes })
  return res.data
}

export interface ChangePasswordResult {
  success: boolean
  token: string
  admin: AdminProfile
}

export async function createAdmin(payload: Record<string, unknown>): Promise<AdminAccount> {
  const res = await http.post<AdminAccount>('/admins', payload)
  return res.data
}

export async function changeMyPassword(oldPassword: string, newPassword: string): Promise<ChangePasswordResult> {
  const res = await http.put<ChangePasswordResult>('/auth/password', { oldPassword, newPassword })
  return res.data
}

export async function uploadBannerImage(file: File): Promise<CoverUploadResult> {
  const form = new FormData()
  form.append('file', file)
  const res = await http.post<CoverUploadResult>('/files/banner', form)
  return res.data
}

export async function getBanners(): Promise<ContentBanner[]> {
  const res = await http.get<ContentBanner[]>('/content/banners')
  return res.data
}

export async function createBanner(payload: Record<string, unknown>): Promise<ContentBanner> {
  const res = await http.post<ContentBanner>('/content/banners', payload)
  return res.data
}

export async function updateBanner(id: string, payload: Record<string, unknown>): Promise<ContentBanner> {
  const res = await http.put<ContentBanner>(`/content/banners/${id}`, payload)
  return res.data
}

export async function deleteBanner(id: string): Promise<void> {
  await http.delete(`/content/banners/${id}`)
}

export async function getNotices(): Promise<ContentNotice[]> {
  const res = await http.get<ContentNotice[]>('/content/notices')
  return res.data
}

export async function createNotice(payload: Record<string, unknown>): Promise<ContentNotice> {
  const res = await http.post<ContentNotice>('/content/notices', payload)
  return res.data
}

export async function updateNotice(id: string, payload: Record<string, unknown>): Promise<ContentNotice> {
  const res = await http.put<ContentNotice>(`/content/notices/${id}`, payload)
  return res.data
}

export async function deleteNotice(id: string): Promise<void> {
  await http.delete(`/content/notices/${id}`)
}

export async function setAdminStatus(id: string, status: 'normal' | 'disabled'): Promise<AdminAccount> {
  const res = await http.put<AdminAccount>(`/admins/${id}/status`, { status })
  return res.data
}

export async function resetAdminPassword(id: string, password: string): Promise<AdminAccount> {
  const res = await http.post<AdminAccount>(`/admins/${id}/reset-password`, { password })
  return res.data
}

export async function getActivityStaff(activityId: string): Promise<ActivityStaffResponse> {
  const res = await http.get<ActivityStaffResponse>(`/activities/${activityId}/staff`)
  return res.data
}

export async function saveActivityStaff(
  activityId: string,
  items: { adminId: string; staffRole: string }[],
): Promise<ActivityStaffResponse> {
  const res = await http.put<ActivityStaffResponse>(`/activities/${activityId}/staff`, { items })
  return res.data
}

export async function getLotteryState(activityId: string): Promise<LotteryState> {
  const res = await http.get<LotteryState>(`/lotteries/${activityId}`)
  return res.data
}

export async function drawLottery(activityId: string, sessionId?: string | null): Promise<LotteryState> {
  const res = await http.post<LotteryState>(`/lotteries/${activityId}/draw`, {
    sessionId: sessionId || null,
  })
  return res.data
}

export async function getOperationLogs(params: Record<string, unknown>): Promise<PageResult<OperationLogItem>> {
  const res = await http.get<PageResult<OperationLogItem>>('/logs', { params })
  return res.data
}

export async function getScripts(params: Record<string, unknown>): Promise<PageResult<ScriptListItem>> {
  const res = await http.get<PageResult<ScriptListItem>>('/scripts', { params })
  return res.data
}

export async function createScript(payload: Record<string, unknown>): Promise<ScriptDetail> {
  const res = await http.post<ScriptDetail>('/scripts', payload)
  return res.data
}

export async function getScript(id: string): Promise<ScriptDetail> {
  const res = await http.get<ScriptDetail>(`/scripts/${id}`)
  return res.data
}

export async function saveScript(id: string, payload: Record<string, unknown>): Promise<ScriptDetail> {
  const res = await http.put<ScriptDetail>(`/scripts/${id}`, payload)
  return res.data
}

export async function publishScript(id: string): Promise<ScriptDetail> {
  const res = await http.post<ScriptDetail>(`/scripts/${id}/publish`, undefined, { silentError: true })
  return res.data
}

export async function offlineScript(id: string): Promise<ScriptDetail> {
  const res = await http.post<ScriptDetail>(`/scripts/${id}/offline`)
  return res.data
}

export async function deleteScript(id: string): Promise<void> {
  await http.delete(`/scripts/${id}`)
}

export async function uploadScriptCover(file: File): Promise<CoverUploadResult> {
  const form = new FormData()
  form.append('file', file)
  const res = await http.post<CoverUploadResult>('/files/script-cover', form)
  return res.data
}

export async function uploadScriptClueImage(file: File): Promise<CoverUploadResult> {
  const form = new FormData()
  form.append('file', file)
  const res = await http.post<CoverUploadResult>('/files/script-clue-image', form)
  return res.data
}

export async function getSurveys(params: Record<string, unknown>): Promise<{ list: SurveyListItem[]; page: number; pageSize: number; total: number }> {
  const res = await http.get('/surveys', { params })
  return res.data
}

export async function createSurvey(payload: { title: string }): Promise<SurveyDetail> {
  const res = await http.post<SurveyDetail>('/surveys', payload)
  return res.data
}

export async function getSurvey(id: string): Promise<SurveyDetail> {
  const res = await http.get<SurveyDetail>(`/surveys/${id}`)
  return res.data
}

export async function saveSurvey(id: string, payload: Record<string, unknown>): Promise<SurveyDetail> {
  const res = await http.put<SurveyDetail>(`/surveys/${id}`, payload)
  return res.data
}

export async function publishSurvey(id: string): Promise<SurveyDetail> {
  const res = await http.post<SurveyDetail>(`/surveys/${id}/publish`)
  return res.data
}

export async function closeSurvey(id: string): Promise<SurveyDetail> {
  const res = await http.post<SurveyDetail>(`/surveys/${id}/close`)
  return res.data
}

export async function duplicateSurvey(id: string): Promise<SurveyDetail> {
  const res = await http.post<SurveyDetail>(`/surveys/${id}/duplicate`)
  return res.data
}

export async function deleteSurvey(id: string): Promise<void> {
  await http.delete(`/surveys/${id}`)
}

export async function getSurveyStats(id: string): Promise<SurveyStats> {
  const res = await http.get<SurveyStats>(`/surveys/${id}/stats`)
  return res.data
}

export async function getSurveyResponses(id: string, params: Record<string, unknown>): Promise<SurveyResponseList> {
  const res = await http.get<SurveyResponseList>(`/surveys/${id}/responses`, { params })
  return res.data
}

export async function exportSurveyResponses(id: string): Promise<{ blob: Blob; filename: string }> {
  const res = await http.get<Blob>(`/surveys/${id}/export`, { responseType: 'blob' })
  const blob = res.data
  if (blob.type.includes('application/json')) {
    const text = await blob.text()
    let body: { message?: string } = {}
    try {
      body = JSON.parse(text)
    } catch {
      throw new Error('导出失败')
    }
    throw new Error(body.message || '导出失败')
  }
  const disposition = String(res.headers?.['content-disposition'] || '')
  const match = disposition.match(/filename\*=UTF-8''([^;]+)/i)
  const filename = match ? decodeURIComponent(match[1]) : 'survey-responses.xlsx'
  return { blob, filename }
}

export async function getScriptPublicRoomSetting(): Promise<ScriptPublicRoomSetting> {
  const res = await http.get<ScriptPublicRoomSetting>('/script-settings/public-room')
  return res.data
}

export async function updateScriptPublicRoomSetting(enabled: boolean): Promise<ScriptPublicRoomSetting> {
  const res = await http.put<ScriptPublicRoomSetting>('/script-settings/public-room', { enabled })
  return res.data
}

export async function getScriptRooms(params: Record<string, unknown>): Promise<PageResult<ScriptRoomListItem>> {
  const res = await http.get<PageResult<ScriptRoomListItem>>('/script-rooms', { params })
  return res.data
}

export async function getScriptRoom(id: string): Promise<ScriptRoomDetail> {
  const res = await http.get<ScriptRoomDetail>(`/script-rooms/${id}`)
  return res.data
}

export async function removeScriptRoomPlayer(roomId: string, userId: string): Promise<ScriptRoomDetail> {
  const res = await http.post<ScriptRoomDetail>(`/script-rooms/${roomId}/players/${userId}/remove`)
  return res.data
}


export async function getMessageTemplates(): Promise<MessageTemplateInfo[]> {
  const res = await http.get<{ list: MessageTemplateInfo[] }>('/messages/templates')
  return res.data.list
}

export async function updateMessageTemplate(
  code: string,
  payload: { templateId?: string; enabled?: boolean; fields?: Record<string, string> },
): Promise<MessageTemplateInfo> {
  const res = await http.put<MessageTemplateInfo>(`/messages/templates/${code}`, payload)
  return res.data
}

export async function getMessageRecipients(params: Record<string, unknown>): Promise<MessageRecipientSummary> {
  const res = await http.get<MessageRecipientSummary>('/messages/recipients', { params })
  return res.data
}

export async function pushMessage(payload: Record<string, unknown>): Promise<MessagePushResult> {
  const res = await http.post<MessagePushResult>('/messages/push', payload)
  return res.data
}

export async function getMessageRecords(
  params: Record<string, unknown>,
): Promise<{ list: MessageRecordItem[]; page: number; pageSize: number; total: number }> {
  const res = await http.get<{ list: MessageRecordItem[]; page: number; pageSize: number; total: number }>(
    '/messages/records',
    { params },
  )
  return res.data
}

export async function getRelays(
  params: Record<string, unknown>,
): Promise<{ list: RelayListItem[]; page: number; pageSize: number; total: number }> {
  const res = await http.get('/relays', { params })
  return res.data
}

export async function createRelay(payload: Record<string, unknown>): Promise<RelayListItem> {
  const res = await http.post<RelayListItem>('/relays', payload)
  return res.data
}

export async function getRelay(id: string): Promise<RelayDetail> {
  const res = await http.get<RelayDetail>(`/relays/${id}`)
  return res.data
}

export async function updateRelay(id: string, payload: Record<string, unknown>): Promise<RelayListItem> {
  const res = await http.put<RelayListItem>(`/relays/${id}`, payload)
  return res.data
}

export async function deleteRelay(id: string): Promise<void> {
  await http.delete(`/relays/${id}`)
}

export async function deleteRelayEntry(relayId: string, entryId: string): Promise<RelayDetail> {
  const res = await http.delete<RelayDetail>(`/relays/${relayId}/entries/${entryId}`)
  return res.data
}

export async function getPersonalityRecords(
  params: Record<string, unknown>,
): Promise<PersonalityRecordsResponse> {
  const res = await http.get<PersonalityRecordsResponse>('/personality/records', { params })
  return res.data
}

export async function getPersonalityRecord(id: string): Promise<PersonalityRecordDetail> {
  const res = await http.get<PersonalityRecordDetail>(`/personality/records/${id}`)
  return res.data
}

export async function getPersonalityTypes(): Promise<PersonalityTypeItem[]> {
  const res = await http.get<{ list: PersonalityTypeItem[] }>('/personality/types')
  return res.data.list
}

export async function updatePersonalityType(
  code: string,
  payload: Record<string, unknown>,
): Promise<PersonalityTypeItem> {
  const res = await http.put<PersonalityTypeItem>(`/personality/types/${code}`, payload)
  return res.data
}

export async function getPersonalityQuestions(): Promise<PersonalityQuestionItem[]> {
  const res = await http.get<{ total: number; list: PersonalityQuestionItem[] }>('/personality/questions')
  return res.data.list
}

export async function getThinkingRecords(
  params: Record<string, unknown>,
): Promise<ThinkingRecordsResponse> {
  const res = await http.get<ThinkingRecordsResponse>('/thinking/records', { params })
  return res.data
}

export async function getEnglishPassages(
  params: Record<string, unknown>,
): Promise<{ list: EnglishPassageListItem[]; page: number; pageSize: number; total: number }> {
  const res = await http.get('/english/passages', { params })
  return res.data
}

export async function getEnglishPassage(id: string): Promise<EnglishPassageDetail> {
  const res = await http.get<EnglishPassageDetail>(`/english/passages/${id}`)
  return res.data
}

export async function createEnglishPassage(payload: Record<string, unknown>): Promise<EnglishPassageDetail> {
  const res = await http.post<EnglishPassageDetail>('/english/passages', payload)
  return res.data
}

export async function updateEnglishPassage(
  id: string,
  payload: Record<string, unknown>,
): Promise<EnglishPassageDetail> {
  const res = await http.put<EnglishPassageDetail>(`/english/passages/${id}`, payload)
  return res.data
}

export async function deleteEnglishPassage(id: string): Promise<void> {
  await http.delete(`/english/passages/${id}`)
}

export async function getEnglishVocab(
  params: Record<string, unknown>,
): Promise<{ list: EnglishVocabItem[]; page: number; pageSize: number; total: number }> {
  const res = await http.get('/english/vocab', { params })
  return res.data
}

export async function createEnglishVocab(payload: Record<string, unknown>): Promise<EnglishVocabItem> {
  const res = await http.post<EnglishVocabItem>('/english/vocab', payload)
  return res.data
}

export async function updateEnglishVocab(
  word: string,
  payload: Record<string, unknown>,
): Promise<EnglishVocabItem> {
  const res = await http.put<EnglishVocabItem>(`/english/vocab/${encodeURIComponent(word)}`, payload)
  return res.data
}

export async function importEnglishPassages(
  payload: Record<string, unknown>,
): Promise<{ imported: number; skipped: number; skippedTitles: string[]; total: number }> {
  const res = await http.post('/english/passages/import', payload)
  return res.data
}

export async function getDivinationRecords(
  params: Record<string, unknown>,
): Promise<DivinationRecordsResponse> {
  const res = await http.get<DivinationRecordsResponse>('/divination/records', { params })
  return res.data
}

export async function getDivinationRecord(id: string): Promise<DivinationRecordAdminDetail> {
  const res = await http.get<DivinationRecordAdminDetail>(`/divination/records/${id}`)
  return res.data
}

export async function getAdminTarotCards(): Promise<TarotCardAdminItem[]> {
  const res = await http.get<{ list: TarotCardAdminItem[] }>('/divination/tarot/cards')
  return res.data.list
}

export async function updateAdminTarotCard(
  cardNo: number,
  payload: Record<string, unknown>,
): Promise<TarotCardAdminItem> {
  const res = await http.put<TarotCardAdminItem>(`/divination/tarot/cards/${cardNo}`, payload)
  return res.data
}

export async function getAdminTarotSpreads(): Promise<TarotSpreadAdminItem[]> {
  const res = await http.get<{ list: TarotSpreadAdminItem[] }>('/divination/tarot/spreads')
  return res.data.list
}

export async function saveAdminTarotSpread(
  code: string,
  payload: Record<string, unknown>,
): Promise<TarotSpreadAdminItem> {
  const res = await http.put<TarotSpreadAdminItem>(`/divination/tarot/spreads/${code}`, payload)
  return res.data
}

export async function createAdminTarotSpread(payload: Record<string, unknown>): Promise<TarotSpreadAdminItem> {
  const res = await http.post<TarotSpreadAdminItem>('/divination/tarot/spreads', payload)
  return res.data
}

export async function deleteAdminTarotSpread(code: string): Promise<void> {
  await http.delete(`/divination/tarot/spreads/${code}`)
}

export async function getAdminSigns(): Promise<AstroSignAdminItem[]> {
  const res = await http.get<{ list: AstroSignAdminItem[] }>('/divination/signs')
  return res.data.list
}

export async function updateAdminSign(
  code: string,
  payload: Record<string, unknown>,
): Promise<AstroSignAdminItem> {
  const res = await http.put<AstroSignAdminItem>(`/divination/signs/${code}`, payload)
  return res.data
}

export async function getAdminPlanets(): Promise<AstroPlanetAdminItem[]> {
  const res = await http.get<{ list: AstroPlanetAdminItem[] }>('/divination/planets')
  return res.data.list
}

export async function updateAdminPlanet(
  code: string,
  payload: Record<string, unknown>,
): Promise<AstroPlanetAdminItem> {
  const res = await http.put<AstroPlanetAdminItem>(`/divination/planets/${code}`, payload)
  return res.data
}

export async function getAdminHouses(): Promise<AstroHouseAdminItem[]> {
  const res = await http.get<{ list: AstroHouseAdminItem[] }>('/divination/houses')
  return res.data.list
}

export async function updateAdminHouse(
  houseNo: number,
  payload: Record<string, unknown>,
): Promise<AstroHouseAdminItem> {
  const res = await http.put<AstroHouseAdminItem>(`/divination/houses/${houseNo}`, payload)
  return res.data
}

export async function getAdminAspects(): Promise<AstroAspectAdminItem[]> {
  const res = await http.get<{ list: AstroAspectAdminItem[] }>('/divination/aspects')
  return res.data.list
}

export async function updateAdminAspect(
  code: string,
  payload: Record<string, unknown>,
): Promise<AstroAspectAdminItem> {
  const res = await http.put<AstroAspectAdminItem>(`/divination/aspects/${code}`, payload)
  return res.data
}

export async function getAdminHexagrams(): Promise<IChingHexagramAdminItem[]> {
  const res = await http.get<{ list: IChingHexagramAdminItem[] }>('/divination/hexagrams')
  return res.data.list
}

export async function updateAdminHexagram(
  seq: number,
  payload: Record<string, unknown>,
): Promise<IChingHexagramAdminItem> {
  const res = await http.put<IChingHexagramAdminItem>(`/divination/hexagrams/${seq}`, payload)
  return res.data
}

export async function getDivinationStats(): Promise<DivinationStats> {
  const res = await http.get<DivinationStats>('/divination/stats')
  return res.data
}

export async function getAdminCulture(): Promise<DivinationCultureAdminItem[]> {
  const res = await http.get<{ list: DivinationCultureAdminItem[] }>('/divination/culture')
  return res.data.list
}

export async function createAdminCulture(payload: Record<string, unknown>): Promise<DivinationCultureAdminItem> {
  const res = await http.post<DivinationCultureAdminItem>('/divination/culture', payload)
  return res.data
}

export async function updateAdminCulture(
  id: string,
  payload: Record<string, unknown>,
): Promise<DivinationCultureAdminItem> {
  const res = await http.put<DivinationCultureAdminItem>(`/divination/culture/${id}`, payload)
  return res.data
}

export async function deleteAdminCulture(id: string): Promise<void> {
  await http.delete(`/divination/culture/${id}`)
}


export async function getAdminFortuneSigns(): Promise<FortuneSignAdminItem[]> {
  const res = await http.get<{ list: FortuneSignAdminItem[] }>('/divination/fortune/signs')
  return res.data.list
}

export async function updateAdminFortuneSign(
  signNo: number,
  payload: Record<string, unknown>,
): Promise<FortuneSignAdminItem> {
  const res = await http.put<FortuneSignAdminItem>(`/divination/fortune/signs/${signNo}`, payload)
  return res.data
}

export async function getAdminDreamEntries(): Promise<DreamEntryAdminItem[]> {
  const res = await http.get<{ list: DreamEntryAdminItem[] }>('/divination/dream/entries')
  return res.data.list
}

export async function createAdminDreamEntry(
  payload: Record<string, unknown>,
): Promise<DreamEntryAdminItem> {
  const res = await http.post<DreamEntryAdminItem>('/divination/dream/entries', payload)
  return res.data
}

export async function updateAdminDreamEntry(
  id: string,
  payload: Record<string, unknown>,
): Promise<DreamEntryAdminItem> {
  const res = await http.put<DreamEntryAdminItem>(`/divination/dream/entries/${id}`, payload)
  return res.data
}

export async function deleteAdminDreamEntry(id: string): Promise<void> {
  await http.delete(`/divination/dream/entries/${id}`)
}


export async function getBuzzerChannels(
  params: Record<string, unknown> = {},
): Promise<BuzzerChannelAdminItem[]> {
  const res = await http.get<{ list: BuzzerChannelAdminItem[] }>('/buzzer/channels', { params })
  return res.data.list
}

export async function getBuzzerChannelDetail(id: string): Promise<BuzzerChannelAdminDetail> {
  const res = await http.get<BuzzerChannelAdminDetail>(`/buzzer/channels/${id}`)
  return res.data
}

export async function requestBuzzerDestroy(id: string): Promise<BuzzerChannelAdminItem> {
  const res = await http.post<BuzzerChannelAdminItem>(`/buzzer/channels/${id}/destroy-request`)
  return res.data
}

export async function cancelBuzzerDestroy(id: string): Promise<BuzzerChannelAdminItem> {
  const res = await http.post<BuzzerChannelAdminItem>(`/buzzer/channels/${id}/destroy-cancel`)
  return res.data
}
