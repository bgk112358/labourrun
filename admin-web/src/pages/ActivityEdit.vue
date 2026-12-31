<script setup lang="ts">
import {
  Bell,
  Calendar,
  Clock,
  Document,
  Location,
  Setting,
  Tickets,
  User,
} from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  createActivity,
  createForm,
  createSession,
  deleteForm,
  deleteSession,
  freezeActivity,
  getActivity,
  getActivityStaff,
  getCategories,
  getForms,
  getSessions,
  offlineActivity,
  publishActivity,
  saveActivityStaff,
  unfreezeActivity,
  updateActivity,
  updateForm,
  uploadActivityCover,
  uploadActivityDisplayImage,
  uploadActivityGalleryImage,
  updateSession,
} from '@/api/admin'
import type {
  ActivityDetail,
  ActivityStaffAdmin,
  ActivityStaffAssignment,
  Category,
  FormField,
  FormInfo,
  SessionInfo,
} from '@/api/types'
import { adminActivityStatusText, adminActivityStatusType, formatDateTime, modeText } from '@/utils/format'
import ActivityMessagePanel from '@/components/ActivityMessagePanel.vue'
import LocationPicker from '@/components/LocationPicker.vue'

const route = useRoute()
const router = useRouter()
const readonly = computed(() => Boolean(route.meta && route.meta.readonly))
const activityId = computed(() => (route.params.id ? String(route.params.id) : ''))
const isNew = computed(() => !activityId.value)

const loading = ref(false)
const saving = ref(false)
const categories = ref<Category[]>([])
const sessions = ref<SessionInfo[]>([])
const forms = ref<FormInfo[]>([])
const activeFormId = ref('')
const activityDefaultFormId = ref('')
const formFields = ref<FormField[]>([])
const formTitle = ref('报名信息')
const formDescription = ref('')
const sessionCollapse = ref<string[]>([])
const formCollapse = ref<string[]>([])
const messageCollapse = ref<string[]>([])
const checkinCollapse = ref<string[]>([])
const infoCollapse = ref<string[]>(['info'])
const introCollapse = ref<string[]>(['intro'])
const timeCollapse = ref<string[]>(['time'])
const locationCollapse = ref<string[]>(['location'])
const rulesCollapse = ref<string[]>(['rules'])
const displayCollapse = ref<string[]>(['display'])
const contactCollapse = ref<string[]>(['contact'])
const version = ref(0)
const status = ref('draft')
const activityMeta = ref<ActivityDetail | null>(null)
const adminStatus = ref('preparing')
const adminStatusTextValue = ref('准备中')
const baselineSnapshot = ref('')
const baselineFormSnapshot = ref('')
const existingImages = ref<string[]>([])
const submitDisplayImages = ref<string[]>([])
const coverUploading = ref(false)
const galleryUploading = ref(false)
const displayImageUploading = ref(false)
const staffDialogVisible = ref(false)
const staffLoading = ref(false)
const staffSaving = ref(false)
const staffAdmins = ref<ActivityStaffAdmin[]>([])
const staffAssignments = ref<ActivityStaffAssignment[]>([])
const staffRoleMap = reactive<Record<string, string>>({})
const adminRoleLabels: Record<string, string> = {
  super_admin: '超级管理员',
  activity_admin: '活动管理员',
  project_admin: '项目管理员',
  auditor: '审核员',
  checkin_staff: '签到员',
  finance: '财务',
  content_admin: '内容管理员',
}
const existingRefundPolicy = ref<Record<string, unknown> | null>(null)

const DEFAULT_REGISTRATION_NOTICE =
  '1. 报名成功后请按时参加活动，无故缺席将影响后续活动报名。\n' +
  '2. 活动名额有限，先到先得；开启候补的活动可按顺序候补。\n' +
  '3. 请如实填写报名信息，信息仅用于活动组织。'

const basic = reactive({
  title: '',
  subtitle: '',
  coverUrl: '',
  categoryId: '',
  summary: '',
  content: '',
  organizer: '',
  contactName: '',
  contactPhone: '',
  signupStartAt: '',
  signupEndAt: '',
  startAt: '',
  endAt: '',
  locationName: '',
  address: '',
  latitude: undefined as number | undefined,
  longitude: undefined as number | undefined,
  quota: 100 as number | undefined,
  registrationMode: 'fcfs',
  waitlistEnabled: false,
  pendingOccupiesQuota: true,
  requireMemberNo: false,
  submitListVisibility: 'hidden',
  submitDisplayTiming: 'after_submit',
  submitDisplayContent: '',
  registrationNotice: DEFAULT_REGISTRATION_NOTICE,
  maxRegistrationsPerUser: 1,
  feeYuan: 0,
  paymentTimeoutMinutes: 15,
  remindBeforeMinutes: 120,
  remindEnabled: true,
  checkinEnabled: false,
  checkinMethods: [] as string[],
  checkinBeforeMinutes: 30,
  checkinAfterMinutes: 0,
  checkinRadius: 500 as number | undefined,
  shareTitle: '',
  shareImageUrl: '',
  sort: 0,
})

const OTHER_CATEGORY_VALUE = 'other'
const customCategoryName = ref('')
const isOtherCategory = computed(() => basic.categoryId === OTHER_CATEGORY_VALUE)

const VIRTUAL_SESSION_ID = '__default__'

const defaultSession = computed<SessionInfo>(() => {
  const quota = basic.quota && basic.quota > 0 ? basic.quota : 50
  return {
    id: VIRTUAL_SESSION_ID,
    activityId: activityId.value || '',
    name: '第1场',
    startAt: normalizeDateTime(basic.startAt),
    endAt: normalizeDateTime(basic.endAt),
    locationName: null,
    address: null,
    latitude: null,
    longitude: null,
    quota,
    approvedCount: 0,
    remaining: quota,
    sort: 0,
    status: 1,
    registrationStatus: 'available',
  }
})

const displaySessions = computed<SessionInfo[]>(() =>
  sessions.value.length ? sessions.value : [defaultSession.value],
)

const activeForm = computed<FormInfo | null>(
  () => forms.value.find((form) => form.formId === activeFormId.value) || null,
)

const savedFormOptions = computed(() =>
  forms.value.filter((form) => Boolean(form.formId) && form.status === 'published'),
)

const categoryLabel = computed(() => {
  if (isOtherCategory.value) return customCategoryName.value.trim() || '其他'
  return categories.value.find((item) => item.id === basic.categoryId)?.name || '未分类'
})

const locationPickerVisible = ref(false)
const locationPickerTarget = ref<'activity' | 'session'>('activity')
const pickerInitial = computed(() => {
  if (locationPickerTarget.value === 'session') {
    return {
      name: sessionForm.locationName,
      address: sessionForm.address,
      latitude: sessionForm.latitude,
      longitude: sessionForm.longitude,
    }
  }
  return {
    name: basic.locationName,
    address: basic.address,
    latitude: basic.latitude,
    longitude: basic.longitude,
  }
})

const sessionDialog = ref(false)
const editingSessionId = ref('')
const editingSessionIndex = ref(-1)
const sessionForm = reactive({
  name: '',
  startAt: '',
  endAt: '',
  quota: 50,
  locationName: '',
  address: '',
  latitude: undefined as number | undefined,
  longitude: undefined as number | undefined,
  sort: 0,
  status: 1,
  formId: '',
})

const fieldDialog = ref(false)
const editingFieldIndex = ref(-1)
const fieldForm = reactive({
  key: '',
  type: 'text',
  label: '',
  placeholder: '',
  required: false,
  helpText: '',
  optionsText: '',
  conditionalField: '',
  conditionalOperator: 'eq',
  conditionalValue: '',
})

const conditionalCandidates = computed(() =>
  formFields.value.filter(
    (field) => field.type !== 'description' && field.key !== fieldForm.key,
  ),
)

const fieldTypes = [
  { label: '单行文本', value: 'text' },
  { label: '多行文本', value: 'textarea' },
  { label: '数字', value: 'number' },
  { label: '手机号', value: 'phone' },
  { label: '身份证', value: 'idcard' },
  { label: '日期', value: 'date' },
  { label: '日期时间', value: 'datetime' },
  { label: '单选', value: 'radio' },
  { label: '多选', value: 'checkbox' },
  { label: '下拉', value: 'select' },
  { label: '图片上传', value: 'image' },
  { label: '附件上传', value: 'file' },
  { label: '地区选择', value: 'region' },
  { label: '说明文字', value: 'description' },
  { label: '协议勾选', value: 'agreement' },
]
const choiceTypes = ['radio', 'checkbox', 'select']

type PresetField = {
  key: string
  type: string
  label: string
  placeholder?: string
  required?: boolean
  options?: { label: string; value: string }[]
}

const FIELD_LIBRARY: Record<string, PresetField> = {
  name: { key: 'name', type: 'text', label: '姓名', placeholder: '请输入姓名', required: true },
  phone: { key: 'phone', type: 'phone', label: '手机号', placeholder: '请输入手机号', required: true },
  idcard: { key: 'idcard', type: 'idcard', label: '身份证号', placeholder: '请输入身份证号' },
  email: { key: 'email', type: 'text', label: '邮箱', placeholder: '请输入邮箱' },
  address: { key: 'address', type: 'text', label: '地址', placeholder: '请输入详细地址' },
  gender: {
    key: 'gender',
    type: 'radio',
    label: '性别',
    options: [
      { label: '男', value: '男' },
      { label: '女', value: '女' },
    ],
  },
  age: { key: 'age', type: 'number', label: '年龄', placeholder: '请输入年龄' },
  maritalStatus: {
    key: 'marital_status',
    type: 'select',
    label: '婚姻状况',
    options: [
      { label: '未婚', value: '未婚' },
      { label: '已婚', value: '已婚' },
      { label: '离异', value: '离异' },
      { label: '丧偶', value: '丧偶' },
    ],
  },
  ethnicity: { key: 'ethnicity', type: 'text', label: '民族', placeholder: '请输入民族，如：汉族' },
  school: { key: 'school', type: 'text', label: '学校', placeholder: '请输入学校名称' },
  grade: { key: 'grade', type: 'text', label: '年级', placeholder: '请输入年级' },
  className: { key: 'class_name', type: 'text', label: '班级', placeholder: '请输入班级' },
  studentNo: { key: 'student_no', type: 'text', label: '学号', placeholder: '请输入学号' },
  company: { key: 'company', type: 'text', label: '工作单位', placeholder: '请输入工作单位' },
  department: { key: 'department', type: 'text', label: '部门', placeholder: '请输入部门' },
  position: { key: 'position', type: 'text', label: '职位', placeholder: '请输入职位' },
  employeeNo: { key: 'employee_no', type: 'text', label: '工号', placeholder: '请输入工号' },
  memberNo: { key: 'member_no', type: 'text', label: '深圳工会会员号', placeholder: '请输入深圳工会会员号' },
  hobbies: { key: 'hobbies', type: 'textarea', label: '爱好', placeholder: '请输入爱好' },
  specialty: { key: 'specialty', type: 'textarea', label: '特长', placeholder: '请输入特长' },
}

const fieldLibrary: PresetField[] = Object.values(FIELD_LIBRARY)

function clonePresetField(field: PresetField, index: number): FormField {
  return {
    key: field.key,
    type: field.type,
    label: field.label,
    placeholder: field.placeholder || null,
    required: Boolean(field.required),
    helpText: null,
    options: field.options ? field.options.map((option) => ({ ...option })) : null,
    conditional: null,
    sort: index,
    status: 1,
  }
}

function isFieldSelected(key: string): boolean {
  return formFields.value.some((field) => field.key === key)
}

function toggleField(field: PresetField) {
  const index = formFields.value.findIndex((item) => item.key === field.key)
  if (index >= 0) {
    formFields.value.splice(index, 1)
    ElMessage.success(`已取消「${field.label}」`)
    return
  }
  formFields.value.push(clonePresetField(field, formFields.value.length))
  ElMessage.success(`已添加「${field.label}」`)
}

async function clearFormFields() {
  if (!formFields.value.length) return
  try {
    await ElMessageBox.confirm('确认清空当前全部表单字段？', '清空字段', { type: 'warning' })
  } catch {
    return
  }
  formFields.value = []
  ElMessage.success('已清空表单字段')
}

function toLocalInput(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}:00`
}

function normalizeDateTime(value: string | null | undefined): string {
  if (!value) return ''
  return value.replace(' ', 'T').slice(0, 19)
}

function setDefaults() {
  const now = new Date()
  const signupEnd = new Date(now.getTime() + 7 * 24 * 3600 * 1000)
  const start = new Date(now.getTime() + 10 * 24 * 3600 * 1000)
  start.setHours(9, 0, 0, 0)
  const end = new Date(start.getTime() + 8 * 3600 * 1000)
  basic.signupStartAt = toLocalInput(now)
  basic.signupEndAt = toLocalInput(signupEnd)
  basic.startAt = toLocalInput(start)
  basic.endAt = toLocalInput(end)
  basic.categoryId = categories.value[0]?.id || OTHER_CATEGORY_VALUE
  customCategoryName.value = ''
}

function fillBasic(activity: ActivityDetail) {
  Object.assign(basic, {
    title: activity.title,
    subtitle: activity.subtitle || '',
    coverUrl: activity.coverUrl,
    categoryId: activity.categoryId,
    summary: activity.summary || '',
    content: activity.content || '',
    organizer: activity.organizer || '',
    contactName: activity.contactName || '',
    contactPhone: activity.contactPhone || '',
    signupStartAt: normalizeDateTime(activity.signupStartAt),
    signupEndAt: normalizeDateTime(activity.signupEndAt),
    startAt: normalizeDateTime(activity.startAt),
    endAt: normalizeDateTime(activity.endAt),
    locationName: activity.location.name,
    address: activity.location.address || '',
    latitude: activity.location.latitude ?? undefined,
    longitude: activity.location.longitude ?? undefined,
    quota: activity.quota ?? undefined,
    registrationMode: activity.registrationMode,
    waitlistEnabled: activity.waitlistEnabled,
    pendingOccupiesQuota: activity.pendingOccupiesQuota,
    requireMemberNo: false,
    submitListVisibility: activity.submitListVisibility || 'hidden',
    submitDisplayTiming: activity.submitDisplayTiming || 'after_submit',
    submitDisplayContent: activity.submitDisplayContent || '',
    registrationNotice: activity.registrationNotice || DEFAULT_REGISTRATION_NOTICE,
    maxRegistrationsPerUser: activity.maxRegistrationsPerUser || 1,
    feeYuan: activity.fee / 100,
    paymentTimeoutMinutes: activity.paymentTimeoutMinutes,
    remindBeforeMinutes: activity.remindBeforeMinutes ?? 120,
    remindEnabled: activity.remindEnabled !== false,
    checkinEnabled: activity.checkin.enabled,
    checkinMethods: activity.checkin.methods || [],
    checkinBeforeMinutes: activity.checkin.beforeMinutes,
    checkinAfterMinutes: activity.checkin.afterMinutes,
    checkinRadius: activity.checkin.radius ?? undefined,
    shareTitle: activity.share.title || '',
    shareImageUrl: activity.share.imageUrl || '',
    sort: activity.sort,
  })
  existingImages.value = activity.images || []
  submitDisplayImages.value = activity.submitDisplayImages || []
  existingRefundPolicy.value = activity.refundPolicy || null
  customCategoryName.value = ''
  activityDefaultFormId.value = activity.form?.id || ''
  activityMeta.value = activity
  version.value = activity.version
  status.value = activity.status
  adminStatus.value = activity.adminStatus
  adminStatusTextValue.value = activity.adminStatusText
  sessions.value = activity.sessions || []
}

function fillForm(form: FormInfo | null) {
  formTitle.value = form?.title || '报名信息'
  formDescription.value = form?.description || ''
  formFields.value = (form?.fields || []).map((field) => ({ ...field }))
}

function selectForm(form: FormInfo | null) {
  activeFormId.value = form?.formId || ''
  fillForm(form)
  baselineFormSnapshot.value = formSnapshot()
}

function contentSnapshot() {
  return JSON.stringify({
    basic,
    sessions: displaySessions.value,
    forms: forms.value.map((form) => ({
      formId: form.formId,
      title: form.title,
      version: form.version,
      fields: form.fields,
    })),
    images: existingImages.value,
    submitDisplayImages: submitDisplayImages.value,
    refundPolicy: existingRefundPolicy.value,
  })
}

function formSnapshot() {
  return JSON.stringify({
    title: formTitle.value,
    description: formDescription.value,
    fields: formFields.value,
  })
}

const publishedPhases = ['published', 'registration', 'signup_closed', 'ongoing', 'finished']
const hasChanges = computed(
  () => Boolean(baselineSnapshot.value) && contentSnapshot() !== baselineSnapshot.value,
)
const hasFormChanges = computed(
  () => Boolean(baselineFormSnapshot.value) && formSnapshot() !== baselineFormSnapshot.value,
)

async function load() {
  loading.value = true
  try {
    categories.value = await getCategories()
    if (isNew.value) {
      activityMeta.value = null
      setDefaults()
      sessions.value = []
      activityDefaultFormId.value = ''
      forms.value = await getForms()
      selectForm(forms.value[0] || null)
      baselineSnapshot.value = contentSnapshot()
      baselineFormSnapshot.value = formSnapshot()
      return
    }
    const activity = await getActivity(activityId.value)
    fillBasic(activity)
    const [formList, sessionList] = await Promise.all([
      getForms(),
      getSessions(activityId.value),
    ])
    forms.value = formList
    sessions.value = sessionList
    selectForm(
      formList.find((item) => item.formId === activityDefaultFormId.value) ||
        formList[0] ||
        null,
    )
    baselineSnapshot.value = contentSnapshot()
    baselineFormSnapshot.value = formSnapshot()
  } finally {
    loading.value = false
  }
}

function buildPayload() {
  return {
    title: basic.title,
    subtitle: basic.subtitle || null,
    coverUrl: basic.coverUrl,
    images: existingImages.value,
    categoryId: isOtherCategory.value ? OTHER_CATEGORY_VALUE : basic.categoryId,
    categoryName: isOtherCategory.value ? customCategoryName.value.trim() : null,
    summary: basic.summary || null,
    content: basic.content || null,
    organizer: basic.organizer || null,
    contactName: basic.contactName || null,
    contactPhone: basic.contactPhone || null,
    signupStartAt: basic.signupStartAt,
    signupEndAt: basic.signupEndAt,
    startAt: basic.startAt,
    endAt: basic.endAt,
    location: {
      name: basic.locationName,
      address: basic.address || null,
      latitude: basic.latitude ?? null,
      longitude: basic.longitude ?? null,
    },
    quota: basic.quota ?? null,
    registrationMode: basic.registrationMode,
    waitlistEnabled: basic.waitlistEnabled,
    pendingOccupiesQuota: basic.pendingOccupiesQuota,
    requireMemberNo: basic.requireMemberNo,
    submitListVisibility: basic.submitListVisibility,
    submitDisplayTiming: basic.submitDisplayTiming,
    submitDisplayContent: basic.submitDisplayContent || null,
    submitDisplayImages: submitDisplayImages.value,
    registrationNotice: basic.registrationNotice || null,
    maxRegistrationsPerUser: basic.maxRegistrationsPerUser,
    fee: Math.round((basic.feeYuan || 0) * 100),
    paymentTimeoutMinutes: basic.paymentTimeoutMinutes,
    refundPolicy: existingRefundPolicy.value,
    checkin: {
      enabled: basic.checkinEnabled,
      methods: basic.checkinMethods,
      beforeMinutes: basic.checkinBeforeMinutes,
      afterMinutes: basic.checkinAfterMinutes,
      radius: basic.checkinRadius ?? null,
    },
    remindBeforeMinutes: basic.remindBeforeMinutes,
    remindEnabled: basic.remindEnabled,
    share: {
      title: basic.shareTitle || null,
      imageUrl: basic.shareImageUrl || null,
    },
    sort: basic.sort,
  }
}

function beforeCoverUpload(file: File) {
  const allowed = ['image/jpeg', 'image/png', 'image/webp']
  if (!allowed.includes(file.type)) {
    ElMessage.error('封面仅支持 JPG/PNG/WebP')
    return false
  }
  if (file.size > 5 * 1024 * 1024) {
    ElMessage.error('封面不能超过 5MB')
    return false
  }
  return true
}

async function handleCoverUpload(options: any) {
  coverUploading.value = true
  try {
    const result = await uploadActivityCover(options.file as File)
    basic.coverUrl = result.url
    options.onSuccess?.(result)
    ElMessage.success('封面已上传')
  } catch (error) {
    options.onError?.(error)
  } finally {
    coverUploading.value = false
  }
}

async function handleGalleryUpload(options: any) {
  galleryUploading.value = true
  try {
    const result = await uploadActivityGalleryImage(options.file as File)
    existingImages.value.push(result.url)
    options.onSuccess?.(result)
  } catch (error) {
    options.onError?.(error)
  } finally {
    galleryUploading.value = false
  }
}

function removeGalleryImage(index: number) {
  existingImages.value.splice(index, 1)
}

async function handleDisplayImageUpload(options: any) {
  displayImageUploading.value = true
  try {
    const result = await uploadActivityDisplayImage(options.file as File)
    submitDisplayImages.value.push(result.url)
    options.onSuccess?.(result)
  } catch (error) {
    options.onError?.(error)
  } finally {
    displayImageUploading.value = false
  }
}

function removeDisplayImage(index: number) {
  submitDisplayImages.value.splice(index, 1)
}

function adminRoleText(codes: string[]): string {
  return (codes || []).map((code) => adminRoleLabels[code] || code).join('、') || '-'
}

async function openStaffDialog() {
  if (isNew.value) return
  staffDialogVisible.value = true
  staffLoading.value = true
  try {
    const data = await getActivityStaff(activityId.value)
    staffAdmins.value = data.admins
    staffAssignments.value = data.staff
    Object.keys(staffRoleMap).forEach((key) => delete staffRoleMap[key])
    for (const admin of data.admins) staffRoleMap[admin.id] = ''
    for (const item of data.staff) {
      staffRoleMap[item.adminId] = item.staffRole
    }
  } finally {
    staffLoading.value = false
  }
}

async function saveStaff() {
  if (isNew.value) return
  staffSaving.value = true
  try {
    const items = Object.entries(staffRoleMap)
      .filter(([, role]) => Boolean(role))
      .map(([adminId, staffRole]) => ({ adminId, staffRole }))
    const data = await saveActivityStaff(activityId.value, items)
    staffAssignments.value = data.staff
    ElMessage.success('工作人员已保存')
    staffDialogVisible.value = false
  } finally {
    staffSaving.value = false
  }
}

function coordinatesPaired(
  latitude?: number | null,
  longitude?: number | null,
): boolean {
  const hasLatitude = latitude !== undefined && latitude !== null
  const hasLongitude = longitude !== undefined && longitude !== null
  return hasLatitude === hasLongitude
}

async function save(showMessage = true) {
  if (!basic.title || !basic.coverUrl || !basic.categoryId) {
    ElMessage.warning('请填写标题、封面和类型')
    return
  }
  if (isOtherCategory.value && !customCategoryName.value.trim()) {
    ElMessage.warning('请输入类型名称')
    return
  }
  if (!coordinatesPaired(basic.latitude, basic.longitude)) {
    ElMessage.warning('纬度和经度必须同时填写')
    return
  }
  if (!(await checkSessionQuotaConflict())) return
  saving.value = true
  try {
    if (
      formFields.value.length &&
      (hasFormChanges.value || (!activeFormId.value && !forms.value.length))
    ) {
      const saved = await saveCurrentForm(false)
      if (!saved) return
    }
    if (isNew.value) {
      const created = await createActivity({
        ...buildPayload(),
        sessions: displaySessions.value.map((row, index) => ({
          name: row.name,
          startAt: row.startAt,
          endAt: row.endAt,
          locationName: row.locationName || null,
          address: row.address || null,
          latitude: row.latitude ?? null,
          longitude: row.longitude ?? null,
          quota: row.quota,
          sort: index,
          status: row.status,
          formId: row.formId || null,
        })),
      })
      ElMessage.success('活动已创建')
      await router.replace(`/activities/${created.id}/edit`)
      await load()
    } else {
      const updated = await updateActivity(activityId.value, {
        ...buildPayload(),
        version: version.value,
      })
      activityMeta.value = updated
      version.value = updated.version
      status.value = updated.status
      sessions.value = updated.sessions || []
      if (showMessage) ElMessage.success('已保存')
    }
  } finally {
    saving.value = false
  }
}

const publishBlockedReason = computed(() => {
  if (adminStatus.value === 'frozen') return '活动已冻结，请先解冻后再发布'
  if (
    publishedPhases.includes(adminStatus.value) &&
    !hasChanges.value &&
    !hasFormChanges.value
  ) {
    return '活动已发布，无需重复发布'
  }
  return ''
})

async function handlePublish() {
  if (isNew.value) {
    ElMessage.warning('请先保存活动')
    return
  }
  if (publishBlockedReason.value) {
    ElMessage.warning(publishBlockedReason.value)
    return
  }
  if (
    formFields.value.length &&
    (hasFormChanges.value || (!activeFormId.value && !forms.value.length))
  ) {
    const saved = await saveCurrentForm(false)
    if (!saved) return
  }
  if (!forms.value.length) {
    ElMessage.warning('请先保存报名表单')
    return
  }
  if (!(await checkSessionQuotaConflict())) return
  const changed = hasChanges.value
  if (changed) {
    await save(false)
  }
  await publishActivity(activityId.value)
  ElMessage.success(changed ? '已更新发布' : '活动已发布')
  await load()
}

async function handleOffline() {
  if (adminStatus.value === 'frozen') {
    ElMessage.warning('活动已冻结，不能下架')
    return
  }
  await ElMessageBox.confirm('确认下架当前活动？', '下架活动')
  await offlineActivity(activityId.value)
  ElMessage.success('已下架')
  await load()
}

async function handleFreeze() {
  await ElMessageBox.confirm(
    '冻结后将不能再次发布，确认冻结当前活动？',
    '冻结活动',
    { type: 'warning' },
  )
  await freezeActivity(activityId.value)
  ElMessage.success('活动已冻结')
  await load()
}

async function handleUnfreeze() {
  await ElMessageBox.confirm('确认解冻当前活动？', '解冻活动')
  await unfreezeActivity(activityId.value)
  ElMessage.success('活动已解冻')
  await load()
}

function openLocationPicker(target: 'activity' | 'session') {
  locationPickerTarget.value = target
  locationPickerVisible.value = true
}

function applyPickedLocation(location: {
  name: string
  address: string
  latitude: number
  longitude: number
}) {
  if (locationPickerTarget.value === 'session') {
    sessionForm.locationName = location.name
    sessionForm.address = location.address
    sessionForm.latitude = location.latitude
    sessionForm.longitude = location.longitude
    return
  }
  basic.locationName = location.name
  basic.address = location.address
  basic.latitude = location.latitude
  basic.longitude = location.longitude
}

function mapPreviewUrl(
  latitude?: number | null,
  longitude?: number | null,
  name?: string,
): string {
  if (latitude === null || latitude === undefined || longitude === null || longitude === undefined) {
    return ''
  }
  return `https://uri.amap.com/marker?position=${longitude},${latitude}&name=${encodeURIComponent(name || '活动地点')}&coordinate=gaode&callnative=1`
}

const sessionUsesActivityLocation = computed(
  () =>
    !sessionForm.locationName &&
    !sessionForm.address &&
    sessionForm.latitude === undefined &&
    sessionForm.longitude === undefined,
)

const previousSessionIndex = computed(() => {
  const rows = displaySessions.value
  return editingSessionIndex.value >= 0
    ? editingSessionIndex.value - 1
    : rows.length - 1
})
const canCopyPrevious = computed(() => previousSessionIndex.value >= 0)

type SessionPayload = {
  name: string
  startAt: string
  endAt: string
  quota: number
  locationName: string | null
  address: string | null
  latitude: number | null
  longitude: number | null
  sort: number
  status: number
  formId: string | null
}

function defaultFormIdForSession(): string {
  if (
    activityDefaultFormId.value &&
    forms.value.some((form) => form.formId === activityDefaultFormId.value)
  ) {
    return activityDefaultFormId.value
  }
  const target = forms.value.find((form) => form.formId)
  return target?.formId || ''
}

function sessionFormTitle(formId?: string | null): string {
  if (formId) {
    const matched = forms.value.find((form) => form.formId === formId)
    if (matched) return matched.title
  }
  if (activityDefaultFormId.value) {
    const matched = forms.value.find((form) => form.formId === activityDefaultFormId.value)
    if (matched) return matched.title
  }
  const target = forms.value.find((form) => form.formId)
  return target ? target.title : '-'
}

async function changeSessionForm(row: SessionInfo, index: number, formId: string) {
  const nextFormId = formId || ''
  if ((row.formId || '') === nextFormId) return
  if (isNew.value) {
    if (!sessions.value.length) {
      sessions.value = [{ ...defaultSession.value }]
    }
    const targetIndex = sessions.value.findIndex((item) => item.id === row.id)
    if (targetIndex >= 0) {
      const updated = { ...sessions.value[targetIndex], formId: nextFormId || null }
      sessions.value.splice(targetIndex, 1, updated)
    } else {
      sessions.value.push({ ...row, formId: nextFormId || null })
    }
    ElMessage.success('场次报名表单已更新')
    return
  }
  if (row.id === VIRTUAL_SESSION_ID) {
    const base = { ...defaultSession.value, formId: nextFormId || null }
    await createSession(activityId.value, buildSessionPayloadFromRow(base, 0))
    ElMessage.success('场次报名表单已更新')
    sessions.value = await getSessions(activityId.value)
    return
  }
  await updateSession(row.id, { formId: nextFormId || null })
  ElMessage.success('场次报名表单已更新')
  sessions.value = await getSessions(activityId.value)
  void index
}

function nextSessionName(): string {
  let max = displaySessions.value.length
  for (const row of displaySessions.value) {
    const matched = /^第(\d+)场$/.exec(row.name || '')
    if (matched) max = Math.max(max, Number(matched[1]))
  }
  return `第${max + 1}场`
}

function defaultNewSessionQuota(): number {
  const total = basic.quota && basic.quota > 0 ? basic.quota : 0
  if (!total) return 50
  if (!sessions.value.length) return Math.max(1, Math.floor(total / 2))
  const used = displaySessions.value.reduce((sum, row) => sum + Number(row.quota || 0), 0)
  const remaining = total - used
  return remaining > 0 ? remaining : 50
}

function adjustDefaultQuotaForNew(defaultQuota: number, newQuota: number): number {
  const total = basic.quota && basic.quota > 0 ? basic.quota : 0
  if (!total) return defaultQuota
  if (defaultQuota + newQuota <= total) return defaultQuota
  const adjusted = total - newQuota
  return adjusted > 0 ? adjusted : defaultQuota
}

function sessionQuotaError(rows: SessionInfo[]): string {
  const total = basic.quota && basic.quota > 0 ? basic.quota : 0
  if (!total) return ''
  const sum = rows
    .filter((row) => row.status === 1)
    .reduce((acc, row) => acc + Number(row.quota || 0), 0)
  if (sum > total) {
    return `场次名额之和（${sum}）不能超过活动总名额（${total}），请调整场次名额或活动总名额`
  }
  return ''
}

async function showQuotaConflict(message: string) {
  await ElMessageBox.alert(message, '名额冲突', {
    type: 'warning',
    confirmButtonText: '知道了',
  })
}

async function checkSessionQuotaConflict(): Promise<boolean> {
  const error = sessionQuotaError(displaySessions.value)
  if (!error) return true
  await showQuotaConflict(error)
  return false
}

async function handleTotalQuotaChange() {
  const total = basic.quota && basic.quota > 0 ? basic.quota : 0
  if (!total) return
  const sum = sessions.value
    .filter((row) => row.status === 1)
    .reduce((acc, row) => acc + Number(row.quota || 0), 0)
  if (sum > total) {
    await showQuotaConflict(
      `已设置场次的名额之和（${sum}）超过活动总名额（${total}），请调整场次名额或提高活动总名额`,
    )
  }
}

function localSessionFromPayload(
  payload: SessionPayload,
  id: string,
  sort: number,
  base?: SessionInfo,
): SessionInfo {
  const quota = Number(payload.quota)
  const approved = base?.approvedCount || 0
  return {
    id,
    activityId: activityId.value || '',
    name: payload.name,
    startAt: normalizeDateTime(payload.startAt),
    endAt: normalizeDateTime(payload.endAt),
    locationName: payload.locationName ?? null,
    address: payload.address ?? null,
    latitude: payload.latitude ?? null,
    longitude: payload.longitude ?? null,
    quota,
    approvedCount: approved,
    remaining: Math.max(0, quota - approved),
    sort,
    status: payload.status,
    formId: payload.formId || null,
    registrationStatus: base?.registrationStatus || 'available',
  }
}

function buildSessionPayloadFromRow(row: SessionInfo, sort: number): SessionPayload {
  return {
    name: row.name,
    startAt: normalizeDateTime(row.startAt),
    endAt: normalizeDateTime(row.endAt),
    quota: row.quota,
    locationName: row.locationName || null,
    address: row.address || null,
    latitude: row.latitude ?? null,
    longitude: row.longitude ?? null,
    sort,
    status: row.status,
    formId: row.formId || null,
  }
}

function clearSessionLocation() {
  sessionForm.locationName = ''
  sessionForm.address = ''
  sessionForm.latitude = undefined
  sessionForm.longitude = undefined
  ElMessage.success(
    basic.locationName
      ? `已设置为沿用活动地点：${basic.locationName}`
      : '已设置为沿用活动地点，但活动地点尚未填写',
  )
}

function openCreateSession() {
  editingSessionId.value = ''
  editingSessionIndex.value = -1
  sessionForm.name = nextSessionName()
  // 新增场次默认沿用活动「时间安排」中的开始、结束时间
  sessionForm.startAt = normalizeDateTime(basic.startAt)
  sessionForm.endAt = normalizeDateTime(basic.endAt)
  sessionForm.quota = defaultNewSessionQuota()
  sessionForm.locationName = ''
  sessionForm.address = ''
  sessionForm.latitude = undefined
  sessionForm.longitude = undefined
  sessionForm.sort = displaySessions.value.length
  sessionForm.status = 1
  sessionForm.formId = defaultFormIdForSession()
  sessionDialog.value = true
}

function openEditSession(row: SessionInfo, index?: number) {
  editingSessionId.value = row.id
  editingSessionIndex.value =
    index !== undefined && index >= 0
      ? index
      : displaySessions.value.findIndex((item) => item.id === row.id)
  sessionForm.name = row.name
  sessionForm.startAt = normalizeDateTime(row.startAt)
  sessionForm.endAt = normalizeDateTime(row.endAt)
  sessionForm.quota = row.quota
  sessionForm.locationName = row.locationName || ''
  sessionForm.address = row.address || ''
  sessionForm.latitude = row.latitude ?? undefined
  sessionForm.longitude = row.longitude ?? undefined
  sessionForm.sort = row.sort
  sessionForm.status = row.status
  sessionForm.formId = row.formId || ''
  sessionDialog.value = true
}

function copyPreviousSession() {
  const index = previousSessionIndex.value
  const prev = index >= 0 ? displaySessions.value[index] : null
  if (!prev) {
    ElMessage.warning('没有上一场可带出')
    return
  }
  sessionForm.startAt = normalizeDateTime(prev.startAt)
  sessionForm.endAt = normalizeDateTime(prev.endAt)
  sessionForm.quota = prev.quota
  sessionForm.locationName = prev.locationName || ''
  sessionForm.address = prev.address || ''
  sessionForm.latitude = prev.latitude ?? undefined
  sessionForm.longitude = prev.longitude ?? undefined
  sessionForm.status = prev.status
  sessionForm.formId = prev.formId || ''
  ElMessage.success(`已带出上一场「${prev.name}」的时间、名额、地点、状态和表单`)
}

async function saveSession() {
  if (!sessionForm.name || !sessionForm.startAt || !sessionForm.endAt) {
    ElMessage.warning('请填写场次名称和时间')
    return
  }
  if (!coordinatesPaired(sessionForm.latitude, sessionForm.longitude)) {
    ElMessage.warning('场次纬度和经度必须同时填写')
    return
  }
  const payload: SessionPayload = {
    name: sessionForm.name,
    startAt: sessionForm.startAt,
    endAt: sessionForm.endAt,
    quota: sessionForm.quota,
    locationName: sessionForm.locationName.trim() || null,
    address: sessionForm.address.trim() || null,
    latitude: sessionForm.latitude ?? null,
    longitude: sessionForm.longitude ?? null,
    sort: sessionForm.sort,
    status: sessionForm.status,
    formId: sessionForm.formId || null,
  }

  if (isNew.value) {
    // 新活动尚未保存，场次先保存在本地，保存活动时一并提交
    const rows: SessionInfo[] = sessions.value.length
      ? sessions.value.slice()
      : [{ ...defaultSession.value }]
    if (!sessions.value.length && !editingSessionId.value) {
      // 在默认第1场基础上新增：先均分名额，避免总和直接超过活动总名额
      const first = { ...rows[0] }
      first.quota = adjustDefaultQuotaForNew(first.quota, payload.quota)
      first.remaining = first.quota
      rows.splice(0, 1, first)
    }
    const editingIndex = editingSessionId.value
      ? rows.findIndex((item) => item.id === editingSessionId.value)
      : -1
    if (editingIndex >= 0) {
      const current = rows[editingIndex]
      rows.splice(
        editingIndex,
        1,
        localSessionFromPayload(payload, current.id, current.sort, current),
      )
    } else {
      rows.push(
        localSessionFromPayload(payload, `local_${Date.now()}_${rows.length}`, rows.length),
      )
    }
    const quotaError = sessionQuotaError(rows)
    if (quotaError) {
      await showQuotaConflict(quotaError)
      return
    }
    sessions.value = rows
    ElMessage.success('场次已保存')
    sessionDialog.value = false
    return
  }

  const addingWithOnlyDefault = !sessions.value.length && !editingSessionId.value
  if (addingWithOnlyDefault) {
    // 只有默认场次时新增第2场：先把第1场（默认场次）创建出来并均分名额
    const base: SessionInfo = {
      ...defaultSession.value,
      quota: adjustDefaultQuotaForNew(defaultSession.value.quota, payload.quota),
    }
    base.remaining = base.quota
    const quotaError = sessionQuotaError([
      base,
      localSessionFromPayload(payload, 'new', 1),
    ])
    if (quotaError) {
      await showQuotaConflict(quotaError)
      return
    }
    await createSession(activityId.value, buildSessionPayloadFromRow(base, 0))
    try {
      await createSession(activityId.value, payload)
    } catch (err) {
      sessions.value = await getSessions(activityId.value)
      throw err
    }
  } else {
    let checkRows: SessionInfo[]
    if (!sessions.value.length) {
      checkRows = [localSessionFromPayload(payload, 'new', 0)]
    } else if (
      editingSessionId.value &&
      editingSessionId.value !== VIRTUAL_SESSION_ID
    ) {
      checkRows = sessions.value.map((item) =>
        item.id === editingSessionId.value
          ? localSessionFromPayload(payload, item.id, item.sort, item)
          : item,
      )
    } else {
      checkRows = [
        ...sessions.value,
        localSessionFromPayload(payload, 'new', sessions.value.length),
      ]
    }
    const quotaError = sessionQuotaError(checkRows)
    if (quotaError) {
      await showQuotaConflict(quotaError)
      return
    }
    if (
      editingSessionId.value &&
      editingSessionId.value !== VIRTUAL_SESSION_ID
    ) {
      await updateSession(editingSessionId.value, payload)
    } else {
      await createSession(activityId.value, payload)
    }
  }
  ElMessage.success('场次已保存')
  sessionDialog.value = false
  sessions.value = await getSessions(activityId.value)
}

async function removeSession(row: SessionInfo) {
  if (row.id === VIRTUAL_SESSION_ID) {
    ElMessage.warning('默认场次不能删除，可以直接编辑使用')
    return
  }
  await ElMessageBox.confirm(`确认删除场次「${row.name}」？`, '删除场次')
  if (row.id.startsWith('local_')) {
    sessions.value = sessions.value.filter((item) => item.id !== row.id)
    ElMessage.success('已删除')
    return
  }
  await deleteSession(row.id)
  ElMessage.success('已删除')
  sessions.value = await getSessions(activityId.value)
}

function nextFieldKey(): string {
  const used = new Set(formFields.value.map((field) => field.key))
  let index = formFields.value.length + 1
  let key = `field_${index}`
  while (used.has(key)) {
    index += 1
    key = `field_${index}`
  }
  return key
}

function openCreateField() {
  editingFieldIndex.value = -1
  fieldForm.key = nextFieldKey()
  fieldForm.type = 'text'
  fieldForm.label = ''
  fieldForm.placeholder = ''
  fieldForm.required = false
  fieldForm.helpText = ''
  fieldForm.optionsText = ''
  fieldForm.conditionalField = ''
  fieldForm.conditionalOperator = 'eq'
  fieldForm.conditionalValue = ''
  fieldDialog.value = true
}

function openEditField(row: FormField, index: number) {
  editingFieldIndex.value = index
  fieldForm.key = row.key
  fieldForm.type = row.type
  fieldForm.label = row.label
  fieldForm.placeholder = row.placeholder || ''
  fieldForm.required = row.required
  fieldForm.helpText = row.helpText || ''
  fieldForm.optionsText = (row.options || []).map((item) => `${item.label}=${item.value}`).join('\n')
  const conditional = (row.conditional || {}) as Record<string, unknown>
  fieldForm.conditionalField = String(conditional.field || '')
  fieldForm.conditionalOperator = String(conditional.operator || 'eq')
  fieldForm.conditionalValue =
    conditional.value === undefined || conditional.value === null
      ? ''
      : String(conditional.value)
  fieldDialog.value = true
}

function parseOptions(text: string) {
  return text
    .split('\n')
    .map((line) => line.trim())
    .filter(Boolean)
    .map((line) => {
      const [label, value] = line.split('=').map((item) => item.trim())
      return { label: label || value, value: value || label }
    })
}

function saveField() {
  if (!fieldForm.label) {
    ElMessage.warning('请填写字段名称')
    return
  }
  const editingRow =
    editingFieldIndex.value >= 0 ? formFields.value[editingFieldIndex.value] : null
  const field: FormField = {
    key: editingRow?.key || fieldForm.key || nextFieldKey(),
    type: fieldForm.type,
    label: fieldForm.label,
    placeholder: fieldForm.placeholder || null,
    required: fieldForm.required,
    helpText: fieldForm.helpText || null,
    options: choiceTypes.includes(fieldForm.type) ? parseOptions(fieldForm.optionsText) : null,
    conditional:
      fieldForm.conditionalField && fieldForm.conditionalValue !== ''
        ? {
            field: fieldForm.conditionalField,
            operator: fieldForm.conditionalOperator,
            value: fieldForm.conditionalValue,
          }
        : null,
    sort: editingFieldIndex.value >= 0 ? formFields.value[editingFieldIndex.value].sort : formFields.value.length,
    status: 1,
  }
  if (editingFieldIndex.value >= 0) {
    formFields.value.splice(editingFieldIndex.value, 1, field)
  } else {
    formFields.value.push(field)
  }
  fieldDialog.value = false
}

function moveField(index: number, delta: number) {
  const target = index + delta
  if (target < 0 || target >= formFields.value.length) return
  const [item] = formFields.value.splice(index, 1)
  formFields.value.splice(target, 0, item)
}

function buildFormPayload() {
  return {
    title: formTitle.value.trim(),
    description: formDescription.value || null,
    fields: formFields.value.map((field, index) => ({ ...field, sort: index })),
  }
}

async function saveCurrentForm(showMessage = true): Promise<FormInfo | null> {
  const title = formTitle.value.trim()
  if (!title) {
    ElMessage.warning('请填写表单名称')
    return null
  }
  if (!formFields.value.length) {
    ElMessage.warning('请至少添加一个表单字段')
    return null
  }
  const payload = buildFormPayload()
  let saved: FormInfo
  if (activeFormId.value) {
    saved = await updateForm(activeFormId.value, payload)
  } else {
    saved = await createForm(payload)
  }
  const list = await getForms()
  forms.value = list
  selectForm(list.find((form) => form.formId === saved.formId) || null)
  baselineFormSnapshot.value = formSnapshot()
  if (showMessage) {
    ElMessage.success(`表单「${saved.title}」已保存，所有活动场次均可选择该表单`)
  }
  return saved
}

async function selectSavedForm(form: FormInfo) {
  if (form.formId === activeFormId.value) return
  if (hasFormChanges.value && formFields.value.length) {
    try {
      await ElMessageBox.confirm(
        '当前表单有未保存的修改，切换后这些修改将丢失，是否继续？',
        '切换表单',
        { type: 'warning' },
      )
    } catch {
      return
    }
  }
  selectForm(form)
}

function newFormConfig() {
  const start = () => {
    activeFormId.value = ''
    fillForm(null)
    formTitle.value = `表单${forms.value.length + 1}`
    baselineFormSnapshot.value = formSnapshot()
  }
  if (hasFormChanges.value && formFields.value.length) {
    ElMessageBox.confirm(
      '当前表单有未保存的修改，新建表单后这些修改将丢失，是否继续？',
      '新建表单配置',
      { type: 'warning' },
    )
      .then(start)
      .catch(() => {})
  } else {
    start()
  }
}

async function removeCurrentForm() {
  if (!activeFormId.value) {
    ElMessage.warning('当前表单尚未保存，无需删除')
    return
  }
  const form = activeForm.value
  if (!form || !form.formId) return
  if (displaySessions.value.some((row) => row.formId === form.formId)) {
    ElMessage.warning('该表单已被场次使用，请先调整场次选择的表单')
    return
  }
  try {
    await ElMessageBox.confirm(`确认删除表单「${form.title}」？`, '删除表单', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteForm(form.formId)
  const list = await getForms()
  forms.value = list
  selectForm(
    list.find((item) => item.formId === activityDefaultFormId.value) || list[0] || null,
  )
  ElMessage.success('表单已删除')
}

onMounted(load)
</script>

<template>
  <div v-loading="loading" class="activity-editor">
    <el-card class="header-card" shadow="never">
      <div class="header-row">
        <div class="header-left">
          <el-button @click="router.push('/activities')">返回</el-button>
          <span class="title">{{ isNew ? '新建活动' : (readonly ? '活动详情' : '编辑活动') }}</span>
          <el-tag v-if="!isNew" :type="adminActivityStatusType(adminStatus)">
            {{ adminActivityStatusText[adminStatus] || adminStatusTextValue || adminStatus }}
          </el-tag>
        </div>
        <div v-if="!readonly">
          <el-button v-if="!isNew" @click="openStaffDialog">工作人员</el-button>
          <el-button type="primary" :loading="saving" @click="save()">保存</el-button>
          <el-tooltip :disabled="!publishBlockedReason" :content="publishBlockedReason">
            <span>
              <el-button type="success" :disabled="isNew" @click="handlePublish">发布活动</el-button>
            </span>
          </el-tooltip>
          <el-button
            v-if="adminStatus !== 'frozen' && adminStatus !== 'offline'"
            type="warning"
            @click="handleOffline"
          >下架</el-button>
          <el-button v-if="adminStatus === 'finished'" type="danger" @click="handleFreeze">冻结</el-button>
          <el-button v-if="adminStatus === 'frozen'" type="warning" @click="handleUnfreeze">解冻</el-button>
        </div>
        <div v-else>
          <el-button type="primary" @click="router.push(`/activities/${activityId}/edit`)">
            编辑活动
          </el-button>
        </div>
      </div>

      <div v-if="!isNew" class="hero-row">
        <div class="hero-cover">
          <img v-if="basic.coverUrl" :src="basic.coverUrl" class="hero-cover-image" />
          <div v-else class="cover-empty">暂无封面</div>
        </div>
        <div class="hero-main">
          <div class="hero-kicker">
            <span class="category-pill">{{ categoryLabel }}</span>
            <span class="edit-hint">{{ readonly ? '只读查看' : '正在编辑' }}</span>
          </div>
          <h2 class="hero-title">{{ basic.title || '未命名活动' }}</h2>
          <p class="hero-subtitle">{{ basic.subtitle || basic.summary || '未填写活动简介' }}</p>
          <div class="hero-facts">
            <div class="fact">
              <el-icon><Calendar /></el-icon>
              <div>
                <span>活动时间</span>
                <strong>
                  {{ formatDateTime(basic.startAt) }} 至 {{ formatDateTime(basic.endAt) }}
                </strong>
              </div>
            </div>
            <div class="fact">
              <el-icon><Location /></el-icon>
              <div>
                <span>活动地点</span>
                <strong>{{ basic.locationName || '-' }}</strong>
              </div>
            </div>
            <div class="fact">
              <el-icon><Clock /></el-icon>
              <div>
                <span>报名截止</span>
                <strong>{{ formatDateTime(basic.signupEndAt) }}</strong>
              </div>
            </div>
            <div class="fact">
              <el-icon><User /></el-icon>
              <div>
                <span>主办方</span>
                <strong>{{ basic.organizer || '-' }}</strong>
              </div>
            </div>
          </div>
        </div>
      </div>

      <div v-if="!isNew && activityMeta" class="stats-strip">
        <div class="stat-block">
          <span>名额占用</span>
          <strong>
            {{ activityMeta.approvedCount }}
            <small v-if="activityMeta.quota !== null">/ {{ activityMeta.quota }}</small>
          </strong>
          <em>剩余 {{ activityMeta.remaining === null ? '不限' : activityMeta.remaining }}</em>
        </div>
        <div class="stat-block">
          <span>总报名</span>
          <strong>{{ activityMeta.stats?.totalCount || 0 }}</strong>
          <em>含全部状态</em>
        </div>
        <div class="stat-block">
          <span>待审核</span>
          <strong>{{ activityMeta.stats?.pendingCount || 0 }}</strong>
          <em>需要处理</em>
        </div>
        <div class="stat-block">
          <span>候补中</span>
          <strong>{{ activityMeta.stats?.waitlistedCount || 0 }}</strong>
          <em>等待名额</em>
        </div>
        <div class="stat-block">
          <span>已签到</span>
          <strong>{{ activityMeta.stats?.checkedInCount || 0 }}</strong>
          <em>现场签到</em>
        </div>
      </div>
    </el-card>

    <div class="edit-flat" :class="{ 'readonly-mode': readonly }">
        <el-form label-width="140px" class="edit-form">
          <div class="section-grid">
            <el-collapse v-model="infoCollapse" class="flat-collapse section-row">
              <el-collapse-item name="info">
                <template #title>
                  <div class="collapse-title">
                    <el-icon><Document /></el-icon>
                    <span class="collapse-name">活动信息</span>
                    <span class="collapse-tip">点击{{ infoCollapse.includes('info') ? '收起' : '展开' }}</span>
                  </div>
                </template>
                <div class="collapse-content">
              <div class="form-grid">
                <el-form-item label="活动标题" required class="full">
                  <el-input v-model="basic.title" maxlength="100" />
                </el-form-item>
                <el-form-item label="副标题" class="full">
                  <el-input v-model="basic.subtitle" maxlength="200" />
                </el-form-item>
                <el-form-item label="类型" required>
                  <el-select v-model="basic.categoryId" style="width: 100%">
                    <el-option v-for="item in categories" :key="item.id" :label="item.name" :value="item.id" />
                    <el-option label="其他（手动输入）" :value="OTHER_CATEGORY_VALUE" />
                  </el-select>
                </el-form-item>
                <el-form-item v-if="isOtherCategory" label="类型名称" required>
                  <el-input
                    v-model="customCategoryName"
                    maxlength="50"
                    placeholder="请输入类型名称"
                  />
                </el-form-item>
                <el-form-item label="活动封面" required class="full">
                  <div class="cover-upload">
                    <img
                      v-if="basic.coverUrl"
                      :src="basic.coverUrl"
                      class="cover-preview"
                    />
                    <el-upload
                      v-if="!readonly"
                      :show-file-list="false"
                      accept="image/jpeg,image/png,image/webp"
                      :before-upload="beforeCoverUpload"
                      :http-request="handleCoverUpload"
                    >
                      <el-button :loading="coverUploading">
                        {{ basic.coverUrl ? '重新上传封面' : '上传封面' }}
                      </el-button>
                    </el-upload>
                    <div class="cover-tip">
                      保留原图比例显示；JPG/PNG/WebP，≤5MB；小程序分享使用封面图本身
                    </div>
                  </div>
                </el-form-item>
                <el-form-item label="活动图集" class="full">
                  <div class="gallery-upload">
                    <div
                      v-for="(image, index) in existingImages"
                      :key="image"
                      class="gallery-item"
                    >
                      <el-image
                        :src="image"
                        fit="contain"
                        :preview-src-list="existingImages"
                        :initial-index="index"
                      />
                      <el-button
                        v-if="!readonly"
                        class="gallery-remove"
                        circle
                        size="small"
                        type="danger"
                        @click="removeGalleryImage(index)"
                      >
                        ×
                      </el-button>
                    </div>
                    <el-upload
                      v-if="!readonly"
                      multiple
                      :show-file-list="false"
                      accept="image/jpeg,image/png,image/webp"
                      :before-upload="beforeCoverUpload"
                      :http-request="handleGalleryUpload"
                    >
                      <el-button :loading="galleryUploading">上传图片</el-button>
                    </el-upload>
                  </div>
                  <div class="cover-tip">
                    保留原图比例不裁剪，超过 1600px 自动等比缩放；单张≤5MB；用于小程序活动详情图集展示，可上传多张
                  </div>
                </el-form-item>
              </div>
                </div>
              </el-collapse-item>
            </el-collapse>

            <el-collapse v-model="introCollapse" class="flat-collapse section-row">
              <el-collapse-item name="intro">
                <template #title>
                  <div class="collapse-title">
                    <el-icon><Document /></el-icon>
                    <span class="collapse-name">活动介绍</span>
                    <span class="collapse-tip">点击{{ introCollapse.includes('intro') ? '收起' : '展开' }}</span>
                  </div>
                </template>
                <div class="collapse-content">
              <div class="form-grid">
                <el-form-item label="简介" class="full">
                  <el-input v-model="basic.summary" type="textarea" :rows="2" maxlength="500" />
                </el-form-item>
                <el-form-item label="详情" class="full">
                  <el-input v-model="basic.content" type="textarea" :rows="5" placeholder="支持 HTML" />
                </el-form-item>
              </div>
                </div>
              </el-collapse-item>
            </el-collapse>

            <el-collapse v-model="timeCollapse" class="flat-collapse section-row">
              <el-collapse-item name="time">
                <template #title>
                  <div class="collapse-title">
                    <el-icon><Calendar /></el-icon>
                    <span class="collapse-name">时间安排</span>
                    <span class="collapse-tip">点击{{ timeCollapse.includes('time') ? '收起' : '展开' }}</span>
                  </div>
                </template>
                <div class="collapse-content">
              <div class="form-grid">
                <el-form-item label="报名开始" required>
                  <el-date-picker v-model="basic.signupStartAt" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width: 100%" />
                </el-form-item>
                <el-form-item label="报名截止" required>
                  <el-date-picker v-model="basic.signupEndAt" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width: 100%" />
                </el-form-item>
                <el-form-item label="活动开始" required>
                  <el-date-picker v-model="basic.startAt" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width: 100%" />
                </el-form-item>
                <el-form-item label="活动结束" required>
                  <el-date-picker v-model="basic.endAt" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width: 100%" />
                </el-form-item>
              </div>
                </div>
              </el-collapse-item>
            </el-collapse>

            <el-collapse v-model="locationCollapse" class="flat-collapse section-row">
              <el-collapse-item name="location">
                <template #title>
                  <div class="collapse-title">
                    <el-icon><Location /></el-icon>
                    <span class="collapse-name">地点</span>
                    <span class="collapse-tip">点击{{ locationCollapse.includes('location') ? '收起' : '展开' }}</span>
                  </div>
                </template>
                <div class="collapse-content">
              <div class="location-picker-bar">
                <el-button v-if="!readonly" type="primary" plain @click="openLocationPicker('activity')">
                  地图选点
                </el-button>
                <a
                  v-if="mapPreviewUrl(basic.latitude, basic.longitude, basic.locationName)"
                  :href="mapPreviewUrl(basic.latitude, basic.longitude, basic.locationName)"
                  target="_blank"
                  rel="noopener"
                  class="map-preview-link"
                >
                  在地图中查看
                </a>
                <span v-else-if="!readonly" class="map-picker-tip">也可以手动填写经纬度</span>
              </div>
              <div class="form-grid">
                <el-form-item label="地点名称" required>
                  <el-input v-model="basic.locationName" />
                </el-form-item>
                <el-form-item label="详细地址">
                  <el-input v-model="basic.address" />
                </el-form-item>
                <el-form-item label="纬度">
                  <el-input-number v-model="basic.latitude" :precision="6" :step="0.000001" style="width: 100%" />
                </el-form-item>
                <el-form-item label="经度">
                  <el-input-number v-model="basic.longitude" :precision="6" :step="0.000001" style="width: 100%" />
                </el-form-item>
              </div>
                </div>
              </el-collapse-item>
            </el-collapse>

            <el-collapse v-model="rulesCollapse" class="flat-collapse section-row">
              <el-collapse-item name="rules">
                <template #title>
                  <div class="collapse-title">
                    <el-icon><Tickets /></el-icon>
                    <span class="collapse-name">报名规则</span>
                    <span class="collapse-tip">点击{{ rulesCollapse.includes('rules') ? '收起' : '展开' }}</span>
                  </div>
                </template>
                <div class="collapse-content">
              <div class="form-grid">
                <el-form-item label="报名模式">
                  <el-select v-model="basic.registrationMode" style="width: 100%">
                    <el-option v-for="(label, value) in modeText" :key="value" :label="label" :value="value" />
                  </el-select>
                </el-form-item>
                <el-form-item label="总名额">
                  <el-input-number
                    v-model="basic.quota"
                    :min="0"
                    style="width: 100%"
                    @change="handleTotalQuotaChange"
                  />
                </el-form-item>
                <el-form-item label="报名费（元）">
                  <el-input-number v-model="basic.feeYuan" :min="0" :precision="2" style="width: 100%" />
                </el-form-item>
                <el-form-item label="支付超时（分钟）">
                  <el-input-number v-model="basic.paymentTimeoutMinutes" :min="1" style="width: 100%" />
                </el-form-item>
                <el-form-item label="开始前自动提醒">
                  <el-switch v-model="basic.remindEnabled" />
                </el-form-item>
                <el-form-item label="提醒提前分钟">
                  <el-input-number
                    v-model="basic.remindBeforeMinutes"
                    :min="1"
                    :max="10080"
                    :disabled="!basic.remindEnabled"
                    style="width: 100%"
                  />
                </el-form-item>
                <el-form-item label="允许候补">
                  <el-switch v-model="basic.waitlistEnabled" />
                </el-form-item>
                <el-form-item label="待审核占名额">
                  <el-switch v-model="basic.pendingOccupiesQuota" />
                </el-form-item>
                <el-form-item label="已提交列表和数量" class="full">
                  <el-select v-model="basic.submitListVisibility" style="width: 100%">
                    <el-option label="隐藏（仅管理员可见）" value="hidden" />
                    <el-option label="人数头像和昵称" value="avatar_nickname" />
                    <el-option label="人数和头像" value="avatar" />
                    <el-option label="人数" value="count" />
                  </el-select>
                </el-form-item>
                <el-form-item label="活动报名须知" class="full">
                  <el-input
                    v-model="basic.registrationNotice"
                    type="textarea"
                    :rows="5"
                    maxlength="2000"
                    placeholder="请输入活动报名须知"
                  />
                </el-form-item>
                <el-form-item label="同一微信号可报名人数" class="full">
                  <el-input-number
                    v-model="basic.maxRegistrationsPerUser"
                    :min="1"
                    :max="10"
                    :step="1"
                    step-strictly
                    style="width: 180px"
                  />
                  <span class="muted-tip" style="margin-left: 12px">
                    同一微信号在本活动最多可有效报名的人数，默认 1 人，范围 1~10 人
                  </span>
                </el-form-item>
              </div>
                </div>
              </el-collapse-item>
            </el-collapse>

            <el-collapse v-model="displayCollapse" class="flat-collapse section-row">
              <el-collapse-item name="display">
                <template #title>
                  <div class="collapse-title">
                    <el-icon><Document /></el-icon>
                    <span class="collapse-name">提交后展示</span>
                    <span class="collapse-tip">点击{{ displayCollapse.includes('display') ? '收起' : '展开' }}</span>
                  </div>
                </template>
                <div class="collapse-content">
              <div class="form-grid">
                <el-form-item label="展示时机" class="full">
                  <el-select v-model="basic.submitDisplayTiming" style="width: 100%">
                    <el-option label="提交后展示" value="after_submit" />
                    <el-option label="报名成功后展示" value="after_approved" />
                  </el-select>
                </el-form-item>
                <el-form-item label="图文说明" class="full">
                  <el-input
                    v-model="basic.submitDisplayContent"
                    type="textarea"
                    :rows="5"
                    placeholder="支持 HTML，可填写图文说明"
                  />
                </el-form-item>
                <el-form-item label="展示图片" class="full">
                  <div class="gallery-upload">
                    <div
                      v-for="(image, index) in submitDisplayImages"
                      :key="image"
                      class="gallery-item"
                    >
                      <el-image
                        :src="image"
                        fit="cover"
                        :preview-src-list="submitDisplayImages"
                        :initial-index="index"
                      />
                      <el-button
                        v-if="!readonly"
                        class="gallery-remove"
                        circle
                        size="small"
                        type="danger"
                        @click="removeDisplayImage(index)"
                      >
                        ×
                      </el-button>
                    </div>
                    <el-upload
                      v-if="!readonly"
                      multiple
                      :show-file-list="false"
                      accept="image/jpeg,image/png,image/webp"
                      :before-upload="beforeCoverUpload"
                      :http-request="handleDisplayImageUpload"
                    >
                      <el-button :loading="displayImageUploading">上传图片</el-button>
                    </el-upload>
                  </div>
                  <div class="cover-tip">
                    3:2，单张≤5MB，非 3:2 自动拉伸填充，可上传多张图片；符合展示时机的用户在小程序报名结果页和报名详情页可见图文说明和图片
                  </div>
                </el-form-item>
              </div>
                </div>
              </el-collapse-item>
            </el-collapse>

            <el-collapse v-model="contactCollapse" class="flat-collapse section-row">
              <el-collapse-item name="contact">
                <template #title>
                  <div class="collapse-title">
                    <el-icon><User /></el-icon>
                    <span class="collapse-name">联系方式</span>
                    <span class="collapse-tip">点击{{ contactCollapse.includes('contact') ? '收起' : '展开' }}</span>
                  </div>
                </template>
                <div class="collapse-content">
              <div class="form-grid">
                <el-form-item label="主办方">
                  <el-input v-model="basic.organizer" />
                </el-form-item>
                <el-form-item label="联系人">
                  <el-input v-model="basic.contactName" />
                </el-form-item>
                <el-form-item label="联系电话">
                  <el-input v-model="basic.contactPhone" />
                </el-form-item>
              </div>
                </div>
              </el-collapse-item>
            </el-collapse>

          </div>
        </el-form>

      <el-collapse v-model="sessionCollapse" class="flat-collapse session-collapse">
        <el-collapse-item name="sessions">
          <template #title>
            <div class="collapse-title">
              <el-icon><Tickets /></el-icon>
              <span class="collapse-name">活动场次</span>
              <el-tag size="small" :type="sessions.length ? 'success' : 'info'">
                {{ sessions.length ? `已设置 ${sessions.length} 个场次` : '默认 1 场' }}
              </el-tag>
              <span class="collapse-tip">点击{{ sessionCollapse.includes('sessions') ? '收起' : '展开' }}</span>
            </div>
          </template>
          <div class="collapse-content">
            <div class="toolbar session-toolbar">
              <template v-if="!readonly">
                <el-button type="primary" @click="openCreateSession">新增场次</el-button>
                <span v-if="isNew" class="new-tip">
                  未单独设置时默认带出第1场，保存活动时一并创建；继续新增会自动命名为第2场、第3场…
                </span>
                <span v-else class="new-tip">
                  未设置场次时默认带出第1场，保存或发布时自动创建；新增场次自动递增命名
                </span>
              </template>
            </div>
            <el-table :data="displaySessions" border empty-text="暂无场次">
              <el-table-column label="场次" min-width="105">
                <template #default="{ row }">
                  {{ row.name }}
                  <el-tag v-if="row.id === VIRTUAL_SESSION_ID" size="small" type="info">默认</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="开始" width="150">
                <template #default="{ row }">{{ formatDateTime(row.startAt) }}</template>
              </el-table-column>
              <el-table-column label="结束" width="150">
                <template #default="{ row }">{{ formatDateTime(row.endAt) }}</template>
              </el-table-column>
              <el-table-column label="名额" width="95">
                <template #default="{ row }">{{ row.approvedCount }} / {{ row.quota }}</template>
              </el-table-column>
              <el-table-column label="地点" min-width="200" show-overflow-tooltip>
                <template #default="{ row }">{{ row.locationName || basic.locationName || '-' }}</template>
              </el-table-column>
              <el-table-column label="报名表单" min-width="170">
                <template #default="{ row, $index }">
                  <el-select
                    :model-value="row.formId || defaultFormIdForSession()"
                    size="small"
                    :disabled="readonly || !savedFormOptions.length"
                    :placeholder="savedFormOptions.length ? '请选择表单' : '暂无表单'"
                    style="width: 100%"
                    @change="changeSessionForm(row, $index, $event)"
                  >
                    <el-option
                      v-for="form in savedFormOptions"
                      :key="form.formId!"
                      :label="form.title"
                      :value="form.formId!"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="状态" width="78">
                <template #default="{ row }">
                  <el-tag :type="row.status === 1 ? 'success' : 'info'">{{ row.status === 1 ? '启用' : '停用' }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column v-if="!readonly" label="操作" width="118">
                <template #default="{ row, $index }">
                  <el-button link type="primary" @click="openEditSession(row, $index)">编辑</el-button>
                  <el-button
                    v-if="row.id !== VIRTUAL_SESSION_ID"
                    link
                    type="danger"
                    @click="removeSession(row)"
                  >
                    删除
                  </el-button>
                </template>
              </el-table-column>
            </el-table>
          </div>
        </el-collapse-item>
      </el-collapse>

      <el-collapse v-model="formCollapse" class="flat-collapse form-collapse">
        <el-collapse-item name="form">
          <template #title>
            <div class="collapse-title">
              <el-icon><Document /></el-icon>
              <span class="collapse-name">报名表单</span>
              <el-tag size="small" :type="forms.length ? 'success' : 'info'">
                {{ forms.length ? `已配置 ${forms.length} 个表单` : '未配置表单' }}
              </el-tag>
              <span class="collapse-tip">点击{{ formCollapse.includes('form') ? '收起' : '展开' }}</span>
            </div>
          </template>
          <div class="collapse-content form-collapse-content">
        <div class="form-head-row">
          <div class="card-head-title">
            <el-tag v-if="activeForm" type="info" size="small">
              当前：{{ activeForm.title }} · v{{ activeForm.version }}
            </el-tag>
            <el-tag v-else type="warning" size="small">新表单（未保存）</el-tag>
          </div>
          <div v-if="!readonly" class="toolbar-actions">
            <el-button type="primary" @click="saveCurrentForm()">保存表单</el-button>
            <el-button
              v-if="activeForm"
              type="danger"
              plain
              @click="removeCurrentForm"
            >
              删除当前表单
            </el-button>
            <el-button @click="newFormConfig">新建表单配置</el-button>
          </div>
        </div>

        <div class="form-config-bar">
          <span class="preset-label">
            {{ readonly ? '表单配置单（所有活动共享，点击切换查看）：' : '表单配置单（所有活动共享，点击切换编辑）：' }}
          </span>
          <div class="field-picker-list">
            <el-button
              v-for="form in forms"
              :key="form.formId || form.title"
              :type="activeFormId === form.formId ? 'primary' : 'default'"
              :plain="activeFormId !== form.formId"
              class="field-picker-item"
              @click="selectSavedForm(form)"
            >
              {{ form.title }}
            </el-button>
            <el-button
              v-if="!activeForm && !readonly"
              type="primary"
              plain
              class="field-picker-item"
            >
              新表单（未保存）
            </el-button>
          </div>
          <span class="muted-tip">保存后的表单会生成全局表单项，所有活动都可在场次中选择使用</span>
        </div>

        <div v-if="!readonly" class="preset-bar">
          <div class="preset-bar-head">
            <span class="preset-label">选择表单字段（点击添加，已选中的再次点击可取消）：</span>
            <div class="preset-bar-actions">
              <el-button type="primary" plain size="small" @click="openCreateField">
                新增字段
              </el-button>
              <el-button link type="danger" :disabled="!formFields.length" @click="clearFormFields">
                清空字段
              </el-button>
            </div>
          </div>
          <div class="field-picker-list">
            <el-button
              v-for="field in fieldLibrary"
              :key="field.key"
              :type="isFieldSelected(field.key) ? 'primary' : 'default'"
              :plain="!isFieldSelected(field.key)"
              class="field-picker-item"
              @click="toggleField(field)"
            >
              {{ field.label }}
            </el-button>
          </div>
        </div>

        <div class="form-meta-row">
          <span class="form-name-label">表单名称</span>
          <el-input
            v-model="formTitle"
            :disabled="readonly"
            placeholder="请输入表单名称"
            maxlength="100"
            style="width: 280px"
          />
          <span class="muted-tip">
            {{ readonly
              ? `共 ${formFields.length} 个字段`
              : `共 ${formFields.length} 个字段，点击上方字段添加后可继续编辑、调整顺序；保存表单后生成表单项供场次选择` }}
          </span>
        </div>

        <el-table :data="formFields" border empty-text="暂无字段，请点击上方字段快速添加">
          <el-table-column prop="label" label="字段名称" min-width="180" />
          <el-table-column prop="type" label="类型" width="110" />
          <el-table-column label="必填" width="80">
            <template #default="{ row }">{{ row.required ? '是' : '否' }}</template>
          </el-table-column>
          <el-table-column label="选项" min-width="160">
            <template #default="{ row }">
              {{ (row.options || []).map((item: any) => item.label).join(' / ') || '-' }}
            </template>
          </el-table-column>
          <el-table-column v-if="!readonly" label="操作" width="170">
            <template #default="{ row, $index }">
              <el-button link type="primary" @click="openEditField(row, $index)">编辑</el-button>
              <el-button link :disabled="$index === 0" @click="moveField($index, -1)">上移</el-button>
              <el-button link :disabled="$index === formFields.length - 1" @click="moveField($index, 1)">下移</el-button>
            </template>
          </el-table-column>
        </el-table>
          </div>
        </el-collapse-item>
      </el-collapse>

      <el-collapse v-model="messageCollapse" class="flat-collapse section-row">
        <el-collapse-item name="message">
          <template #title>
            <div class="collapse-title">
              <el-icon><Bell /></el-icon>
              <span class="collapse-name">消息推送</span>
              <span class="collapse-tip">点击{{ messageCollapse.includes('message') ? '收起' : '展开' }}</span>
            </div>
          </template>
          <div class="collapse-content">
            <ActivityMessagePanel
              v-if="!isNew"
              :activity-id="activityId"
              :basic="basic"
              :sessions="sessions"
            />
            <el-empty v-else description="保存活动后可配置消息推送" :image-size="60" />
          </div>
        </el-collapse-item>
      </el-collapse>

      <el-collapse v-model="checkinCollapse" class="flat-collapse checkin-collapse">
        <el-collapse-item name="checkin">
          <template #title>
            <div class="collapse-title">
              <el-icon><Setting /></el-icon>
              <span class="collapse-name">签到设置</span>
              <el-tag size="small" :type="basic.checkinEnabled ? 'success' : 'info'">
                {{ basic.checkinEnabled ? '已开启' : '未开启' }}
              </el-tag>
              <span class="collapse-tip">
                点击{{ checkinCollapse.includes('checkin') ? '收起' : '展开' }}
              </span>
            </div>
          </template>
          <div class="collapse-content">
            <el-form label-width="140px" class="edit-form">
              <div class="form-grid">
                <el-form-item label="开启签到">
                  <el-switch v-model="basic.checkinEnabled" />
                </el-form-item>
                <el-form-item label="签到方式" class="full">
                  <el-checkbox-group v-model="basic.checkinMethods">
                    <el-checkbox value="qrcode">扫码</el-checkbox>
                    <el-checkbox value="location">定位</el-checkbox>
                    <el-checkbox value="code">签到码</el-checkbox>
                  </el-checkbox-group>
                </el-form-item>
                <el-form-item label="开始前（分钟）">
                  <el-input-number v-model="basic.checkinBeforeMinutes" :min="0" style="width: 100%" />
                </el-form-item>
                <el-form-item label="结束后（分钟）">
                  <el-input-number v-model="basic.checkinAfterMinutes" :min="0" style="width: 100%" />
                </el-form-item>
                <el-form-item label="定位半径（米）">
                  <el-input-number v-model="basic.checkinRadius" :min="1" style="width: 100%" />
                </el-form-item>
              </div>
            </el-form>
          </div>
        </el-collapse-item>
      </el-collapse>
    </div>

    <LocationPicker
      v-model="locationPickerVisible"
      :title="locationPickerTarget === 'session' ? '场次地图选点' : '活动地图选点'"
      :initial-name="pickerInitial.name"
      :initial-address="pickerInitial.address"
      :initial-latitude="pickerInitial.latitude"
      :initial-longitude="pickerInitial.longitude"
      @confirm="applyPickedLocation"
    />

    <el-dialog v-model="sessionDialog" :title="editingSessionId ? '编辑场次' : '新增场次'" width="620px" top="6vh">
      <div class="session-dialog-tools">
        <el-button plain :disabled="!canCopyPrevious" @click="copyPreviousSession">
          带出上一场数据
        </el-button>
        <span class="new-tip">
          复制上一场的时间、名额、地点和状态；场次名称保持自动递增
        </span>
      </div>
      <el-form label-width="90px">
        <el-form-item label="名称" required>
          <el-input v-model="sessionForm.name" />
        </el-form-item>
        <el-form-item label="开始" required>
          <el-date-picker v-model="sessionForm.startAt" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width: 100%" />
        </el-form-item>
        <el-form-item label="结束" required>
          <el-date-picker v-model="sessionForm.endAt" type="datetime" value-format="YYYY-MM-DDTHH:mm:ss" style="width: 100%" />
        </el-form-item>
        <el-form-item label="名额" required>
          <el-input-number v-model="sessionForm.quota" :min="1" />
        </el-form-item>
        <el-form-item label="报名表单">
          <el-select
            v-model="sessionForm.formId"
            clearable
            placeholder="默认使用活动表单"
            style="width: 100%"
          >
            <el-option
              v-for="form in savedFormOptions"
              :key="form.formId!"
              :label="form.title"
              :value="form.formId!"
            />
          </el-select>
          <span v-if="!savedFormOptions.length" class="new-tip">
            请先在“报名表单”区域保存表单，场次才能选择
          </span>
        </el-form-item>
        <el-form-item label="场次地点">
          <div class="session-location-row">
            <el-input
              v-model="sessionForm.locationName"
              placeholder="留空沿用活动地点"
            />
            <el-button plain @click="openLocationPicker('session')">地图选点</el-button>
          </div>
          <el-button link type="primary" @click="clearSessionLocation">
            沿用活动地点
          </el-button>
          <span v-if="sessionUsesActivityLocation" class="session-location-tip">
            当前沿用：{{ basic.locationName || '未填写活动地点' }}
          </span>
        </el-form-item>
        <el-form-item label="详细地址">
          <el-input v-model="sessionForm.address" placeholder="留空沿用活动地址" />
        </el-form-item>
        <el-form-item label="纬度">
          <el-input-number
            v-model="sessionForm.latitude"
            :precision="6"
            :step="0.000001"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="经度">
          <el-input-number
            v-model="sessionForm.longitude"
            :precision="6"
            :step="0.000001"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="sessionForm.sort" />
        </el-form-item>
        <el-form-item label="状态">
          <el-switch v-model="sessionForm.status" :active-value="1" :inactive-value="0" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="sessionDialog = false">取消</el-button>
        <el-button type="primary" @click="saveSession">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="fieldDialog" :title="editingFieldIndex >= 0 ? '编辑字段' : '新增字段'" width="520px">
      <el-form label-width="90px">
        <el-form-item label="名称" required>
          <el-input v-model="fieldForm.label" />
        </el-form-item>
        <el-form-item label="类型" required>
          <el-select v-model="fieldForm.type" style="width: 100%">
            <el-option v-for="item in fieldTypes" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="必填">
          <el-switch v-model="fieldForm.required" />
        </el-form-item>
        <el-form-item label="显示条件">
          <div class="conditional-row">
            <el-select
              v-model="fieldForm.conditionalField"
              clearable
              placeholder="总是显示"
              style="width: 170px"
            >
              <el-option
                v-for="item in conditionalCandidates"
                :key="item.key"
                :label="item.label"
                :value="item.key"
              />
            </el-select>
            <el-select
              v-model="fieldForm.conditionalOperator"
              :disabled="!fieldForm.conditionalField"
              style="width: 90px"
            >
              <el-option label="等于" value="eq" />
              <el-option label="不等于" value="ne" />
            </el-select>
            <el-input
              v-model="fieldForm.conditionalValue"
              :disabled="!fieldForm.conditionalField"
              placeholder="条件值"
              style="width: 140px"
            />
          </div>
        </el-form-item>
        <el-form-item label="占位提示">
          <el-input v-model="fieldForm.placeholder" />
        </el-form-item>
        <el-form-item v-if="choiceTypes.includes(fieldForm.type)" label="选项">
          <el-input v-model="fieldForm.optionsText" type="textarea" :rows="5" placeholder="每行一个：标签=值" />
        </el-form-item>
        <el-form-item label="帮助说明">
          <el-input v-model="fieldForm.helpText" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="fieldDialog = false">取消</el-button>
        <el-button type="primary" @click="saveField">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="staffDialogVisible" title="活动工作人员" width="760px">
      <div v-loading="staffLoading">
        <el-alert
          title="为活动分配管理或签到工作人员，保存后会替换当前活动的全部工作人员分配。"
          type="info"
          :closable="false"
          show-icon
          class="staff-tip"
        />
        <el-table :data="staffAdmins" size="small" max-height="420">
          <el-table-column prop="username" label="账号" width="120" />
          <el-table-column label="姓名" width="200" class-name="nowrap-cell">
            <template #default="{ row }">{{ row.realName || '-' }}</template>
          </el-table-column>
          <el-table-column label="系统角色" min-width="150">
            <template #default="{ row }">
              {{ adminRoleText(row.roleCodes) }}
            </template>
          </el-table-column>
          <el-table-column label="活动角色" width="150">
            <template #default="{ row }">
              <el-select
                v-model="staffRoleMap[row.id]"
                clearable
                placeholder="不分配"
                style="width: 130px"
              >
                <el-option label="活动管理" value="manager" />
                <el-option label="签到核销" value="checkin" />
              </el-select>
            </template>
          </el-table-column>
        </el-table>
      </div>
      <template #footer>
        <el-button @click="staffDialogVisible = false">取消</el-button>
        <el-button type="primary" :loading="staffSaving" @click="saveStaff">
          保存
        </el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.activity-editor {
  --brand: #409eff;
  --brand-soft: #ecf5ff;
  --line: #e4e9f0;
  --muted: #8b9098;
}

.header-card {
  margin-bottom: 16px;
  border: 1px solid var(--line);
  border-radius: 14px;
  background: linear-gradient(135deg, #ffffff 0%, #f4f9ff 100%);
  box-shadow: 0 10px 28px rgba(64, 158, 255, 0.06);
}

.header-card :deep(.el-card__body) {
  padding: 20px 24px;
}

.header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
}

.header-left {
  display: flex;
  align-items: center;
  gap: 12px;
}

.title {
  color: #1f2329;
  font-size: 18px;
  font-weight: 600;
}

.hero-row {
  display: flex;
  align-items: flex-start;
  gap: 24px;
  margin-top: 20px;
  padding-top: 20px;
  border-top: 1px dashed #e3eef9;
}

.hero-cover {
  flex: 0 0 auto;
  align-self: flex-start;
  overflow: hidden;
  border-radius: 10px;
  background: #f0f6fc;
}

.hero-cover-image {
  display: block;
  width: auto;
  height: auto;
  max-width: 460px;
  max-height: 360px;
  border-radius: 10px;
}

.cover-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  width: 460px;
  height: 306px;
  color: #9fb6cc;
  font-size: 13px;
}

.hero-main {
  flex: 1;
  min-width: 0;
}

.hero-kicker {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}

.category-pill {
  display: inline-flex;
  align-items: center;
  height: 24px;
  padding: 0 10px;
  border-radius: 999px;
  color: var(--brand);
  background: var(--brand-soft);
  font-size: 12px;
  font-weight: 600;
}

.edit-hint {
  color: var(--muted);
  font-size: 12px;
}

.hero-title {
  margin: 0;
  color: #1f2329;
  font-size: 26px;
  font-weight: 700;
  line-height: 1.35;
}

.hero-subtitle {
  margin: 8px 0 0;
  color: #5c6168;
  font-size: 14px;
  line-height: 1.7;
}

.hero-facts {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 16px;
  margin-top: 16px;
}

.fact {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border: 1px solid #e8f1fb;
  border-radius: 8px;
  background: rgba(255, 255, 255, 0.75);
}

.fact :deep(.el-icon) {
  margin-top: 2px;
  color: var(--brand);
}

.fact span {
  display: block;
  margin-bottom: 3px;
  color: var(--muted);
  font-size: 12px;
}

.fact strong {
  color: #303133;
  font-size: 14px;
  font-weight: 600;
  line-height: 1.5;
}

.stats-strip {
  display: grid;
  grid-template-columns: repeat(5, minmax(0, 1fr));
  gap: 10px;
  margin-top: 18px;
  padding-top: 18px;
  border-top: 1px dashed #e3eef9;
}

.stat-block {
  padding: 12px 14px;
  border: 1px solid #e8f1fb;
  border-radius: 10px;
  background: rgba(255, 255, 255, 0.8);
}

.stat-block > span {
  color: var(--muted);
  font-size: 12px;
}

.stat-block strong {
  display: block;
  margin-top: 6px;
  color: var(--brand);
  font-size: 22px;
  line-height: 1;
}

.stat-block small {
  margin-left: 2px;
  color: #5a8cc7;
  font-size: 12px;
}

.stat-block em {
  display: block;
  margin-top: 6px;
  color: #a0a4aa;
  font-size: 12px;
  font-style: normal;
}

.edit-flat {
  display: flex;
  flex-direction: column;
  gap: 16px;
}

.readonly-mode .el-input,
.readonly-mode .el-select,
.readonly-mode .el-input-number,
.readonly-mode .el-date-editor,
.readonly-mode .el-switch,
.readonly-mode .el-checkbox-group {
  pointer-events: none;
}

.readonly-mode .el-input__wrapper,
.readonly-mode .el-select__wrapper,
.readonly-mode .el-textarea__inner {
  background-color: #f5f7fa;
  box-shadow: 0 0 0 1px #e4e7ed inset;
}

.flat-collapse {
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 4px 16px rgba(31, 35, 41, 0.03);
  overflow: hidden;
}

.flat-collapse :deep(.el-collapse-item__header) {
  height: 56px;
  padding: 0 20px;
  border-bottom: none;
  background: #fff;
}

.flat-collapse :deep(.el-collapse-item__wrap) {
  border-bottom: none;
}

.flat-collapse :deep(.el-collapse-item__content) {
  padding: 0 20px 20px;
}

.collapse-title {
  display: flex;
  align-items: center;
  gap: 10px;
  width: 100%;
  color: #303133;
  font-size: 15px;
  font-weight: 600;
}

.collapse-title :deep(.el-icon) {
  color: var(--brand);
}

.collapse-tip {
  margin-left: auto;
  margin-right: 12px;
  color: var(--muted);
  font-size: 12px;
  font-weight: 400;
}

.session-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
}

.new-tip {
  color: var(--muted);
  font-size: 12px;
}

.form-collapse-content {
  display: flex;
  flex-direction: column;
  gap: 12px;
}

.checkin-collapse,
.section-row {
  grid-column: 1 / -1;
}

.form-head-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
}

.form-head {
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 12px;
  margin-bottom: 0;
}

.card-head-title {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.toolbar-actions {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
}

.preset-bar {
  padding: 12px 14px;
  border: 1px dashed #cfe3fb;
  border-radius: 10px;
  background: #f7fbff;
}

.preset-bar-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 10px;
}

.preset-label {
  color: #5d6b7a;
  font-size: 13px;
}

.preset-bar-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-shrink: 0;
}

.field-picker-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}

.field-picker-item {
  margin-left: 0 !important;
}

.field-picker-item.el-button--primary {
  font-weight: 600;
}

.form-meta-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 12px;
}

.form-name-label {
  color: #5d6b7a;
  font-size: 13px;
  font-weight: 600;
}

.form-config-bar {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 12px 14px;
  border: 1px solid #d9ecff;
  border-radius: 10px;
  background: #f7fbff;
}

.form-default-tag {
  margin-left: 6px;
}

.muted-tip {
  color: var(--muted);
  font-size: 12px;
}

.section-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 16px;
}

.form-card {
  padding: 20px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 4px 16px rgba(31, 35, 41, 0.03);
}

.form-card.wide {
  grid-column: 1 / -1;
}

.card-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 16px;
  padding-bottom: 12px;
  border-bottom: 1px solid #eef2f7;
  color: #303133;
  font-size: 16px;
  font-weight: 600;
}

.card-head :deep(.el-icon) {
  color: var(--brand);
}

.form-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  column-gap: 20px;
}

.form-grid :deep(.el-form-item) {
  margin-bottom: 18px;
}

.form-grid :deep(.el-form-item__label) {
  white-space: nowrap;
}

.form-grid :deep(.full) {
  grid-column: 1 / -1;
}

.more-settings {
  margin-top: 16px;
  padding: 0 20px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
}

.more-settings :deep(.el-collapse-item__header) {
  color: #5f646b;
  font-size: 14px;
  font-weight: 500;
}

.more-settings :deep(.el-collapse-item__content) {
  padding-bottom: 20px;
}

.location-picker-bar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 16px;
  padding: 10px 12px;
  border: 1px solid #e8f1fb;
  border-radius: 8px;
  background: #f7fbff;
}

.map-preview-link {
  color: #409eff;
  font-size: 13px;
  text-decoration: none;
}

.map-preview-link:hover {
  text-decoration: underline;
}

.map-picker-tip {
  color: #8b9098;
  font-size: 12px;
}

.session-location-row {
  display: flex;
  gap: 8px;
  width: 100%;
}

.session-location-row :deep(.el-input) {
  flex: 1;
}

.session-location-tip {
  margin-left: 10px;
  color: var(--muted);
  font-size: 12px;
}

.session-dialog-tools {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 10px;
  margin-bottom: 14px;
  padding: 10px 12px;
  border: 1px dashed #cfe3fb;
  border-radius: 8px;
  background: #f7fbff;
}

.toolbar {
  margin-bottom: 12px;
}

.form-toolbar {
  display: flex;
  justify-content: space-between;
  align-items: center;
}

.form-meta {
  display: flex;
  align-items: center;
  gap: 8px;
}

@media (max-width: 1280px) {
  .hero-row {
    flex-direction: column;
  }

  .hero-cover {
    flex-basis: auto;
    width: 100%;
    max-width: 460px;
  }

  .stats-strip {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}

@media (max-width: 900px) {
  .section-grid,
  .form-grid,
  .hero-facts {
    grid-template-columns: 1fr;
  }

  .form-card.wide {
    grid-column: auto;
  }

  .form-grid :deep(.full) {
    grid-column: auto;
  }
}
</style>


<style scoped>
.cover-upload {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}
.cover-preview {
  display: block;
  width: auto;
  height: auto;
  max-width: 240px;
  max-height: 240px;
  border-radius: 6px;
  border: 1px solid #ebeef5;
  background: #f5f7fa;
}
.cover-tip {
  width: 100%;
  color: #909399;
  font-size: 12px;
  line-height: 1.5;
}
.gallery-upload {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 12px;
}
.gallery-item {
  position: relative;
  width: 120px;
  height: 80px;
  overflow: hidden;
  border: 1px solid #ebeef5;
  border-radius: 6px;
}
.gallery-item :deep(.el-image) {
  width: 100%;
  height: 100%;
}
.gallery-remove {
  position: absolute;
  top: 4px;
  right: 4px;
}
.conditional-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  width: 100%;
}
.staff-tip {
  margin-bottom: 12px;
}
:deep(.nowrap-cell .cell) {
  white-space: nowrap;
}
</style>
