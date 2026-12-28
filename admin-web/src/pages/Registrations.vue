<script setup lang="ts">
import { Link } from '@element-plus/icons-vue'
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  auditRegistration,
  cancelRegistration,
  getActivities,
  getRegistration,
  getRegistrations,
} from '@/api/admin'
import type { ActivityListItem, FormField, RegistrationDetail, RegistrationListItem } from '@/api/types'
import { formatDateTime, registrationStatusText } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const loading = ref(false)
const rows = ref<RegistrationListItem[]>([])
const activities = ref<ActivityListItem[]>([])
const total = ref(0)
const drawerVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<RegistrationDetail | null>(null)

const filters = reactive({
  activityId: '',
  status: (route.query.status as string) || 'active',
  userId: (route.query.userId as string) || '',
  keyword: '',
  page: 1,
  pageSize: 20,
})

const snapshotFields = computed<FormField[]>(() => {
  const snapshot = detail.value?.formSnapshot as { fields?: FormField[] } | null
  return snapshot?.fields || []
})

const formEntries = computed(() => {
  const data = detail.value?.formData || {}
  if (snapshotFields.value.length) {
    return snapshotFields.value.map((field) => ({
      label: field.label,
      value: data[field.key],
    }))
  }
  return Object.entries(data).map(([key, value]) => ({ label: key, value }))
})

function displayValue(value: unknown) {
  if (value === null || value === undefined) return '-'
  if (Array.isArray(value)) return value.join(' / ')
  if (typeof value === 'object') return JSON.stringify(value)
  return String(value)
}

function statusType(status: string) {
  if (status === 'approved' || status === 'checked_in') return 'success'
  if (status === 'pending') return 'warning'
  if (status === 'rejected' || status === 'cancelled' || status === 'lost') return 'danger'
  if (status === 'pending_payment') return 'warning'
  return 'info'
}

function batchStyle(row: RegistrationListItem) {
  const text = String(row.batchId || '')
  let hash = 0
  for (let index = 0; index < text.length; index += 1) {
    hash = (hash * 31 + text.charCodeAt(index)) >>> 0
  }
  const hue = hash % 360
  return {
    color: `hsl(${hue}, 62%, 40%)`,
    background: `hsl(${hue}, 72%, 94%)`,
  }
}

async function loadActivities() {
  const data = await getActivities({ page: 1, pageSize: 100 })
  activities.value = data.list
}

async function load() {
  loading.value = true
  try {
    const data = await getRegistrations({
      page: filters.page,
      pageSize: filters.pageSize,
      activityId: filters.activityId || undefined,
      status: filters.status || undefined,
      userId: filters.userId || undefined,
      keyword: filters.keyword || undefined,
    })
    rows.value = data.list
    total.value = data.total
  } finally {
    loading.value = false
  }
}

function search() {
  filters.page = 1
  load()
}

function goReport() {
  router.push({
    name: 'registration-report',
    query: filters.activityId ? { activityId: filters.activityId } : {},
  })
}

function clearUserFilter() {
  filters.userId = ''
  filters.page = 1
  const query = { ...route.query }
  delete query.userId
  delete query.registrationId
  router.replace({ name: 'registrations', query })
  load()
}

function reset() {
  filters.activityId = ''
  filters.status = 'active'
  filters.userId = ''
  filters.keyword = ''
  filters.page = 1
  router.replace({ name: 'registrations', query: {} })
  load()
}

async function openDetailById(registrationId: string) {
  drawerVisible.value = true
  detailLoading.value = true
  try {
    detail.value = await getRegistration(registrationId)
  } finally {
    detailLoading.value = false
  }
}

async function openDetail(row: RegistrationListItem) {
  await openDetailById(row.id)
}

async function refreshDetail() {
  if (!detail.value) return
  detail.value = await getRegistration(detail.value.id)
  await load()
}

async function handleApprove() {
  if (!detail.value) return
  const result = await ElMessageBox.prompt('审核备注（可选）', '通过报名', {
    inputPlaceholder: '材料齐全',
    inputValue: '',
  }).catch(() => null)
  if (!result) return
  await auditRegistration(detail.value.id, { action: 'approve', remark: result.value || null })
  ElMessage.success('已通过')
  await refreshDetail()
}

async function handleReject() {
  if (!detail.value) return
  const result = await ElMessageBox.prompt('请填写拒绝原因', '拒绝报名', {
    inputPlaceholder: '请填写原因',
    inputValidator: (value) => Boolean(value && value.trim()) || '请填写原因',
  }).catch(() => null)
  if (!result) return
  await auditRegistration(detail.value.id, { action: 'reject', remark: result.value })
  ElMessage.success('已拒绝')
  await refreshDetail()
}

async function handleCancel() {
  if (!detail.value) return
  const result = await ElMessageBox.prompt('请填写取消原因', '取消报名', {
    inputPlaceholder: '请填写原因',
    inputValidator: (value) => Boolean(value && value.trim()) || '请填写原因',
  }).catch(() => null)
  if (!result) return
  await cancelRegistration(detail.value.id, { reason: result.value })
  ElMessage.success('已取消')
  await refreshDetail()
}

onMounted(async () => {
  await Promise.all([loadActivities(), load()])
  const registrationId =
    typeof route.query.registrationId === 'string' ? route.query.registrationId : ''
  if (registrationId) await openDetailById(registrationId)
})
</script>

<template>
  <div>
    <div class="page-shell">
    <el-card class="top-card">
      <el-form :inline="true" class="filter">
        <el-form-item label="活动">
          <el-select v-model="filters.activityId" placeholder="全部" clearable filterable style="width: 240px">
            <el-option v-for="item in activities" :key="item.id" :label="item.title" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="有效报名" clearable style="width: 130px">
            <el-option label="所有" value="all" />
            <el-option label="有效报名" value="active" />
            <el-option label="待审核" value="pending" />
            <el-option label="待支付" value="pending_payment" />
            <el-option label="报名成功" value="approved" />
            <el-option label="候补中" value="waitlisted" />
            <el-option label="已签到" value="checked_in" />
            <el-option label="已拒绝" value="rejected" />
            <el-option label="已取消" value="cancelled" />
          </el-select>
        </el-form-item>
        <el-form-item v-if="filters.userId" label="微信用户">
          <el-tag closable @close="clearUserFilter">ID {{ filters.userId }}</el-tag>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="姓名/手机号/报名编号" clearable @keyup.enter="search" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
          <el-button type="primary" plain @click="goReport">报名报表</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="table-card">
      <div class="table-body">
      <el-table v-loading="loading" :data="rows" border height="100%">
        <el-table-column
          prop="registrationNo"
          label="报名编号"
          width="200"
          class-name="nowrap-cell"
        />
        <el-table-column label="姓名" width="160" class-name="nowrap-cell">
          <template #default="{ row, $index }">
            <span
              v-if="row.batchSize > 1"
              class="batch-ring"
              :style="batchStyle(row)"
              :title="`同一次提交报名（共 ${row.batchSize} 人）`"
            >
              <el-icon><Link /></el-icon>
            </span>
            <span class="batch-name">{{ row.displayName || '-' }}</span>
            <span
              v-if="row.batchSize > 1 && $index === 0 && !row.batchFirst"
              class="batch-page-mark up"
            >↑ 接上页</span>
            <span
              v-if="row.batchSize > 1 && $index === rows.length - 1 && !row.batchLast"
              class="batch-page-mark down"
            >↓ 接下页</span>
          </template>
        </el-table-column>
        <el-table-column prop="displayPhone" label="手机号" width="132" class-name="nowrap-cell" />
        <el-table-column label="活动" min-width="80" show-overflow-tooltip>
          <template #default="{ row }">{{ row.activity?.title }}</template>
        </el-table-column>
        <el-table-column label="场次" width="80">
          <template #default="{ row }">{{ row.session?.name || '-' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="112">
          <template #default="{ row }">
            <el-tag :type="statusType(row.status)">{{ registrationStatusText[row.status] || row.statusText }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="提交时间" width="145">
          <template #default="{ row }">{{ formatDateTime(row.submittedAt) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="60">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">详情</el-button>
          </template>
        </el-table-column>
      </el-table>
      </div>

      <el-pagination
        v-model:current-page="filters.page"
        v-model:page-size="filters.pageSize"
        class="pagination"
        background
        layout="total, sizes, prev, pager, next"
        :total="total"
        :page-sizes="[10, 20, 50]"
        @current-change="load"
        @size-change="search"
      />
    </el-card>
    </div>

    <el-drawer v-model="drawerVisible" title="报名详情" size="680px">
      <div v-loading="detailLoading">
        <template v-if="detail">
          <el-descriptions :column="2" border>
            <el-descriptions-item label="报名编号">{{ detail.registrationNo }}</el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="statusType(detail.status)">{{ detail.statusText }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="姓名">{{ detail.displayName || detail.user?.realName || '-' }}</el-descriptions-item>
            <el-descriptions-item label="手机号">{{ detail.displayPhone || detail.user?.phone || '-' }}</el-descriptions-item>
            <el-descriptions-item label="微信用户ID">{{ detail.user?.id || '-' }}</el-descriptions-item>
            <el-descriptions-item label="活动">{{ detail.activity?.title }}</el-descriptions-item>
            <el-descriptions-item label="场次">{{ detail.session?.name || '-' }}</el-descriptions-item>
            <el-descriptions-item label="提交时间">{{ formatDateTime(detail.submittedAt) }}</el-descriptions-item>
            <el-descriptions-item label="来源">{{ detail.source }}</el-descriptions-item>
          </el-descriptions>

          <div class="section-title">报名内容</div>
          <el-descriptions :column="1" border>
            <el-descriptions-item v-for="item in formEntries" :key="item.label" :label="item.label">
              {{ displayValue(item.value) }}
            </el-descriptions-item>
          </el-descriptions>

          <div class="section-title">审核记录</div>
          <el-timeline v-if="detail.auditRecords?.length">
            <el-timeline-item
              v-for="record in detail.auditRecords"
              :key="record.id"
              :timestamp="formatDateTime(record.createdAt)"
            >
              {{ record.action === 'approve' ? '通过' : '拒绝' }}
              <span v-if="record.operator?.name">（{{ record.operator.name }}）</span>
              <div v-if="record.remark" class="remark">{{ record.remark }}</div>
            </el-timeline-item>
          </el-timeline>
          <el-empty v-else description="暂无审核记录" :image-size="60" />

          <template v-if="detail.checkin">
            <div class="section-title">签到</div>
            <el-descriptions :column="2" border>
              <el-descriptions-item label="签到时间">{{ formatDateTime(detail.checkin.checkedInAt) }}</el-descriptions-item>
              <el-descriptions-item label="方式">{{ detail.checkin.method }}</el-descriptions-item>
            </el-descriptions>
          </template>

          <div class="actions">
            <el-button v-if="detail.actions?.canAudit" type="success" @click="handleApprove">通过</el-button>
            <el-button v-if="detail.actions?.canAudit" type="danger" @click="handleReject">拒绝</el-button>
            <el-button v-if="detail.actions?.canCancel" type="warning" @click="handleCancel">取消报名</el-button>
          </div>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
:deep(.el-table .cell) {
  padding-left: 8px;
  padding-right: 8px;
}
.page-shell {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 60px);
  box-sizing: border-box;
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  overflow: hidden;
}
.top-card {
  flex: 0 0 auto;
}
.filter {
  margin-bottom: -18px;
}
.table-card {
  flex: 1;
  min-height: 0;
  margin-top: 16px;
  display: flex;
  flex-direction: column;
}
.table-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.table-body {
  flex: 1;
  min-height: 0;
}
.table-body :deep(.el-table) {
  height: 100%;
}
.pagination {
  flex: 0 0 auto;
  margin-top: 16px;
  justify-content: flex-end;
}
.section-title {
  font-weight: 600;
  margin: 20px 0 10px;
}
.remark {
  color: #909399;
  margin-top: 4px;
}
.actions {
  margin-top: 24px;
  display: flex;
  gap: 8px;
}
:deep(.nowrap-cell .cell) {
  white-space: nowrap;
}
.batch-ring {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  margin-right: 6px;
  border-radius: 50%;
  vertical-align: -4px;
}
.batch-ring .el-icon {
  font-size: 13px;
}
.batch-name {
  vertical-align: middle;
}
.batch-page-mark {
  margin-left: 6px;
  padding: 1px 5px;
  border-radius: 4px;
  font-size: 11px;
  line-height: 1.4;
}
.batch-page-mark.up {
  color: #b77900;
  background: #fff7e3;
}
.batch-page-mark.down {
  color: #2f86c2;
  background: #eef5fc;
}
</style>
