<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'

import {
  createRelay,
  deleteRelay,
  deleteRelayEntry,
  getRelay,
  getRelays,
  updateRelay,
} from '@/api/admin'
import type { RelayDetail, RelayListItem } from '@/api/types'
import { useAuthStore } from '@/stores/auth'
import { formatDateTime } from '@/utils/format'

const authStore = useAuthStore()
const canManage = computed(() => {
  const permissions = authStore.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('relay:manage')
})

const loading = ref(false)
const rows = ref<RelayListItem[]>([])
const total = ref(0)
const filters = reactive({
  keyword: '',
  visible: '',
  status: '',
  page: 1,
  pageSize: 20,
})

const visibleLoadingId = ref('')
const statusLoadingId = ref('')

const formDialog = ref(false)
const saving = ref(false)
const form = reactive({
  id: '',
  title: '',
  description: '',
  remarkExample: '',
  visible: false,
  status: 'open',
  capacity: 0,
  phoneRequired: false,
  activityTime: '',
  sort: 0,
})

const drawerVisible = ref(false)
const drawerLoading = ref(false)
const detail = ref<RelayDetail | null>(null)

async function load() {
  loading.value = true
  try {
    const data = await getRelays({
      page: filters.page,
      pageSize: filters.pageSize,
      keyword: filters.keyword || undefined,
      visible: filters.visible || undefined,
      status: filters.status || undefined,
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

function reset() {
  filters.keyword = ''
  filters.visible = ''
  filters.status = ''
  filters.page = 1
  load()
}

function openCreate() {
  form.id = ''
  form.title = ''
  form.description = ''
  form.remarkExample = ''
  form.visible = false
  form.status = 'open'
  form.capacity = 0
  form.phoneRequired = false
  form.activityTime = ''
  form.sort = 0
  formDialog.value = true
}

function openEdit(row: RelayListItem) {
  form.id = row.id
  form.title = row.title
  form.description = row.description || ''
  form.remarkExample = row.remarkExample || ''
  form.visible = row.visible
  form.status = row.status
  form.capacity = row.capacity || 0
  form.phoneRequired = row.phoneRequired
  form.activityTime = row.activityTime || ''
  form.sort = row.sort || 0
  formDialog.value = true
}

async function submitForm() {
  const title = form.title.trim()
  if (!title) {
    ElMessage.warning('请输入接龙主题')
    return
  }
  saving.value = true
  try {
    const payload = {
      title,
      description: form.description.trim() || null,
      remarkExample: form.remarkExample.trim() || null,
      visible: form.visible,
      status: form.status,
      capacity: Number(form.capacity) || 0,
      phoneRequired: form.phoneRequired,
      activityTime: form.activityTime || null,
      sort: Number(form.sort) || 0,
    }
    if (form.id) {
      await updateRelay(form.id, payload)
      ElMessage.success('接龙项目已更新')
    } else {
      await createRelay(payload)
      ElMessage.success('接龙项目已创建')
    }
    formDialog.value = false
    await load()
  } finally {
    saving.value = false
  }
}

function buildPayload(row: RelayListItem, patch: Record<string, unknown> = {}) {
  return {
    title: row.title,
    description: row.description || null,
    remarkExample: row.remarkExample || null,
    visible: row.visible,
    status: row.status,
    capacity: row.capacity || 0,
    phoneRequired: row.phoneRequired,
    activityTime: row.activityTime || null,
    sort: row.sort || 0,
    ...patch,
  }
}

async function onVisibleChange(row: RelayListItem) {
  const next = row.visible
  visibleLoadingId.value = row.id
  try {
    const updated = await updateRelay(row.id, buildPayload(row, { visible: next }))
    row.visible = updated.visible
    row.updatedAt = updated.updatedAt
    ElMessage.success(next ? '已在小程序展示' : '已从小程序隐藏')
  } catch {
    row.visible = !next
  } finally {
    visibleLoadingId.value = ''
  }
}

async function toggleStatus(row: RelayListItem) {
  const nextStatus = row.status === 'open' ? 'closed' : 'open'
  const ending = nextStatus === 'closed'
  try {
    await ElMessageBox.confirm(
      ending
        ? `确认结束接龙「${row.title}」？结束后小程序不能再提交、修改或取消，但仍可查看名单。`
        : `确认重新开始接龙「${row.title}」？`,
      ending ? '结束接龙' : '重新开始接龙',
      {
        type: 'warning',
        confirmButtonText: ending ? '结束接龙' : '重新开始',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }
  statusLoadingId.value = row.id
  try {
    const updated = await updateRelay(row.id, buildPayload(row, { status: nextStatus }))
    row.status = updated.status
    row.isOpen = updated.isOpen
    ElMessage.success(ending ? '接龙已结束' : '接龙已重新开始')
  } finally {
    statusLoadingId.value = ''
  }
}

async function openEntries(row: RelayListItem) {
  drawerVisible.value = true
  detail.value = null
  await loadDetail(row.id)
}

async function loadDetail(id: string) {
  drawerLoading.value = true
  try {
    detail.value = await getRelay(id)
  } finally {
    drawerLoading.value = false
  }
}

async function refreshDetail() {
  if (!detail.value) return
  await loadDetail(detail.value.id)
}

async function handleDeleteEntry(entryId: string, nickname: string) {
  if (!detail.value) return
  try {
    await ElMessageBox.confirm(
      `确认删除「${nickname}」的这条接龙记录？删除后其他接龙顺序号会自动顺延。`,
      '删除接龙记录',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }
  const updated = await deleteRelayEntry(detail.value.id, entryId)
  detail.value = updated
  ElMessage.success(
    updated.result && updated.result.promotedCount
      ? '接龙记录已删除，候补已自动接上'
      : '接龙记录已删除',
  )
  await load()
}

async function handleDelete(row: RelayListItem) {
  try {
    await ElMessageBox.confirm(
      `确认删除接龙项目「${row.title}」？该项目下的 ${row.entryCount} 条接龙记录会一并删除，且不可恢复。`,
      '删除接龙项目',
      {
        type: 'warning',
        confirmButtonText: '删除',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }
  await deleteRelay(row.id)
  ElMessage.success('接龙项目已删除')
  if (detail.value && detail.value.id === row.id) {
    drawerVisible.value = false
    detail.value = null
  }
  await load()
}

onMounted(load)
</script>

<template>
  <div class="relays-page">
    <el-card shadow="never" class="top-card">
      <el-form :inline="true" class="filter">
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            placeholder="主题/说明/示例"
            clearable
            style="width: 190px"
            @keyup.enter="search"
          />
        </el-form-item>
        <el-form-item label="小程序可见">
          <el-select v-model="filters.visible" placeholder="全部" clearable style="width: 110px">
            <el-option label="可见" value="1" />
            <el-option label="隐藏" value="0" />
          </el-select>
        </el-form-item>
        <el-form-item label="接龙状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 110px">
            <el-option label="进行中" value="open" />
            <el-option label="已结束" value="closed" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
          <el-button v-if="canManage" type="success" @click="openCreate">新建接龙</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="table-card" shadow="never">
      <div class="table-body">
        <el-table v-loading="loading" :data="rows" border height="100%">
          <el-table-column label="接龙主题" min-width="190">
            <template #default="{ row }">
              <el-link v-if="canManage" type="primary" :underline="false" @click="openEdit(row)">
                {{ row.title }}
              </el-link>
              <span v-else>{{ row.title }}</span>
              <div v-if="row.description" class="subtitle ellipsis">{{ row.description }}</div>
            </template>
          </el-table-column>
          <el-table-column label="报名示例" min-width="170">
            <template #default="{ row }">
              <span v-if="row.remarkExample">{{ row.remarkExample }}</span>
              <span v-else class="muted-text">未设置</span>
            </template>
          </el-table-column>
          <el-table-column label="接龙 / 上限" width="112" align="center">
            <template #default="{ row }">
              <el-button link type="primary" @click="openEntries(row)">
                {{ row.confirmedCount }}/{{ row.capacity > 0 ? row.capacity : '不限' }}
              </el-button>
              <div v-if="row.waitlistCount > 0" class="waitlist-count">候补 {{ row.waitlistCount }} 条</div>
            </template>
          </el-table-column>
          <el-table-column label="小程序可见" width="118" align="center">
            <template #default="{ row }">
              <el-switch
                v-model="row.visible"
                :loading="visibleLoadingId === row.id"
                :disabled="!canManage"
                @change="onVisibleChange(row)"
              />
            </template>
          </el-table-column>
          <el-table-column label="接龙状态" width="92" align="center">
            <template #default="{ row }">
              <el-tag :type="row.isOpen ? 'success' : 'info'">
                {{ row.isOpen ? '进行中' : '已结束' }}
              </el-tag>
            </template>
          </el-table-column>
          <el-table-column label="排序" width="68" align="center" prop="sort" />
          <el-table-column label="创建时间" width="160">
            <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
          </el-table-column>
          <el-table-column label="操作" width="210" class-name="nowrap-cell">
            <template #default="{ row }">
              <div class="action-group">
                <el-button v-if="canManage" link type="primary" @click="openEdit(row)">编辑</el-button>
                <el-button link type="info" @click="openEntries(row)">名单</el-button>
                <el-button
                  v-if="canManage"
                  link
                  :type="row.isOpen ? 'warning' : 'success'"
                  :loading="statusLoadingId === row.id"
                  @click="toggleStatus(row)"
                >
                  {{ row.isOpen ? '结束' : '重新开始' }}
                </el-button>
                <el-button v-if="canManage" link type="danger" @click="handleDelete(row)">删除</el-button>
              </div>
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

    <el-dialog
      v-model="formDialog"
      :title="form.id ? '编辑接龙项目' : '新建接龙项目'"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-form label-width="112px">
        <el-form-item label="接龙主题" required>
          <el-input
            v-model="form.title"
            maxlength="100"
            show-word-limit
            placeholder="请输入接龙主题"
          />
        </el-form-item>
        <el-form-item label="接龙说明">
          <el-input
            v-model="form.description"
            type="textarea"
            :rows="4"
            maxlength="2000"
            show-word-limit
            placeholder="填写接龙说明、时间、注意事项等"
          />
        </el-form-item>
        <el-form-item label="报名示例">
          <el-input
            v-model="form.remarkExample"
            maxlength="200"
            show-word-limit
            placeholder="例如：张三"
          />
          <div class="form-tip">显示在小程序名字输入框的示例提示中，引导用户按示例填写名字。</div>
        </el-form-item>
        <el-form-item label="活动签到时间">
          <el-date-picker
            v-model="form.activityTime"
            type="datetime"
            value-format="YYYY-MM-DD HH:mm"
            format="YYYY-MM-DD HH:mm"
            placeholder="请选择活动签到时间"
            clearable
            style="width: 100%"
          />
          <div class="form-tip">显示在小程序接龙详情的活动签到时间。</div>
        </el-form-item>
        <el-form-item label="需要手机号">
          <el-switch v-model="form.phoneRequired" />
          <span class="form-tip inline-tip">开启后小程序报名需填写手机号；仅在后台可见，小程序名单不显示</span>
        </el-form-item>
        <el-form-item label="小程序可见">
          <el-switch v-model="form.visible" />
          <span class="form-tip inline-tip">关闭后小程序列表和详情均不可见，数据保留</span>
        </el-form-item>
        <el-form-item label="预设接龙人数">
          <el-input-number v-model="form.capacity" :min="0" :max="99999" controls-position="right" />
          <span class="form-tip inline-tip">0 或留空表示不限制；满额后进入候补</span>
          <div class="form-tip">有人取消接龙时，按候补顺序自动补位；调大上限或改为 0 时也会按顺序补位。</div>
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="form.sort" :min="0" :max="99999" controls-position="right" />
          <span class="form-tip inline-tip">数值越大越靠前</span>
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="formDialog = false">取消</el-button>
        <el-button type="primary" :loading="saving" @click="submitForm">
          {{ form.id ? '保存' : '创建' }}
        </el-button>
      </template>
    </el-dialog>

    <el-drawer
      v-model="drawerVisible"
      :title="detail ? `接龙名单 · ${detail.title}` : '接龙名单'"
      size="880px"
    >
      <div v-loading="drawerLoading" class="drawer-body">
        <template v-if="detail">
          <div class="drawer-summary">
            <div class="summary-main">
              <div class="summary-row">
                <span class="summary-label">接龙状态：</span>
                <el-tag :type="detail.isOpen ? 'success' : 'info'" size="small">
                  {{ detail.isOpen ? '进行中' : '已结束' }}
                </el-tag>
                <el-tag :type="detail.visible ? 'success' : 'info'" size="small" class="ml-8">
                  {{ detail.visible ? '小程序可见' : '小程序隐藏' }}
                </el-tag>
                <el-tag v-if="detail.isFull" type="warning" size="small" class="ml-8">已满</el-tag>
                <el-tag v-if="detail.phoneRequired" type="info" size="small" class="ml-8">需填手机号</el-tag>
              </div>
              <div class="summary-desc">
                接龙 {{ detail.confirmedCount }}/{{ detail.capacity > 0 ? detail.capacity : '不限' }} 条，
                候补接龙 {{ detail.waitlistCount }} 条
              </div>
              <div v-if="detail.description" class="summary-desc">{{ detail.description }}</div>
              <div v-if="detail.activityTime" class="summary-desc">
                活动签到时间：{{ detail.activityTime }}
              </div>
              <div v-if="detail.remarkExample" class="summary-desc">
                报名示例：{{ detail.remarkExample }}
              </div>
            </div>
            <el-button :loading="drawerLoading" @click="refreshDetail">刷新</el-button>
          </div>

          <el-table :data="detail.entries" border empty-text="暂无接龙记录">
            <el-table-column label="顺序" width="68" align="center" prop="orderText" />
            <el-table-column label="类型" width="96" align="center">
              <template #default="{ row }">
                <el-tag :type="row.status === 'waitlisted' ? 'warning' : 'success'" size="small">
                  {{ row.statusText }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="昵称" width="110" show-overflow-tooltip>
              <template #default="{ row }">
                <span>{{ row.nickname }}</span>
                <el-tag v-if="row.isMine" size="small" type="success" class="ml-8">我</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="名字" min-width="140">
              <template #default="{ row }">
                <span class="remark-text">{{ row.remark }}</span>
              </template>
            </el-table-column>
            <el-table-column label="手机号" width="124">
              <template #default="{ row }">
                <span>{{ row.phone || '-' }}</span>
              </template>
            </el-table-column>
            <el-table-column label="提交时间" width="150">
              <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="70" align="center">
              <template #default="{ row }">
                <el-button link type="danger" @click="handleDeleteEntry(row.id, row.nickname)">
                  删除
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.relays-page {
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
:deep(.el-table .cell) {
  padding-left: 8px;
  padding-right: 8px;
}
.pagination {
  flex: 0 0 auto;
  margin-top: 16px;
  justify-content: flex-end;
}
.subtitle {
  margin-top: 4px;
  color: #909399;
  font-size: 12px;
  max-width: 280px;
}
.ellipsis {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.muted-text {
  color: #c0c4cc;
}
.waitlist-count {
  margin-top: 2px;
  font-size: 12px;
  line-height: 1.4;
  color: #e6a23c;
}
:deep(.nowrap-cell .cell) {
  white-space: nowrap;
}
.action-group {
  display: inline-flex;
  align-items: center;
  gap: 8px;
  white-space: nowrap;
  line-height: 1;
  vertical-align: middle;
}
.action-group :deep(.el-button) {
  margin-left: 0;
  padding-top: 0;
  padding-bottom: 0;
}
.form-tip {
  margin-top: 4px;
  font-size: 12px;
  line-height: 1.5;
  color: #909399;
}
.inline-tip {
  margin-top: 0;
  margin-left: 12px;
}
.drawer-body {
  min-height: 200px;
}
.drawer-summary {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
  margin-bottom: 16px;
}
.summary-main {
  flex: 1;
  min-width: 0;
}
.summary-row {
  display: flex;
  align-items: center;
  flex-wrap: wrap;
  gap: 4px;
}
.summary-label {
  font-size: 13px;
  color: #606266;
}
.summary-desc {
  margin-top: 8px;
  font-size: 13px;
  line-height: 1.6;
  color: #606266;
  white-space: pre-wrap;
  word-break: break-word;
}
.remark-text {
  white-space: pre-wrap;
  word-break: break-word;
}
.ml-8 {
  margin-left: 8px;
}
</style>
