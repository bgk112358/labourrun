<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'

import {
  deleteActivity,
  freezeActivity,
  getActivities,
  getCategories,
  offlineActivity,
  publishActivity,
  unfreezeActivity,
} from '@/api/admin'
import type { ActivityListItem, Category } from '@/api/types'
import {
  adminActivityStatusText,
  adminActivityStatusType,
  displayStatusText,
  formatDateTime,
  formatMoney,
  modeText,
} from '@/utils/format'

const router = useRouter()
const loading = ref(false)
const rows = ref<ActivityListItem[]>([])
const categories = ref<Category[]>([])
const total = ref(0)
const filters = reactive({
  keyword: '',
  status: '',
  categoryId: '',
  page: 1,
  pageSize: 20,
})

async function load() {
  loading.value = true
  try {
    const data = await getActivities({
      page: filters.page,
      pageSize: filters.pageSize,
      keyword: filters.keyword || undefined,
      status: filters.status || undefined,
      categoryId: filters.categoryId || undefined,
    })
    rows.value = data.list
    total.value = data.total
  } finally {
    loading.value = false
  }
}

async function loadCategories() {
  categories.value = await getCategories()
}

function search() {
  filters.page = 1
  load()
}

function showDisplaying() {
  filters.status = filters.status === 'displaying' ? '' : 'displaying'
  filters.page = 1
  load()
}

function reset() {
  filters.keyword = ''
  filters.status = ''
  filters.categoryId = ''
  filters.page = 1
  load()
}

async function handlePublish(row: ActivityListItem) {
  await ElMessageBox.confirm(`确认发布「${row.title}」？`, '发布活动')
  await publishActivity(row.id)
  ElMessage.success('已发布')
  load()
}

async function handleOffline(row: ActivityListItem) {
  await ElMessageBox.confirm(`确认下架「${row.title}」？`, '下架活动')
  await offlineActivity(row.id)
  ElMessage.success('已下架')
  load()
}

async function handleFreeze(row: ActivityListItem) {
  await ElMessageBox.confirm(
    `冻结「${row.title}」后将不能再次发布，确认？`,
    '冻结活动',
    { type: 'warning' },
  )
  await freezeActivity(row.id)
  ElMessage.success('活动已冻结')
  load()
}

async function handleUnfreeze(row: ActivityListItem) {
  await ElMessageBox.confirm(`确认解冻「${row.title}」？`, '解冻活动')
  await unfreezeActivity(row.id)
  ElMessage.success('活动已解冻')
  load()
}

async function handleDelete(row: ActivityListItem) {
  await ElMessageBox.confirm(`确认删除「${row.title}」？仅草稿/已取消且无报名可删除。`, '删除活动', {
    type: 'warning',
  })
  await deleteActivity(row.id)
  ElMessage.success('已删除')
  load()
}

function statusType(status: string) {
  return adminActivityStatusType(status)
}

function openDetail(row: ActivityListItem) {
  router.push(`/activities/${row.id}`)
}

onMounted(async () => {
  await Promise.all([loadCategories(), load()])
})
</script>

<template>
  <div class="activities-page">
    <el-card class="top-card">
      <el-form :inline="true" class="filter">
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="活动标题" clearable @keyup.enter="search" />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="准备中" value="preparing" />
            <el-option label="待发布" value="pending_publish" />
            <el-option label="已发布" value="published" />
            <el-option label="展示中" value="displaying" />
            <el-option label="报名中" value="registration" />
            <el-option label="截止报名" value="signup_closed" />
            <el-option label="进行中" value="ongoing" />
            <el-option label="已结束" value="finished" />
            <el-option label="已冻结" value="frozen" />
            <el-option label="已下架" value="offline" />
          </el-select>
        </el-form-item>
        <el-form-item label="类型">
          <el-select v-model="filters.categoryId" placeholder="全部" clearable style="width: 140px">
            <el-option v-for="item in categories" :key="item.id" :label="item.name" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
          <el-button type="success" @click="router.push('/activities/new')">新建活动</el-button>
          <el-button
            :type="filters.status === 'displaying' ? 'primary' : 'default'"
            @click="showDisplaying"
          >
            展示中的活动
          </el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="table-card">
      <div class="table-body">
      <el-table
        v-loading="loading"
        :data="rows"
        border
        height="100%"
        row-class-name="clickable-row"
        @row-click="openDetail"
      >
        <el-table-column label="活动" min-width="110" show-overflow-tooltip>
          <template #default="{ row }">
            <el-link type="primary" :underline="false" @click.stop="openDetail(row)">
              {{ row.title }}
            </el-link>
          </template>
        </el-table-column>
        <el-table-column label="类型" width="82">
          <template #default="{ row }">{{ row.category?.name || '-' }}</template>
        </el-table-column>
        <el-table-column label="状态" width="96">
          <template #default="{ row }">
            <el-tag :type="statusType(row.adminStatus)">
              {{ adminActivityStatusText[row.adminStatus] || row.adminStatusText || row.adminStatus }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="展示状态" width="92">
          <template #default="{ row }">{{ displayStatusText[row.displayStatus] || row.displayStatus }}</template>
        </el-table-column>
        <el-table-column label="规则" width="84">
          <template #default="{ row }">{{ modeText[row.registrationMode] || row.registrationMode }}</template>
        </el-table-column>
        <el-table-column label="费用" width="72">
          <template #default="{ row }">{{ formatMoney(row.fee) }}</template>
        </el-table-column>
        <el-table-column label="名额" width="80">
          <template #default="{ row }">
            {{ row.approvedCount }} / {{ row.quota ?? '不限' }}
          </template>
        </el-table-column>
        <el-table-column label="报名截止" width="156">
          <template #default="{ row }">{{ formatDateTime(row.signupEndAt) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" class-name="nowrap-cell">
          <template #default="{ row }">
            <div @click.stop>
              <el-button link type="primary" @click="router.push(`/activities/${row.id}/edit`)">编辑</el-button>
              <el-button
                v-if="['preparing','pending_publish','offline','cancelled'].includes(row.adminStatus)"
                link
                type="success"
                @click="handlePublish(row)"
              >
                发布
              </el-button>
              <el-button
                v-if="row.adminStatus !== 'frozen' && row.adminStatus !== 'offline'"
                link
                type="warning"
                @click="handleOffline(row)"
              >
                下架
              </el-button>
              <el-button v-if="row.adminStatus === 'finished'" link type="danger" @click="handleFreeze(row)">
                冻结
              </el-button>
              <el-button v-if="row.adminStatus === 'frozen'" link type="warning" @click="handleUnfreeze(row)">
                解冻
              </el-button>
              <el-button v-if="row.status === 'draft' || row.status === 'cancelled'" link type="danger" @click="handleDelete(row)">
                删除
              </el-button>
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
  </div>
</template>

<style scoped>
.activities-page {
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
:deep(.clickable-row) {
  cursor: pointer;
}
:deep(.nowrap-cell .cell) {
  white-space: nowrap;
}
:deep(.nowrap-cell .el-button + .el-button) {
  margin-left: 8px;
}
</style>
