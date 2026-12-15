<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  getActivities,
  getCheckinStats,
  getCheckins,
  manualCheckin,
} from '@/api/admin'
import type { ActivityListItem, CheckinItem, CheckinStats } from '@/api/types'
import { formatDateTime, methodText } from '@/utils/format'

const loading = ref(false)
const rows = ref<CheckinItem[]>([])
const activities = ref<ActivityListItem[]>([])
const total = ref(0)
const stats = ref<CheckinStats | null>(null)
const manualVisible = ref(false)

const filters = reactive({
  activityId: '',
  method: '',
  keyword: '',
  page: 1,
  pageSize: 20,
})

const manualForm = reactive({
  registrationId: '',
  remark: '',
  force: true,
})

async function loadActivities() {
  const data = await getActivities({ page: 1, pageSize: 100 })
  activities.value = data.list
}

async function load() {
  loading.value = true
  try {
    const data = await getCheckins({
      page: filters.page,
      pageSize: filters.pageSize,
      activityId: filters.activityId || undefined,
      method: filters.method || undefined,
      keyword: filters.keyword || undefined,
    })
    rows.value = data.list
    total.value = data.total
  } finally {
    loading.value = false
  }
}

async function loadStats() {
  if (!filters.activityId) {
    stats.value = null
    return
  }
  stats.value = await getCheckinStats(filters.activityId)
}

function search() {
  filters.page = 1
  load()
  loadStats()
}

function reset() {
  filters.activityId = ''
  filters.method = ''
  filters.keyword = ''
  filters.page = 1
  load()
  loadStats()
}

function openManual() {
  manualForm.registrationId = ''
  manualForm.remark = ''
  manualForm.force = true
  manualVisible.value = true
}

async function submitManual() {
  if (!manualForm.registrationId.trim()) {
    ElMessage.warning('请输入报名 ID')
    return
  }
  await manualCheckin({
    registrationId: manualForm.registrationId.trim(),
    remark: manualForm.remark || null,
    force: manualForm.force,
  })
  ElMessage.success('签到成功')
  manualVisible.value = false
  await load()
  await loadStats()
}

onMounted(async () => {
  await Promise.all([loadActivities(), load()])
})
</script>

<template>
  <div>
    <el-card>
      <el-form :inline="true" class="filter">
        <el-form-item label="活动">
          <el-select
            v-model="filters.activityId"
            placeholder="全部"
            clearable
            filterable
            style="width: 240px"
            @change="search"
          >
            <el-option v-for="item in activities" :key="item.id" :label="item.title" :value="item.id" />
          </el-select>
        </el-form-item>
        <el-form-item label="方式">
          <el-select v-model="filters.method" placeholder="全部" clearable style="width: 120px">
            <el-option label="扫码" value="qrcode" />
            <el-option label="定位" value="location" />
            <el-option label="签到码" value="code" />
            <el-option label="手动" value="manual" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="filters.keyword" placeholder="姓名/手机号/报名编号" clearable @keyup.enter="search" />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
          <el-button type="success" @click="openManual">手动签到</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-row v-if="stats" :gutter="16" class="stats-row">
      <el-col :span="8">
        <el-card>
          <el-statistic title="应到人数" :value="stats.approvedCount" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card>
          <el-statistic title="已签到" :value="stats.checkedInCount" />
        </el-card>
      </el-col>
      <el-col :span="8">
        <el-card>
          <el-statistic title="签到率" :value="(stats.checkinRate * 100).toFixed(1)" suffix="%" />
        </el-card>
      </el-col>
    </el-row>

    <el-card class="table-card">
      <el-table v-loading="loading" :data="rows" border>
        <el-table-column
          prop="registrationId"
          label="报名 ID"
          width="210"
          class-name="nowrap-cell"
        />
        <el-table-column label="姓名" width="200" class-name="nowrap-cell">
          <template #default="{ row }">{{ row.user?.nickname || '-' }}</template>
        </el-table-column>
        <el-table-column label="手机号" width="130">
          <template #default="{ row }">{{ row.user?.phoneMasked || '-' }}</template>
        </el-table-column>
        <el-table-column label="活动" min-width="200" show-overflow-tooltip>
          <template #default="{ row }">{{ row.activity?.title }}</template>
        </el-table-column>
        <el-table-column label="场次" width="110">
          <template #default="{ row }">{{ row.session?.name || '-' }}</template>
        </el-table-column>
        <el-table-column label="方式" width="90">
          <template #default="{ row }">{{ methodText[row.method] || row.method }}</template>
        </el-table-column>
        <el-table-column label="签到时间" width="160">
          <template #default="{ row }">{{ formatDateTime(row.checkedInAt) }}</template>
        </el-table-column>
        <el-table-column label="操作人" width="200">
          <template #default="{ row }">{{ row.operator?.name || '-' }}</template>
        </el-table-column>
      </el-table>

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

    <el-dialog v-model="manualVisible" title="手动签到" width="460px">
      <el-form label-width="90px">
        <el-form-item label="报名 ID" required>
          <el-input v-model="manualForm.registrationId" placeholder="报名记录 ID" />
        </el-form-item>
        <el-form-item label="忽略时间">
          <el-switch v-model="manualForm.force" />
        </el-form-item>
        <el-form-item label="备注">
          <el-input v-model="manualForm.remark" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="manualVisible = false">取消</el-button>
        <el-button type="primary" @click="submitManual">签到</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.filter {
  margin-bottom: -18px;
}
.stats-row {
  margin-top: 16px;
}
.table-card {
  margin-top: 16px;
}
.pagination {
  margin-top: 16px;
  justify-content: flex-end;
}
:deep(.nowrap-cell .cell) {
  white-space: nowrap;
}
</style>
