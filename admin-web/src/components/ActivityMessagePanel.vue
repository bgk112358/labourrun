<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref, watch } from 'vue'

import {
  getMessageRecipients,
  getMessageRecords,
  getMessageTemplates,
  pushMessage,
  updateMessageTemplate,
} from '@/api/admin'
import type {
  MessagePushResult,
  MessageRecordItem,
  MessageRecipientSummary,
  MessageTemplateInfo,
  SessionInfo,
} from '@/api/types'
import { formatDateTime } from '@/utils/format'

interface BasicInfo {
  title: string
  organizer: string
  startAt: string
  endAt: string
  locationName: string
  address: string
  remindEnabled: boolean
  remindBeforeMinutes: number
}

const props = defineProps<{
  activityId: string
  basic: BasicInfo
  sessions: SessionInfo[]
}>()

const STATUS_OPTIONS = [
  { label: '待审核', value: 'pending' },
  { label: '待抽签', value: 'entered' },
  { label: '候补中', value: 'waitlisted' },
  { label: '待支付', value: 'pending_payment' },
  { label: '报名成功', value: 'approved' },
  { label: '已签到', value: 'checked_in' },
]

const FIELD_LABELS: Record<string, Record<string, string>> = {
  EVENT_REMIND: {
    activity: '活动名称',
    time: '活动时间',
    organizer: '主办方',
    participation: '参与方式',
  },
  ACTIVITY_CHANGED: {
    activity: '活动名称',
    time: '开始时间',
    location: '活动地点',
    tip: '温馨提示（通知内容）',
  },
}

const DEFAULT_NOTICE_CONTENT = '请按时参加活动，如有变动另行通知'
const DEFAULT_PARTICIPATION = '请按时参加活动'

interface TemplateEdit {
  templateId: string
  enabled: boolean
  fields: Record<string, string>
}

const templates = ref<MessageTemplateInfo[]>([])
const templateLoading = ref(false)
const templateDialogVisible = ref(false)
const templateEdits = reactive<Record<string, TemplateEdit>>({})
const templateSaving = ref('')

const selectedSessionId = ref('')
const selectedStatuses = ref<string[]>(['approved', 'checked_in'])
const sendMode = ref<'all' | 'specific'>('all')
const selectedUserIds = ref<string[]>([])
const activityName = ref('')
const startTimeText = ref('')
const locationText = ref('')
const noticeContent = ref(DEFAULT_NOTICE_CONTENT)
const recipientLoading = ref(false)
const recipientSummary = ref<MessageRecipientSummary | null>(null)
const pushing = ref(false)
const lastResult = ref<MessagePushResult | null>(null)

const records = ref<MessageRecordItem[]>([])
const recordsLoading = ref(false)
const recordsTotal = ref(0)
const recordsPage = ref(1)
const recordsPageSize = 10

const enabledSessions = computed(() =>
  (props.sessions || []).filter((item) => item.status !== 0),
)
const remindTemplate = computed(() =>
  templates.value.find((item) => item.code === 'EVENT_REMIND'),
)
const noticeTemplate = computed(() =>
  templates.value.find((item) => item.code === 'ACTIVITY_CHANGED'),
)
const templatesConfigured = computed(
  () => Boolean(remindTemplate.value?.configured && noticeTemplate.value?.configured),
)
const effectiveSummary = computed(() => {
  const summary = recipientSummary.value
  if (!summary) return null
  if (sendMode.value !== 'specific') return summary
  const selected = new Set(selectedUserIds.value)
  const users = (summary.users || []).filter((item) => selected.has(item.userId))
  const subscribed = users.filter((item) => item.subscribed).length
  return {
    ...summary,
    registrationCount: users.reduce((total, item) => total + item.registrationCount, 0),
    userCount: users.length,
    subscribedUserCount: subscribed,
    unsubscribedUserCount: users.length - subscribed,
  }
})
const autoPreviewFields = computed(() => {
  const remindMinutes = Number(props.basic.remindBeforeMinutes) || 120
  const timeText = enabledSessions.value.length
    ? `按各报名场次开始时间自动计算（提前 ${remindMinutes} 分钟）`
    : `${formatDateTime(props.basic.startAt)}（提前 ${remindMinutes} 分钟）`
  return [
    { label: '活动名称', value: props.basic.title || '-' },
    { label: '活动时间', value: timeText },
    { label: '主办方', value: props.basic.organizer || '-' },
    { label: '参与方式', value: DEFAULT_PARTICIPATION },
  ]
})

function currentSession(): SessionInfo | null {
  if (!selectedSessionId.value) return null
  return enabledSessions.value.find((item) => item.id === selectedSessionId.value) || null
}

function fillManualFields(resetTip = false) {
  const session = currentSession()
  activityName.value = (props.basic.title || '').slice(0, 20)
  const startAt = session?.startAt || props.basic.startAt
  startTimeText.value = startAt ? formatDateTime(startAt) : ''
  const location = session?.locationName || props.basic.locationName || props.basic.address || ''
  locationText.value = String(location).slice(0, 20)
  if (resetTip) noticeContent.value = DEFAULT_NOTICE_CONTENT
}

async function loadTemplates() {
  templateLoading.value = true
  try {
    templates.value = await getMessageTemplates()
    for (const item of templates.value) {
      templateEdits[item.code] = {
        templateId: item.templateId || '',
        enabled: item.templateId ? item.enabled : true,
        fields: { ...(item.fields || {}) },
      }
    }
  } finally {
    templateLoading.value = false
  }
}

function openTemplateDialog() {
  for (const item of templates.value) {
    templateEdits[item.code] = {
      templateId: item.templateId || '',
      enabled: item.templateId ? item.enabled : true,
      fields: { ...(item.fields || {}) },
    }
  }
  templateDialogVisible.value = true
}

async function saveTemplate(item: MessageTemplateInfo) {
  const edit = templateEdits[item.code]
  if (!edit) return
  if (!edit.templateId.trim()) {
    ElMessage.warning('请填写模板 ID')
    return
  }
  templateSaving.value = item.code
  try {
    const updated = await updateMessageTemplate(item.code, {
      templateId: edit.templateId.trim(),
      enabled: edit.enabled,
      fields: edit.fields,
    })
    const index = templates.value.findIndex((row) => row.code === item.code)
    if (index > -1) templates.value[index] = updated
    ElMessage.success(`${item.name}模板已保存`)
  } finally {
    templateSaving.value = ''
  }
}

async function loadRecipients() {
  if (!props.activityId || !selectedStatuses.value.length) {
    recipientSummary.value = null
    return
  }
  recipientLoading.value = true
  try {
    recipientSummary.value = await getMessageRecipients({
      activityId: props.activityId,
      sessionId: selectedSessionId.value || undefined,
      statuses: selectedStatuses.value.join(','),
    })
    const validIds = new Set((recipientSummary.value?.users || []).map((item) => item.userId))
    selectedUserIds.value = selectedUserIds.value.filter((id) => validIds.has(id))
  } catch {
    recipientSummary.value = null
    selectedUserIds.value = []
  } finally {
    recipientLoading.value = false
  }
}

async function loadRecords() {
  if (!props.activityId) return
  recordsLoading.value = true
  try {
    const data = await getMessageRecords({
      page: recordsPage.value,
      pageSize: recordsPageSize,
      activityId: props.activityId,
    })
    records.value = data.list
    recordsTotal.value = data.total
  } finally {
    recordsLoading.value = false
  }
}

async function handlePush() {
  if (!noticeTemplate.value?.configured) {
    ElMessage.warning('请先配置并启用活动通知订阅消息模板')
    openTemplateDialog()
    return
  }
  if (!selectedStatuses.value.length) {
    ElMessage.warning('请至少选择一个报名状态')
    return
  }
  if (!activityName.value.trim()) {
    ElMessage.warning('请填写活动名称')
    return
  }
  if (!startTimeText.value) {
    ElMessage.warning('请选择开始时间')
    return
  }
  const content = noticeContent.value.trim()
  if (!content) {
    ElMessage.warning('请填写温馨提示')
    return
  }
  if (sendMode.value === 'specific' && !selectedUserIds.value.length) {
    ElMessage.warning('请选择接收人')
    return
  }
  const summary = effectiveSummary.value
  if (!summary || !summary.userCount) {
    ElMessage.warning('没有符合条件的报名人')
    return
  }
  const confirmed = await ElMessageBox.confirm(
    `将向 ${summary.userCount} 个微信用户发送活动通知；其中已订阅通知模板 ${summary.subscribedUserCount} 人，未订阅 ${summary.unsubscribedUserCount} 人将发送失败。`,
    '确认发送',
    { type: 'warning', confirmButtonText: '发送', cancelButtonText: '取消' },
  ).catch(() => false)
  if (!confirmed) return
  pushing.value = true
  try {
    const result = await pushMessage({
      activityId: props.activityId,
      sessionId: selectedSessionId.value || undefined,
      statuses: selectedStatuses.value,
      userIds: sendMode.value === 'specific' ? selectedUserIds.value : undefined,
      content,
      activityName: activityName.value.trim(),
      startTime: startTimeText.value,
      location: locationText.value.trim() || undefined,
    })
    lastResult.value = result
    ElMessage.success(
      `发送完成：成功 ${result.successCount} 人，失败 ${result.failedCount} 人`,
    )
    await loadRecipients()
    recordsPage.value = 1
    await loadRecords()
  } finally {
    pushing.value = false
  }
}

watch(
  () => [props.basic.title, props.basic.startAt, props.basic.locationName, props.basic.address],
  () => {
    fillManualFields(false)
  },
)

watch(selectedSessionId, () => {
  fillManualFields(false)
  loadRecipients()
})

watch(
  () => selectedStatuses.value.join(','),
  () => {
    loadRecipients()
  },
)

watch(
  () => props.activityId,
  async () => {
    selectedSessionId.value = ''
    selectedStatuses.value = ['approved', 'checked_in']
    sendMode.value = 'all'
    selectedUserIds.value = []
    lastResult.value = null
    recordsPage.value = 1
    fillManualFields(true)
    await Promise.all([loadRecipients(), loadRecords()])
  },
)

onMounted(async () => {
  fillManualFields(true)
  await Promise.all([loadTemplates(), loadRecipients(), loadRecords()])
})
</script>

<template>
  <div class="message-panel">
    <div class="panel-toolbar">
      <div class="template-status">
        <el-tag :type="remindTemplate?.configured ? 'success' : 'info'">
          自动提醒模板：{{ remindTemplate?.configured ? '已启用' : '未配置' }}
        </el-tag>
        <el-tag :type="noticeTemplate?.configured ? 'success' : 'info'">
          手动推送模板：{{ noticeTemplate?.configured ? '已启用' : '未配置' }}
        </el-tag>
      </div>
      <el-button type="primary" plain size="small" @click="openTemplateDialog">
        模板配置
      </el-button>
    </div>
    <el-alert
      v-if="!templatesConfigured"
      type="warning"
      :closable="false"
      show-icon
      title="请先配置并启用“活动开始提醒”和“活动通知”两个微信订阅消息模板。"
      class="panel-alert"
    />

    <div class="sub-section">
      <div class="sub-title-row">
        <span class="sub-title">自动提醒</span>
        <el-tag size="small" :type="basic.remindEnabled ? 'success' : 'info'">
          {{ basic.remindEnabled ? `已开启，提前 ${basic.remindBeforeMinutes || 120} 分钟` : '未开启' }}
        </el-tag>
      </div>
      <div class="auto-preview">
        <div v-for="field in autoPreviewFields" :key="field.label" class="preview-field">
          <span class="preview-label">{{ field.label }}</span>
          <span class="preview-value">{{ field.value }}</span>
        </div>
      </div>
      <div class="panel-tip">自动提醒字段按当前活动内容自动填充，发送对象为报名成功和已签到的报名人；提醒开关及提前分钟可在“报名规则”中修改。</div>
    </div>

    <div class="sub-section">
      <div class="sub-title-row">
        <span class="sub-title">手动推送活动通知</span>
        <span class="sub-tip">同一微信号同一活动多人合并为一条消息</span>
      </div>
      <el-form label-width="96px" class="push-form">
        <el-form-item label="场次">
          <el-select
            v-model="selectedSessionId"
            clearable
            placeholder="全部场次"
            style="width: 100%"
            :disabled="!enabledSessions.length"
          >
            <el-option
              v-for="item in enabledSessions"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="报名状态">
          <el-checkbox-group v-model="selectedStatuses">
            <el-checkbox
              v-for="item in STATUS_OPTIONS"
              :key="item.value"
              :label="item.value"
            >{{ item.label }}</el-checkbox>
          </el-checkbox-group>
        </el-form-item>
        <el-form-item label="发送对象">
          <el-radio-group v-model="sendMode">
            <el-radio-button label="all">全部符合条件</el-radio-button>
            <el-radio-button label="specific">指定个人</el-radio-button>
          </el-radio-group>
        </el-form-item>
        <el-form-item v-if="sendMode === 'specific'" label="选择人员">
          <div class="user-picker">
            <el-checkbox-group v-model="selectedUserIds">
              <el-checkbox
                v-for="user in recipientSummary?.users || []"
                :key="user.userId"
                :label="user.userId"
                class="user-check-item"
              >
                <span class="user-check-name">{{ (user.displayNames || []).join('、') || user.nickname }}</span>
                <span class="user-check-meta">{{ user.registrationCount }}条报名</span>
                <el-tag size="small" :type="user.subscribed ? 'success' : 'info'">
                  {{ user.subscribed ? '已订阅' : '未订阅' }}
                </el-tag>
              </el-checkbox>
            </el-checkbox-group>
            <div v-if="!(recipientSummary?.users || []).length" class="user-picker-empty">暂无可选报名人</div>
          </div>
        </el-form-item>
        <el-form-item label="活动名称">
          <el-input v-model="activityName" maxlength="20" show-word-limit placeholder="自动带出活动名称" />
        </el-form-item>
        <el-form-item label="开始时间">
          <el-date-picker
            v-model="startTimeText"
            type="datetime"
            format="YYYY-MM-DD HH:mm"
            value-format="YYYY-MM-DD HH:mm"
            placeholder="自动带出开始时间"
            style="width: 100%"
          />
        </el-form-item>
        <el-form-item label="活动地点">
          <el-input v-model="locationText" maxlength="20" show-word-limit placeholder="自动带出活动地点" />
        </el-form-item>
        <el-form-item label="温馨提示">
          <el-input
            v-model="noticeContent"
            maxlength="20"
            show-word-limit
            placeholder="默认提示文字"
          />
        </el-form-item>
      </el-form>

      <div v-loading="recipientLoading" class="recipient-summary">
        <div class="summary-item">
          <span>有效报名</span>
          <strong>{{ effectiveSummary?.registrationCount ?? 0 }}</strong>
        </div>
        <div class="summary-item">
          <span>微信用户</span>
          <strong>{{ effectiveSummary?.userCount ?? 0 }}</strong>
        </div>
        <div class="summary-item">
          <span>已订阅通知模板</span>
          <strong class="success">{{ effectiveSummary?.subscribedUserCount ?? 0 }}</strong>
        </div>
        <div class="summary-item">
          <span>未订阅</span>
          <strong class="muted">{{ effectiveSummary?.unsubscribedUserCount ?? 0 }}</strong>
        </div>
        <div class="summary-actions">
          <el-button
            type="primary"
            :loading="pushing"
            :disabled="!noticeContent.trim() || !effectiveSummary?.userCount || (sendMode === 'specific' && !selectedUserIds.length)"
            @click="handlePush"
          >
            发送通知
          </el-button>
        </div>
      </div>

      <el-alert
        v-if="lastResult"
        type="success"
        :closable="false"
        show-icon
        class="panel-alert"
        :title="`最近发送：目标 ${lastResult.totalUsers} 个微信用户，成功 ${lastResult.successCount}，失败 ${lastResult.failedCount}（其中未订阅 ${lastResult.unsubscribedCount}）`"
      />
    </div>

    <div class="sub-section">
      <div class="sub-title-row">
        <span class="sub-title">本活动发送记录</span>
      </div>
      <el-table v-loading="recordsLoading" :data="records" border size="small">
        <el-table-column label="时间" width="150">
          <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
        </el-table-column>
        <el-table-column prop="messageTypeText" label="类型" width="84" />
        <el-table-column label="用户" width="120">
          <template #default="{ row }">
            {{ row.user?.realName || row.user?.nickname || row.user?.id || '-' }}
          </template>
        </el-table-column>
        <el-table-column label="状态" width="76">
          <template #default="{ row }">
            <el-tag :type="row.status === 'success' ? 'success' : 'danger'" size="small">
              {{ row.statusText }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="失败原因" min-width="160" show-overflow-tooltip>
          <template #default="{ row }">{{ row.errorMsg || row.errorCode || '-' }}</template>
        </el-table-column>
        <el-table-column label="操作人" width="90">
          <template #default="{ row }">{{ row.operatorName || '-' }}</template>
        </el-table-column>
      </el-table>
      <el-pagination
        v-if="recordsTotal > recordsPageSize"
        v-model:current-page="recordsPage"
        class="panel-pagination"
        background
        small
        layout="prev, pager, next"
        :page-size="recordsPageSize"
        :total="recordsTotal"
        @current-change="loadRecords"
      />
    </div>

    <el-dialog v-model="templateDialogVisible" title="订阅消息模板配置" width="760px" append-to-body>
      <div v-for="item in templates" :key="item.code" class="template-edit-block">
        <div class="template-edit-title">{{ item.name }}（{{ item.code }}）</div>
        <el-form label-width="110px">
          <el-form-item label="模板 ID">
            <el-input v-model="templateEdits[item.code].templateId" maxlength="100" placeholder="微信公众平台订阅消息模板 ID" />
          </el-form-item>
          <el-form-item label="启用">
            <el-switch v-model="templateEdits[item.code].enabled" />
          </el-form-item>
          <el-form-item label="字段关键词">
            <div class="field-grid">
              <div v-for="(label, key) in FIELD_LABELS[item.code]" :key="key" class="field-item">
                <span>{{ label }}</span>
                <el-input
                  v-model="templateEdits[item.code].fields[key]"
                  size="small"
                  :placeholder="item.fields[key] || ''"
                />
              </div>
            </div>
          </el-form-item>
        </el-form>
        <div class="template-edit-actions">
          <el-button
            type="primary"
            :loading="templateSaving === item.code"
            @click="saveTemplate(item)"
          >保存 {{ item.name }}</el-button>
        </div>
      </div>
      <template #footer>
        <el-button @click="templateDialogVisible = false">关闭</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.message-panel {
  display: flex;
  flex-direction: column;
  gap: 14px;
}
.panel-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  flex-wrap: wrap;
  gap: 8px;
}
.template-status {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.panel-alert {
  margin-top: 4px;
}
.sub-section {
  padding: 14px 16px;
  border: 1px solid #e8eef6;
  border-radius: 10px;
  background: #fbfdff;
}
.sub-title-row {
  display: flex;
  align-items: center;
  gap: 10px;
  margin-bottom: 12px;
}
.sub-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.sub-tip {
  font-size: 12px;
  color: #909399;
}
.auto-preview {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 10px 20px;
}
.preview-field {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  font-size: 13px;
  line-height: 1.6;
}
.preview-label {
  flex: 0 0 70px;
  color: #909399;
}
.preview-value {
  color: #303133;
  word-break: break-all;
}
.panel-tip {
  margin-top: 10px;
  color: #909399;
  font-size: 12px;
  line-height: 1.6;
}
.push-form {
  max-width: 760px;
}
.user-picker {
  width: 100%;
  max-height: 260px;
  overflow-y: auto;
  padding: 8px 10px;
  border: 1px solid #e4e7ed;
  border-radius: 6px;
  background: #ffffff;
}
.user-picker-empty {
  color: #909399;
  font-size: 13px;
  padding: 8px 0;
}
.user-check-item {
  display: flex;
  align-items: center;
  height: 30px;
  margin-right: 0;
  width: 100%;
}
.user-check-name {
  color: #303133;
}
.user-check-meta {
  margin: 0 8px;
  color: #909399;
  font-size: 12px;
}
.recipient-summary {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 16px;
  padding: 12px 16px;
  border-radius: 8px;
  background: #f2f7fd;
}
.summary-item {
  display: flex;
  flex-direction: column;
  gap: 4px;
  min-width: 100px;
  font-size: 13px;
  color: #606266;
}
.summary-item strong {
  font-size: 20px;
  color: #303133;
}
.summary-item strong.success {
  color: #2f9e44;
}
.summary-item strong.muted {
  color: #909399;
}
.summary-actions {
  margin-left: auto;
}
.panel-pagination {
  margin-top: 10px;
  justify-content: flex-end;
}
.template-edit-block {
  padding: 10px 0;
  border-bottom: 1px solid #ebeef5;
}
.template-edit-block:last-child {
  border-bottom: none;
}
.template-edit-title {
  margin-bottom: 10px;
  font-weight: 600;
  color: #303133;
}
.field-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 16px;
  width: 100%;
}
.field-item {
  display: flex;
  align-items: center;
  gap: 8px;
  font-size: 13px;
  color: #606266;
}
.field-item span {
  flex: 0 0 96px;
}
.template-edit-actions {
  display: flex;
  justify-content: flex-end;
}
</style>
