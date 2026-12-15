<script setup lang="ts">
import {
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
  createSession,
  deleteSession,
  freezeActivity,
  getActivity,
  getActivityStaff,
  getCategories,
  getForm,
  getSessions,
  offlineActivity,
  publishActivity,
  publishForm,
  saveActivityStaff,
  saveForm,
  unfreezeActivity,
  updateActivity,
  uploadActivityCover,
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
import LocationPicker from '@/components/LocationPicker.vue'

const route = useRoute()
const router = useRouter()
const activityId = computed(() => (route.params.id ? String(route.params.id) : ''))
const isNew = computed(() => !activityId.value)

const loading = ref(false)
const saving = ref(false)
const categories = ref<Category[]>([])
const sessions = ref<SessionInfo[]>([])
const formInfo = ref<FormInfo | null>(null)
const formFields = ref<FormField[]>([])
const formTitle = ref('报名信息')
const formDescription = ref('')
const activeTab = ref('basic')
const version = ref(0)
const status = ref('draft')
const activityMeta = ref<ActivityDetail | null>(null)
const adminStatus = ref('preparing')
const adminStatusTextValue = ref('准备中')
const baselineSnapshot = ref('')
const baselineFormSnapshot = ref('')
const existingImages = ref<string[]>([])
const coverUploading = ref(false)
const galleryUploading = ref(false)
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
  feeYuan: 0,
  paymentTimeoutMinutes: 15,
  remindBeforeMinutes: 1440,
  checkinEnabled: false,
  checkinMethods: [] as string[],
  checkinBeforeMinutes: 30,
  checkinAfterMinutes: 0,
  checkinRadius: 500 as number | undefined,
  shareTitle: '',
  shareImageUrl: '',
  sort: 0,
})

const categoryLabel = computed(
  () => categories.value.find((item) => item.id === basic.categoryId)?.name || '未分类',
)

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

function toLocalInput(date: Date): string {
  const pad = (n: number) => String(n).padStart(2, '0')
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())}T${pad(date.getHours())}:${pad(date.getMinutes())}:00`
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
  basic.categoryId = categories.value[0]?.id || ''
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
    signupStartAt: activity.signupStartAt,
    signupEndAt: activity.signupEndAt,
    startAt: activity.startAt,
    endAt: activity.endAt,
    locationName: activity.location.name,
    address: activity.location.address || '',
    latitude: activity.location.latitude ?? undefined,
    longitude: activity.location.longitude ?? undefined,
    quota: activity.quota ?? undefined,
    registrationMode: activity.registrationMode,
    waitlistEnabled: activity.waitlistEnabled,
    pendingOccupiesQuota: activity.pendingOccupiesQuota,
    requireMemberNo: activity.requireMemberNo,
    feeYuan: activity.fee / 100,
    paymentTimeoutMinutes: activity.paymentTimeoutMinutes,
    remindBeforeMinutes: activity.remindBeforeMinutes,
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
  existingRefundPolicy.value = activity.refundPolicy || null
  activityMeta.value = activity
  version.value = activity.version
  status.value = activity.status
  adminStatus.value = activity.adminStatus
  adminStatusTextValue.value = activity.adminStatusText
  sessions.value = activity.sessions || []
}

function fillForm(form: FormInfo | null) {
  formInfo.value = form
  formTitle.value = form?.title || '报名信息'
  formDescription.value = form?.description || ''
  formFields.value = (form?.fields || []).map((field) => ({ ...field }))
}

function contentSnapshot() {
  return JSON.stringify({
    basic,
    sessions: sessions.value,
    formTitle: formTitle.value,
    formDescription: formDescription.value,
    formFields: formFields.value,
    images: existingImages.value,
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
      fillForm(null)
      baselineSnapshot.value = contentSnapshot()
      baselineFormSnapshot.value = formSnapshot()
      return
    }
    const activity = await getActivity(activityId.value)
    fillBasic(activity)
    const [form, sessionList] = await Promise.all([
      getForm(activityId.value),
      getSessions(activityId.value),
    ])
    fillForm(form)
    sessions.value = sessionList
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
    categoryId: basic.categoryId,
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
    const result = await uploadActivityCover(options.file as File)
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
    ElMessage.warning('请填写标题、封面和分类')
    return
  }
  if (!coordinatesPaired(basic.latitude, basic.longitude)) {
    ElMessage.warning('纬度和经度必须同时填写')
    return
  }
  saving.value = true
  try {
    if (isNew.value) {
      const created = await createActivity(buildPayload())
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
      if (showMessage) ElMessage.success('已保存')
    }
  } finally {
    saving.value = false
  }
}

const publishBlockedReason = computed(() => {
  if (adminStatus.value === 'frozen') return '活动已冻结，请先解冻后再发布'
  if (publishedPhases.includes(adminStatus.value) && !hasChanges.value) {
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
  const changed = hasChanges.value
  const formChanged = hasFormChanges.value
  if (changed) {
    await save(false)
  }
  if (formChanged) {
    await saveFormDraft(false)
    const form = await publishForm(activityId.value)
    fillForm(form)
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

function clearSessionLocation() {
  sessionForm.locationName = ''
  sessionForm.address = ''
  sessionForm.latitude = undefined
  sessionForm.longitude = undefined
}

function openCreateSession() {
  editingSessionId.value = ''
  sessionForm.name = ''
  sessionForm.startAt = basic.startAt
  sessionForm.endAt = basic.endAt
  sessionForm.quota = 50
  sessionForm.locationName = ''
  sessionForm.address = ''
  sessionForm.latitude = undefined
  sessionForm.longitude = undefined
  sessionForm.sort = sessions.value.length
  sessionForm.status = 1
  sessionDialog.value = true
}

function openEditSession(row: SessionInfo) {
  editingSessionId.value = row.id
  sessionForm.name = row.name
  sessionForm.startAt = row.startAt
  sessionForm.endAt = row.endAt
  sessionForm.quota = row.quota
  sessionForm.locationName = row.locationName || ''
  sessionForm.address = row.address || ''
  sessionForm.latitude = row.latitude ?? undefined
  sessionForm.longitude = row.longitude ?? undefined
  sessionForm.sort = row.sort
  sessionForm.status = row.status
  sessionDialog.value = true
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
  const payload = { ...sessionForm }
  if (editingSessionId.value) {
    await updateSession(editingSessionId.value, payload)
  } else {
    await createSession(activityId.value, payload)
  }
  ElMessage.success('场次已保存')
  sessionDialog.value = false
  sessions.value = await getSessions(activityId.value)
}

async function removeSession(row: SessionInfo) {
  await ElMessageBox.confirm(`确认删除场次「${row.name}」？`, '删除场次')
  await deleteSession(row.id)
  ElMessage.success('已删除')
  sessions.value = await getSessions(activityId.value)
}

function openCreateField() {
  editingFieldIndex.value = -1
  fieldForm.key = `field_${formFields.value.length + 1}`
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
  if (!fieldForm.key || !fieldForm.label) {
    ElMessage.warning('请填写字段 key 和名称')
    return
  }
  const field: FormField = {
    key: fieldForm.key,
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

function removeField(index: number) {
  formFields.value.splice(index, 1)
}

function moveField(index: number, delta: number) {
  const target = index + delta
  if (target < 0 || target >= formFields.value.length) return
  const [item] = formFields.value.splice(index, 1)
  formFields.value.splice(target, 0, item)
}

async function saveFormDraft(showMessage = true) {
  if (!activityId.value) {
    ElMessage.warning('请先保存活动')
    return
  }
  const form = await saveForm(activityId.value, {
    title: formTitle.value || '报名信息',
    description: formDescription.value || null,
    fields: formFields.value.map((field, index) => ({ ...field, sort: index })),
  })
  fillForm(form)
  if (showMessage) ElMessage.success('表单已保存')
}

async function handlePublishForm() {
  if (!activityId.value) return
  await saveFormDraft(false)
  const form = await publishForm(activityId.value)
  fillForm(form)
  if (status.value === 'draft') {
    adminStatus.value = 'pending_publish'
    adminStatusTextValue.value = '待发布'
  }
  ElMessage.success('表单已发布')
}

onMounted(load)
</script>

<template>
  <div v-loading="loading" class="activity-editor">
    <el-card class="header-card" shadow="never">
      <div class="header-row">
        <div class="header-left">
          <el-button @click="router.push('/activities')">返回</el-button>
          <span class="title">{{ isNew ? '新建活动' : '编辑活动' }}</span>
          <el-tag v-if="!isNew" :type="adminActivityStatusType(adminStatus)">
            {{ adminActivityStatusText[adminStatus] || adminStatusTextValue || adminStatus }}
          </el-tag>
        </div>
        <div>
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
      </div>

      <div v-if="!isNew" class="hero-row">
        <div class="hero-cover">
          <el-image
            v-if="basic.coverUrl"
            :src="basic.coverUrl"
            :preview-src-list="[basic.coverUrl]"
            fit="cover"
          />
          <div v-else class="cover-empty">暂无封面</div>
        </div>
        <div class="hero-main">
          <div class="hero-kicker">
            <span class="category-pill">{{ categoryLabel }}</span>
            <span class="edit-hint">正在编辑</span>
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

    <el-tabs v-model="activeTab" class="tabs">
      <el-tab-pane label="基本信息" name="basic">
        <el-form label-width="120px" class="edit-form">
          <div class="section-grid">
            <section class="form-card wide">
              <div class="card-head">
                <el-icon><Document /></el-icon>
                <span>活动信息</span>
              </div>
              <div class="form-grid">
                <el-form-item label="活动标题" required class="full">
                  <el-input v-model="basic.title" maxlength="100" />
                </el-form-item>
                <el-form-item label="副标题" class="full">
                  <el-input v-model="basic.subtitle" maxlength="200" />
                </el-form-item>
                <el-form-item label="分类" required>
                  <el-select v-model="basic.categoryId" style="width: 100%">
                    <el-option v-for="item in categories" :key="item.id" :label="item.name" :value="item.id" />
                  </el-select>
                </el-form-item>
                <el-form-item label="活动封面" required class="full">
                  <div class="cover-upload">
                    <el-image
                      v-if="basic.coverUrl"
                      :src="basic.coverUrl"
                      fit="cover"
                      class="cover-preview"
                    />
                    <el-upload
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
                      16:9，建议 1280×720；JPG/PNG/WebP，≤5MB；服务端自动居中裁剪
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
                        fit="cover"
                        :preview-src-list="existingImages"
                        :initial-index="index"
                      />
                      <el-button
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
                    16:9，单张≤5MB；用于小程序活动详情图集展示，可上传多张
                  </div>
                </el-form-item>
              </div>
            </section>

            <section class="form-card">
              <div class="card-head">
                <el-icon><Calendar /></el-icon>
                <span>时间安排</span>
              </div>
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
            </section>

            <section class="form-card">
              <div class="card-head">
                <el-icon><Location /></el-icon>
                <span>地点</span>
              </div>
              <div class="location-picker-bar">
                <el-button type="primary" plain @click="openLocationPicker('activity')">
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
                <span v-else class="map-picker-tip">也可以手动填写经纬度</span>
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
            </section>

            <section class="form-card">
              <div class="card-head">
                <el-icon><Tickets /></el-icon>
                <span>报名规则</span>
              </div>
              <div class="form-grid">
                <el-form-item label="报名模式">
                  <el-select v-model="basic.registrationMode" style="width: 100%">
                    <el-option v-for="(label, value) in modeText" :key="value" :label="label" :value="value" />
                  </el-select>
                </el-form-item>
                <el-form-item label="总名额">
                  <el-input-number v-model="basic.quota" :min="0" style="width: 100%" />
                </el-form-item>
                <el-form-item label="报名费（元）">
                  <el-input-number v-model="basic.feeYuan" :min="0" :precision="2" style="width: 100%" />
                </el-form-item>
                <el-form-item label="支付超时（分钟）">
                  <el-input-number v-model="basic.paymentTimeoutMinutes" :min="1" style="width: 100%" />
                </el-form-item>
                <el-form-item label="提醒提前分钟">
                  <el-input-number v-model="basic.remindBeforeMinutes" :min="0" style="width: 100%" />
                </el-form-item>
                <el-form-item label="允许候补">
                  <el-switch v-model="basic.waitlistEnabled" />
                </el-form-item>
                <el-form-item label="待审核占名额">
                  <el-switch v-model="basic.pendingOccupiesQuota" />
                </el-form-item>
                <el-form-item label="要求会员号">
                  <el-switch v-model="basic.requireMemberNo" />
                </el-form-item>
              </div>
            </section>

            <section class="form-card">
              <div class="card-head">
                <el-icon><Setting /></el-icon>
                <span>签到设置</span>
              </div>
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
            </section>

            <section class="form-card">
              <div class="card-head">
                <el-icon><User /></el-icon>
                <span>联系方式</span>
              </div>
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
            </section>

            <section class="form-card wide">
              <div class="card-head">
                <el-icon><Document /></el-icon>
                <span>活动介绍</span>
              </div>
              <div class="form-grid">
                <el-form-item label="简介" class="full">
                  <el-input v-model="basic.summary" type="textarea" :rows="2" maxlength="500" />
                </el-form-item>
                <el-form-item label="详情" class="full">
                  <el-input v-model="basic.content" type="textarea" :rows="5" placeholder="支持 HTML" />
                </el-form-item>
              </div>
            </section>
          </div>

          <el-collapse class="more-settings">
            <el-collapse-item title="分享与排序（更多设置）" name="more">
              <div class="form-grid">
                <el-form-item label="分享标题">
                  <el-input v-model="basic.shareTitle" />
                </el-form-item>
                <el-form-item label="分享图 URL">
                  <el-input v-model="basic.shareImageUrl" />
                </el-form-item>
                <el-form-item label="排序">
                  <el-input-number v-model="basic.sort" style="width: 100%" />
                </el-form-item>
              </div>
            </el-collapse-item>
          </el-collapse>
        </el-form>
      </el-tab-pane>

      <el-tab-pane label="场次" name="sessions" :disabled="isNew">
        <el-card>
          <div class="toolbar">
            <el-button type="primary" @click="openCreateSession">新增场次</el-button>
          </div>
          <el-table :data="sessions" border>
            <el-table-column prop="name" label="场次" min-width="140" />
            <el-table-column label="开始" width="160">
              <template #default="{ row }">{{ formatDateTime(row.startAt) }}</template>
            </el-table-column>
            <el-table-column label="结束" width="160">
              <template #default="{ row }">{{ formatDateTime(row.endAt) }}</template>
            </el-table-column>
            <el-table-column label="名额" width="120">
              <template #default="{ row }">{{ row.approvedCount }} / {{ row.quota }}</template>
            </el-table-column>
            <el-table-column label="地点" min-width="140">
              <template #default="{ row }">{{ row.locationName || basic.locationName || '-' }}</template>
            </el-table-column>
            <el-table-column label="状态" width="90">
              <template #default="{ row }">
                <el-tag :type="row.status === 1 ? 'success' : 'info'">{{ row.status === 1 ? '启用' : '停用' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="140">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEditSession(row)">编辑</el-button>
                <el-button link type="danger" @click="removeSession(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>

      <el-tab-pane label="报名表单" name="form" :disabled="isNew">
        <el-card>
          <div class="toolbar form-toolbar">
            <div class="form-meta">
              <el-input v-model="formTitle" placeholder="表单标题" style="width: 220px" />
              <el-tag v-if="formInfo" type="info">当前版本 v{{ formInfo.version }} / {{ formInfo.status }}</el-tag>
              <el-tag v-if="formInfo?.hasDraft" type="warning">有草稿</el-tag>
            </div>
            <div>
              <el-button @click="saveFormDraft()">保存表单</el-button>
              <el-button type="success" @click="handlePublishForm">发布表单</el-button>
              <el-button type="primary" @click="openCreateField">新增字段</el-button>
            </div>
          </div>

          <el-table :data="formFields" border>
            <el-table-column prop="label" label="字段名称" min-width="150" />
            <el-table-column prop="key" label="key" width="150" />
            <el-table-column prop="type" label="类型" width="110" />
            <el-table-column label="必填" width="80">
              <template #default="{ row }">{{ row.required ? '是' : '否' }}</template>
            </el-table-column>
            <el-table-column label="选项" min-width="160">
              <template #default="{ row }">
                {{ (row.options || []).map((item: any) => item.label).join(' / ') || '-' }}
              </template>
            </el-table-column>
            <el-table-column label="操作" width="220">
              <template #default="{ row, $index }">
                <el-button link type="primary" @click="openEditField(row, $index)">编辑</el-button>
                <el-button link :disabled="$index === 0" @click="moveField($index, -1)">上移</el-button>
                <el-button link :disabled="$index === formFields.length - 1" @click="moveField($index, 1)">下移</el-button>
                <el-button link type="danger" @click="removeField($index)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-tab-pane>
    </el-tabs>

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
        <el-form-item label="key" required>
          <el-input v-model="fieldForm.key" placeholder="字母开头，如 name" />
        </el-form-item>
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
                :label="`${item.label} (${item.key})`"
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
  flex: 0 0 460px;
  width: 460px;
  height: auto;
  aspect-ratio: 16 / 9;
  align-self: flex-start;
  overflow: hidden;
  border-radius: 10px;
  background: #f0f6fc;
}

.hero-cover :deep(.el-image) {
  width: 100%;
  height: 100%;
}

.cover-empty {
  display: flex;
  align-items: center;
  justify-content: center;
  height: 100%;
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

.tabs {
  background: transparent;
}

.tabs :deep(.el-tabs__header) {
  margin-bottom: 16px;
}

.tabs :deep(.el-tabs__item.is-active),
.tabs :deep(.el-tabs__item:hover) {
  color: var(--brand);
}

.tabs :deep(.el-tabs__active-bar) {
  background-color: var(--brand);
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
  width: 240px;
  height: 135px;
  border-radius: 6px;
  border: 1px solid #ebeef5;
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
  height: 68px;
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
