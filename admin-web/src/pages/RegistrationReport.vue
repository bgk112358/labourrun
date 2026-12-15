<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { getActivities, getRegistrationReport, exportRegistrationReportExcel } from '@/api/admin'
import type {
  ActivityListItem,
  RegistrationReport,
  RegistrationReportFormField,
  RegistrationReportRow,
} from '@/api/types'
import { useAuthStore } from '@/stores/auth'
import {
  formatDateTime,
  formatMoney,
  methodText,
  modeText,
  registrationStatusText,
} from '@/utils/format'

interface ReportColumn {
  key: string
  label: string
  group: string
  defaultSelected?: boolean
  wrap?: boolean
  dynamic?: boolean
  value: (row: RegistrationReportRow, index: number) => string | number
}

const route = useRoute()
const router = useRouter()
const auth = useAuthStore()
const canExport = computed(() => {
  const permissions = auth.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('registration:export')
})

const activities = ref<ActivityListItem[]>([])
const report = ref<RegistrationReport | null>(null)
const loading = ref(false)
const exporting = ref(false)
const fullPhone = ref(false)
const dynamicKeyword = ref('')
const selectedOptional = ref<string[]>([])
const lastActivityId = ref('')

const filters = reactive({
  activityId: (route.query.activityId as string) || '',
  sessionId: '',
  statuses: [] as string[],
  submittedRange: null as string[] | null,
})

const statusOptions = Object.entries(registrationStatusText).map(([value, label]) => ({
  value,
  label,
}))

const sourceText: Record<string, string> = {
  self: '本人报名',
  admin: '后台代报',
  import: '导入',
}

const paymentStatusText: Record<string, string> = {
  none: '无',
  unpaid: '未支付',
  paid: '已支付',
  closed: '已关闭',
  refunding: '退款中',
  refunded: '已退款',
}

const checkinStatusText: Record<string, string> = {
  unchecked: '未签到',
  checked_in: '已签到',
}

const lotteryText: Record<string, string> = {
  none: '无',
  won: '已中签',
  lost: '未中签',
}

const mandatoryColumns: ReportColumn[] = [
  { key: '__seq', label: '序号', group: '固定列', value: (_row, index) => index + 1 },
  {
    key: '__name',
    label: '姓名',
    group: '固定列',
    value: (row) => row.displayName || '-',
  },
  {
    key: '__phone',
    label: '手机号',
    group: '固定列',
    value: (row) => row.displayPhone || '-',
  },
]

const optionalColumns = computed<ReportColumn[]>(() => {
  const data = report.value
  if (!data) return []
  const activity = data.activity
  const rows = data.rows
  const hasCancelled = rows.some(
    (row) => row.cancelledAt || row.status === 'cancelled' || row.cancelReason,
  )
  const columns: ReportColumn[] = [
    {
      key: 'registrationNo',
      label: '报名编号',
      group: '报名信息',
      defaultSelected: true,
      value: (row) => row.registrationNo || '-',
    },
  ]
  if (activity.hasSessions) {
    columns.push({
      key: 'sessionName',
      label: '场次',
      group: '报名信息',
      defaultSelected: true,
      value: (row) => row.sessionName || '-',
    })
  }
  columns.push(
    {
      key: 'status',
      label: '报名状态',
      group: '报名信息',
      defaultSelected: true,
      value: (row) => row.statusText || registrationStatusText[row.status] || row.status,
    },
    {
      key: 'submittedAt',
      label: '提交时间',
      group: '报名信息',
      defaultSelected: true,
      value: (row) => formatDateTime(row.submittedAt),
    },
    {
      key: 'source',
      label: '报名来源',
      group: '报名信息',
      value: (row) => sourceText[row.source] || row.source || '-',
    },
    {
      key: 'auditRemark',
      label: '审核备注',
      group: '报名信息',
      wrap: true,
      value: (row) => row.auditRemark || '-',
    },
  )
  if (activity.fee > 0) {
    columns.push(
      {
        key: 'paymentStatus',
        label: '支付状态',
        group: '支付信息',
        defaultSelected: true,
        value: (row) => paymentStatusText[row.paymentStatus] || row.paymentStatus || '-',
      },
      {
        key: 'paymentAmount',
        label: '支付金额',
        group: '支付信息',
        value: (row) =>
          row.paymentAmount === null || row.paymentAmount === undefined
            ? '-'
            : `¥${formatMoney(row.paymentAmount)}`,
      },
      {
        key: 'paidAt',
        label: '支付时间',
        group: '支付信息',
        value: (row) => formatDateTime(row.paidAt),
      },
    )
  }
  if (activity.checkinEnabled) {
    columns.push(
      {
        key: 'checkinStatus',
        label: '签到状态',
        group: '签到信息',
        defaultSelected: true,
        value: (row) => checkinStatusText[row.checkinStatus] || row.checkinStatus || '-',
      },
      {
        key: 'checkedInAt',
        label: '签到时间',
        group: '签到信息',
        value: (row) => formatDateTime(row.checkedInAt),
      },
      {
        key: 'checkinMethod',
        label: '签到方式',
        group: '签到信息',
        value: (row) => (row.checkinMethod ? methodText[row.checkinMethod] || row.checkinMethod : '-'),
      },
    )
  }
  if (activity.waitlistEnabled) {
    columns.push({
      key: 'waitlistNo',
      label: '候补序号',
      group: '候补与抽签',
      defaultSelected: true,
      value: (row) => row.waitlistNo ?? '-',
    })
  }
  if (activity.registrationMode === 'lottery') {
    columns.push({
      key: 'lotteryResult',
      label: '抽签结果',
      group: '候补与抽签',
      defaultSelected: true,
      value: (row) => lotteryText[row.lotteryResult] || row.lotteryResult || '-',
    })
  }
  if (hasCancelled) {
    columns.push(
      {
        key: 'cancelledAt',
        label: '取消时间',
        group: '取消信息',
        value: (row) => formatDateTime(row.cancelledAt),
      },
      {
        key: 'cancelReason',
        label: '取消原因',
        group: '取消信息',
        wrap: true,
        value: (row) => row.cancelReason || '-',
      },
    )
  }
  return columns
})

const baseOptionalColumns = computed(() => optionalColumns.value)

const dynamicColumns = computed<ReportColumn[]>(() => {
  const fields = report.value?.formFields || []
  return fields.map((field) => ({
    key: `form:${field.key}`,
    label: field.label,
    group: '动态表单字段',
    wrap: true,
    dynamic: true,
    value: (row: RegistrationReportRow) =>
      formatFormValue(row.formData?.[field.key], field),
  }))
})

const allOptionalColumns = computed(() => [
  ...baseOptionalColumns.value,
  ...dynamicColumns.value,
])

const optionalGroups = computed(() => {
  const groups = new Map<string, ReportColumn[]>()
  for (const column of baseOptionalColumns.value) {
    if (!groups.has(column.group)) groups.set(column.group, [])
    groups.get(column.group)?.push(column)
  }
  return Array.from(groups.entries()).map(([name, columns]) => ({ name, columns }))
})

const filteredDynamicColumns = computed(() => {
  const token = dynamicKeyword.value.trim().toLowerCase()
  if (!token) return dynamicColumns.value
  return dynamicColumns.value.filter(
    (column) =>
      column.label.toLowerCase().includes(token) ||
      column.key.toLowerCase().includes(token),
  )
})

const selectedSet = computed(() => new Set(selectedOptional.value))

const visibleColumns = computed<ReportColumn[]>(() => [
  ...mandatoryColumns,
  ...baseOptionalColumns.value.filter((column) => selectedSet.value.has(column.key)),
  ...dynamicColumns.value.filter((column) => selectedSet.value.has(column.key)),
])

const activity = computed(() => report.value?.activity || null)

const sessions = computed(() => activity.value?.sessions || [])

const selectedSessionName = computed(() => {
  if (!filters.sessionId) return '全部场次'
  return sessions.value.find((item) => item.id === filters.sessionId)?.name || '-'
})

const statusFilterText = computed(() => {
  if (!filters.statuses.length) return '全部状态'
  return filters.statuses
    .map((value) => registrationStatusText[value] || value)
    .join('、')
})

const submittedRangeText = computed(() => {
  if (!filters.submittedRange || filters.submittedRange.length !== 2) {
    return '全部时间'
  }
  return `${formatDateTime(filters.submittedRange[0])} ~ ${formatDateTime(filters.submittedRange[1])}`
})

const formVersionText = computed(() => {
  const versions = activity.value?.formVersions || []
  return versions.length ? versions.map((version) => `v${version}`).join(' / ') : '-'
})

const quotaText = computed(() => {
  const quota = activity.value?.quota
  return quota === null || quota === undefined ? '不限' : String(quota)
})

const remainingText = computed(() => {
  const remaining = activity.value?.remaining
  return remaining === null || remaining === undefined ? '不限' : String(remaining)
})

const summaryItems = computed(() => {
  const data = report.value
  if (!data) return []
  const summary = data.summary
  const activityInfo = data.activity
  const counts = summary.statusCounts || {}
  const items: { label: string; value: string | number }[] = [
    { label: '总报名', value: summary.total },
    { label: '待审核', value: counts.pending || 0 },
  ]
  if (activityInfo.fee > 0 || (counts.pending_payment || 0) > 0) {
    items.push({ label: '待支付', value: counts.pending_payment || 0 })
  }
  items.push({ label: '报名成功', value: counts.approved || 0 })
  if (activityInfo.waitlistEnabled || (counts.waitlisted || 0) > 0) {
    items.push({ label: '候补中', value: counts.waitlisted || 0 })
  }
  items.push({ label: '已拒绝', value: counts.rejected || 0 })
  if (activityInfo.registrationMode === 'lottery' || (counts.entered || 0) > 0) {
    items.push({ label: '待抽签', value: counts.entered || 0 })
  }
  if (activityInfo.registrationMode === 'lottery' || (counts.lost || 0) > 0) {
    items.push({ label: '未中签', value: counts.lost || 0 })
  }
  items.push({ label: '已取消', value: counts.cancelled || 0 })
  if (activityInfo.checkinEnabled || summary.checkedInCount > 0) {
    items.push({ label: '已签到', value: summary.checkedInCount })
  }
  if (activityInfo.fee > 0) {
    items.push({ label: '已支付金额', value: `¥${formatMoney(summary.paidAmount)}` })
  }
  return items
})

function optionLabel(field: RegistrationReportFormField, value: unknown): string {
  const option = (field.options || []).find(
    (item) => String(item.value) === String(value),
  )
  return option?.label || String(value)
}

function formatFormValue(value: unknown, field: RegistrationReportFormField): string {
  if (value === null || value === undefined || value === '') return '-'
  if (Array.isArray(value)) {
    if (field.type === 'image' || field.type === 'file') {
      return value.length ? `${value.length} 个文件` : '-'
    }
    return value.map((item) => optionLabel(field, item)).join(' / ') || '-'
  }
  if (typeof value === 'boolean') return value ? '是' : '否'
  if (typeof value === 'object') return JSON.stringify(value)
  if (field.type === 'image' || field.type === 'file') return '已上传'
  return optionLabel(field, value)
}

function columnStorageKey(activityId: string): string {
  return `labour-registration-report-columns:${activityId}`
}

function defaultOptionalKeys(): string[] {
  return allOptionalColumns.value
    .filter((column) => column.defaultSelected)
    .map((column) => column.key)
}

function initColumnsForReport() {
  const activityId = report.value?.activity.id
  if (!activityId) return
  const available = allOptionalColumns.value.map((column) => column.key)
  let saved: unknown = null
  try {
    saved = JSON.parse(localStorage.getItem(columnStorageKey(activityId)) || 'null')
  } catch {
    saved = null
  }
  if (Array.isArray(saved)) {
    selectedOptional.value = saved.filter((key) => available.includes(String(key))).map(String)
  } else {
    selectedOptional.value = defaultOptionalKeys()
  }
  lastActivityId.value = activityId
}

function pruneSelectedColumns() {
  const available = new Set(allOptionalColumns.value.map((column) => column.key))
  selectedOptional.value = selectedOptional.value.filter((key) => available.has(key))
}

function persistColumns() {
  const activityId = report.value?.activity.id
  if (!activityId) return
  localStorage.setItem(
    columnStorageKey(activityId),
    JSON.stringify(selectedOptional.value),
  )
}

function toggleColumn(key: string, checked: boolean) {
  const next = new Set(selectedOptional.value)
  if (checked) next.add(key)
  else next.delete(key)
  selectedOptional.value = Array.from(next)
}

function handleColumnChange(key: string, checked: unknown) {
  toggleColumn(key, Boolean(checked))
}

function selectAllDynamic() {
  const next = new Set(selectedOptional.value)
  for (const column of filteredDynamicColumns.value) next.add(column.key)
  selectedOptional.value = Array.from(next)
}

function clearDynamic() {
  const dynamicKeys = new Set(dynamicColumns.value.map((column) => column.key))
  selectedOptional.value = selectedOptional.value.filter((key) => !dynamicKeys.has(key))
}

async function loadActivities() {
  const data = await getActivities({ page: 1, pageSize: 100 })
  activities.value = data.list
}

async function loadReport(initColumns = false) {
  if (!filters.activityId) {
    report.value = null
    selectedOptional.value = []
    lastActivityId.value = ''
    return
  }
  loading.value = true
  try {
    const range =
      filters.submittedRange && filters.submittedRange.length === 2
        ? filters.submittedRange
        : null
    const data = await getRegistrationReport({
      activityId: filters.activityId,
      sessionId: filters.sessionId || undefined,
      status: filters.statuses.length ? filters.statuses.join(',') : undefined,
      submittedFrom: range?.[0],
      submittedTo: range?.[1],
      unmask: fullPhone.value,
    })
    const activityChanged = lastActivityId.value !== filters.activityId
    report.value = data
    if (initColumns || activityChanged) initColumnsForReport()
    else pruneSelectedColumns()
  } finally {
    loading.value = false
  }
}

async function handleActivityChange() {
  filters.sessionId = ''
  filters.statuses = []
  filters.submittedRange = null
  fullPhone.value = false
  await loadReport(true)
}

async function search() {
  await loadReport(false)
}

async function resetFilters() {
  filters.sessionId = ''
  filters.statuses = []
  filters.submittedRange = null
  await loadReport(false)
}

async function toggleFullPhone() {
  if (!fullPhone.value) {
    try {
      await ElMessageBox.confirm(
        '确认显示完整手机号？页面和打印报表都会显示完整号码。',
        '显示完整手机号',
        {
          type: 'warning',
          confirmButtonText: '显示完整',
          cancelButtonText: '取消',
        },
      )
    } catch {
      return
    }
    fullPhone.value = true
  } else {
    fullPhone.value = false
  }
  try {
    await loadReport(false)
  } catch (err) {
    fullPhone.value = !fullPhone.value
    ElMessage.error(err instanceof Error ? err.message : '报表加载失败')
  }
}

function printReport() {
  if (!report.value) return
  window.print()
}

async function exportExcel() {
  if (!report.value) return
  exporting.value = true
  try {
    const range =
      filters.submittedRange && filters.submittedRange.length === 2
        ? filters.submittedRange
        : null
    const { blob, filename } = await exportRegistrationReportExcel({
      activityId: filters.activityId,
      sessionId: filters.sessionId || undefined,
      status: filters.statuses.length ? filters.statuses.join(',') : undefined,
      submittedFrom: range?.[0],
      submittedTo: range?.[1],
      unmask: fullPhone.value,
      columns: visibleColumns.value.map((column) => column.key).join(','),
    })
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    ElMessage.success('Excel 已导出')
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '导出失败')
  } finally {
    exporting.value = false
  }
}

watch(selectedOptional, () => persistColumns())

onMounted(async () => {
  await loadActivities()
  if (filters.activityId) await loadReport(true)
})
</script>

<template>
  <div class="report-page">
    <div class="page-toolbar no-print">
      <el-button @click="router.push('/registrations')">返回报名管理</el-button>
      <span class="page-title">报名报表</span>
    </div>

    <el-card class="filter-card no-print" shadow="never">
      <el-form :inline="true" class="filter-form">
        <el-form-item label="活动" required>
          <el-select
            v-model="filters.activityId"
            filterable
            placeholder="请选择活动"
            style="width: 260px"
            @change="handleActivityChange"
          >
            <el-option
              v-for="item in activities"
              :key="item.id"
              :label="item.title"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="场次">
          <el-select
            v-model="filters.sessionId"
            clearable
            :disabled="!sessions.length"
            placeholder="全部场次"
            style="width: 160px"
          >
            <el-option
              v-for="item in sessions"
              :key="item.id"
              :label="item.name"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="报名状态">
          <el-select
            v-model="filters.statuses"
            multiple
            collapse-tags
            clearable
            placeholder="全部状态"
            style="width: 220px"
          >
            <el-option
              v-for="item in statusOptions"
              :key="item.value"
              :label="item.label"
              :value="item.value"
            />
          </el-select>
        </el-form-item>
        <el-form-item label="提交时间">
          <el-date-picker
            v-model="filters.submittedRange"
            type="datetimerange"
            value-format="YYYY-MM-DDTHH:mm:ss"
            start-placeholder="开始时间"
            end-placeholder="结束时间"
            style="width: 360px"
          />
        </el-form-item>
      </el-form>
      <div class="filter-actions">
        <el-button type="primary" @click="search">查询</el-button>
        <el-button @click="resetFilters">重置筛选</el-button>
        <el-button
          :type="fullPhone ? 'warning' : 'default'"
          :disabled="!report"
          @click="toggleFullPhone"
        >
          {{ fullPhone ? '恢复手机号脱敏' : '显示完整手机号' }}
        </el-button>
        <el-button type="primary" :disabled="!report" @click="printReport">
          打印报表
        </el-button>
        <el-button
          v-if="canExport"
          type="success"
          :loading="exporting"
          :disabled="!report"
          @click="exportExcel"
        >
          导出 Excel
        </el-button>
      </div>
    </el-card>

    <el-card v-if="report" class="settings-card no-print" shadow="never">
      <div class="settings-header">
        <div>
          <span class="settings-title">列设置</span>
          <span class="settings-tip">固定列：序号、姓名、手机号，不可取消</span>
        </div>
        <span class="settings-tip">已选 {{ visibleColumns.length }} 列</span>
      </div>

      <div class="settings-group">
        <div class="group-label">固定列</div>
        <el-checkbox :model-value="true" disabled>序号</el-checkbox>
        <el-checkbox :model-value="true" disabled>姓名</el-checkbox>
        <el-checkbox :model-value="true" disabled>手机号</el-checkbox>
      </div>

      <div v-for="group in optionalGroups" :key="group.name" class="settings-group">
        <div class="group-label">{{ group.name }}</div>
        <el-checkbox
          v-for="column in group.columns"
          :key="column.key"
          :model-value="selectedSet.has(column.key)"
          @change="handleColumnChange(column.key, $event)"
        >
          {{ column.label }}
        </el-checkbox>
      </div>

      <div class="settings-group dynamic-group">
        <div class="group-label dynamic-label">
          <span>动态表单字段</span>
          <el-input
            v-model="dynamicKeyword"
            clearable
            size="small"
            placeholder="搜索字段"
            style="width: 160px"
          />
          <el-button link type="primary" @click="selectAllDynamic">全选</el-button>
          <el-button link @click="clearDynamic">清空</el-button>
        </div>
        <template v-if="filteredDynamicColumns.length">
          <el-checkbox
            v-for="column in filteredDynamicColumns"
            :key="column.key"
            :model-value="selectedSet.has(column.key)"
            @change="handleColumnChange(column.key, $event)"
          >
            {{ column.label }}
          </el-checkbox>
        </template>
        <span v-else class="empty-tip">暂无动态表单字段</span>
      </div>
    </el-card>

    <div v-loading="loading" class="report-body">
      <el-empty
        v-if="!filters.activityId"
        description="请选择活动生成报名报表"
        :image-size="90"
      />
      <el-empty
        v-else-if="!report"
        description="暂无报表数据"
        :image-size="90"
      />
      <div v-else class="report-paper">
        <div class="report-header">
          <div class="report-title">{{ report.activity.title }} 活动报名表</div>
          <div v-if="report.activity.subtitle" class="report-subtitle">
            {{ report.activity.subtitle }}
          </div>
          <div class="meta-grid">
            <div><span>活动时间：</span>{{ formatDateTime(report.activity.startAt) }} 至 {{ formatDateTime(report.activity.endAt) }}</div>
            <div><span>报名时间：</span>{{ formatDateTime(report.activity.signupStartAt) }} 至 {{ formatDateTime(report.activity.signupEndAt) }}</div>
            <div><span>活动地点：</span>{{ report.activity.locationName || '-' }}</div>
            <div><span>报名模式：</span>{{ modeText[report.activity.registrationMode] || report.activity.registrationMode }}</div>
            <div><span>总名额：</span>{{ quotaText }}</div>
            <div><span>已占用：</span>{{ report.activity.occupiedCount }}，剩余：{{ remainingText }}</div>
            <div><span>当前场次：</span>{{ selectedSessionName }}</div>
            <div><span>当前状态：</span>{{ statusFilterText }}</div>
            <div><span>提交时间：</span>{{ submittedRangeText }}</div>
            <div><span>表单版本：</span>{{ formVersionText }}</div>
            <div><span>生成时间：</span>{{ formatDateTime(report.generatedAt) }}</div>
            <div><span>生成人：</span>{{ report.generatedBy }}</div>
          </div>
        </div>

        <div class="summary-row">
          <div v-for="item in summaryItems" :key="item.label" class="summary-item">
            <span>{{ item.label }}</span>
            <strong>{{ item.value }}</strong>
          </div>
        </div>

        <div class="report-table-wrap">
          <table class="report-table">
            <thead>
              <tr>
                <th v-for="column in visibleColumns" :key="column.key">
                  {{ column.label }}
                </th>
              </tr>
            </thead>
            <tbody>
              <tr v-for="(row, index) in report.rows" :key="row.id">
                <td
                  v-for="column in visibleColumns"
                  :key="column.key"
                  :class="{ 'wrap-cell': column.wrap }"
                >
                  {{ column.value(row, index) }}
                </td>
              </tr>
              <tr v-if="!report.rows.length">
                <td :colspan="visibleColumns.length" class="empty-cell">
                  该活动暂无报名记录
                </td>
              </tr>
            </tbody>
          </table>
        </div>

        <div class="report-signature">
          <span>制表人：________________</span>
          <span>审核人：________________</span>
          <span>日期：________________</span>
        </div>
      </div>
    </div>
  </div>
</template>

<style scoped>
.report-page {
  --brand: #409eff;
  --line: #e4e9f0;
  --muted: #8b9098;
}

.page-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
}

.page-title {
  color: #1f2329;
  font-size: 18px;
  font-weight: 600;
}

.filter-card,
.settings-card {
  margin-bottom: 14px;
  border: 1px solid var(--line);
  border-radius: 12px;
}

.filter-form {
  display: flex;
  flex-wrap: wrap;
  margin-bottom: 4px;
}

.filter-actions {
  display: flex;
  justify-content: flex-end;
  flex-wrap: wrap;
  gap: 8px;
  padding-top: 4px;
  border-top: 1px solid #eef2f7;
}

.settings-header {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}

.settings-title {
  margin-right: 10px;
  color: #303133;
  font-size: 15px;
  font-weight: 600;
}

.settings-tip {
  color: var(--muted);
  font-size: 12px;
}

.settings-group {
  display: flex;
  flex-wrap: wrap;
  align-items: center;
  gap: 4px 18px;
  padding: 10px 0;
  border-top: 1px dashed #eef2f7;
}

.settings-group:first-of-type {
  border-top: none;
}

.group-label {
  flex: 0 0 100px;
  color: #606266;
  font-size: 13px;
  font-weight: 600;
}

.dynamic-label {
  display: flex;
  flex: 1;
  align-items: center;
  flex-wrap: wrap;
  gap: 8px;
  flex-basis: 100%;
  margin-bottom: 4px;
}

.empty-tip {
  color: #b0b4ba;
  font-size: 12px;
}

.report-body {
  min-height: 220px;
}

.report-paper {
  padding: 28px;
  border: 1px solid var(--line);
  border-radius: 12px;
  background: #fff;
  box-shadow: 0 4px 16px rgba(31, 35, 41, 0.04);
}

.report-header {
  padding-bottom: 18px;
  border-bottom: 2px solid #303133;
}

.report-title {
  color: #1f2329;
  font-size: 24px;
  font-weight: 700;
  text-align: center;
}

.report-subtitle {
  margin-top: 6px;
  color: #6b7078;
  font-size: 13px;
  text-align: center;
}

.meta-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 8px 28px;
  margin-top: 18px;
  color: #303133;
  font-size: 13px;
  line-height: 1.6;
}

.meta-grid span {
  color: var(--muted);
}

.summary-row {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
  padding: 12px 14px;
  border: 1px solid var(--line);
  border-radius: 8px;
  background: #f8fbff;
}

.summary-item {
  display: flex;
  align-items: baseline;
  gap: 6px;
  padding-right: 14px;
  border-right: 1px solid #e1ebf7;
}

.summary-item:last-child {
  border-right: none;
}

.summary-item span {
  color: var(--muted);
  font-size: 12px;
}

.summary-item strong {
  color: var(--brand);
  font-size: 16px;
}

.report-table-wrap {
  margin-top: 16px;
  overflow-x: auto;
}

.report-table {
  width: 100%;
  border-collapse: collapse;
  color: #303133;
  font-size: 13px;
}

.report-table th,
.report-table td {
  padding: 8px 10px;
  border: 1px solid #dfe6ef;
  text-align: left;
  vertical-align: top;
  white-space: nowrap;
}

.report-table th {
  background: #f3f8ff;
  color: #303133;
  font-weight: 600;
}

.report-table tbody tr:nth-child(even) {
  background: #fafcff;
}

.report-table td.wrap-cell {
  min-width: 140px;
  max-width: 280px;
  white-space: normal;
  word-break: break-word;
}

.empty-cell {
  padding: 32px 10px !important;
  color: #a0a4aa;
  text-align: center !important;
}

.report-signature {
  display: flex;
  flex-wrap: wrap;
  gap: 24px 48px;
  margin-top: 28px;
  padding-top: 16px;
  border-top: 1px solid #dfe6ef;
  color: #303133;
  font-size: 13px;
}
</style>

<style>
@media print {
  @page {
    size: A4 landscape;
    margin: 10mm;
  }

  .layout .aside,
  .layout .header {
    display: none !important;
  }

  .layout,
  .layout > .el-container {
    display: block !important;
    height: auto !important;
  }

  .layout .main {
    height: auto !important;
    padding: 0 !important;
    overflow: visible !important;
  }

  body {
    background: #fff !important;
  }

  .report-page .no-print {
    display: none !important;
  }

  .report-page .report-body {
    min-height: 0;
  }

  .report-page .report-paper {
    padding: 0;
    border: none;
    border-radius: 0;
    box-shadow: none;
  }

  .report-page .report-table {
    font-size: 10px;
  }

  .report-page .report-table thead {
    display: table-header-group;
  }

  .report-page .report-table tr {
    page-break-inside: avoid;
    break-inside: avoid;
  }

  .report-page .report-table th,
  .report-page .report-table td {
    padding: 5px 6px;
  }

  .report-page .report-table-wrap {
    overflow: visible;
  }
}
</style>
