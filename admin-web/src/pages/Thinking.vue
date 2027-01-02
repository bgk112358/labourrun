<script setup lang="ts">
import { onMounted, reactive, ref } from 'vue'

import { getThinkingRecords } from '@/api/admin'
import type { ThinkingRecordsResponse, ThinkingTrainingRecordItem } from '@/api/types'
import { formatDateTime } from '@/utils/format'

const loading = ref(false)
const rows = ref<ThinkingTrainingRecordItem[]>([])
const total = ref(0)
const stats = ref<ThinkingRecordsResponse['stats']>({
  totalSessions: 0,
  totalUsers: 0,
  totalDurationSeconds: 0,
  todayDurationSeconds: 0,
  levelDistribution: [],
})
const filters = reactive({
  keyword: '',
  level: '',
  page: 1,
  pageSize: 20,
})

async function load() {
  loading.value = true
  try {
    const data = await getThinkingRecords({
      page: filters.page,
      pageSize: filters.pageSize,
      keyword: filters.keyword || undefined,
      level: filters.level || undefined,
    })
    rows.value = data.list
    total.value = data.total
    stats.value = data.stats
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
  filters.level = ''
  filters.page = 1
  load()
}

function formatDuration(seconds?: number | null) {
  const value = Number(seconds || 0)
  if (!value) return '0 秒'
  if (value < 60) return `${value} 秒`
  const hours = Math.floor(value / 3600)
  const minutes = Math.floor((value % 3600) / 60)
  const rest = value % 60
  const parts: string[] = []
  if (hours) parts.push(`${hours} 小时`)
  if (minutes) parts.push(`${minutes} 分`)
  if (rest && !hours) parts.push(`${rest} 秒`)
  return parts.join(' ') || '0 秒'
}

function levelTagType(level: string): 'success' | 'warning' | 'danger' {
  if (level === 'beginner') return 'success'
  if (level === 'middle') return 'warning'
  return 'danger'
}

function distributionWidth(seconds: number) {
  if (!stats.value.totalDurationSeconds) return 0
  return Math.max(4, Math.round((seconds * 100) / stats.value.totalDurationSeconds))
}

onMounted(load)
</script>

<template>
  <div class="thinking-page">
    <div class="stat-cards">
      <div class="stat-card yellow">
        <div class="stat-icon">🚌</div>
        <div class="stat-body">
          <div class="stat-value">{{ stats.totalSessions }}</div>
          <div class="stat-label">训练总次数</div>
        </div>
      </div>
      <div class="stat-card blue">
        <div class="stat-icon">👧</div>
        <div class="stat-body">
          <div class="stat-value">{{ stats.totalUsers }}</div>
          <div class="stat-label">参与人数</div>
        </div>
      </div>
      <div class="stat-card green">
        <div class="stat-icon">⏱️</div>
        <div class="stat-body">
          <div class="stat-value">{{ formatDuration(stats.totalDurationSeconds) }}</div>
          <div class="stat-label">累计训练时长</div>
        </div>
      </div>
      <div class="stat-card peach">
        <div class="stat-icon">📅</div>
        <div class="stat-body">
          <div class="stat-value">{{ formatDuration(stats.todayDurationSeconds) }}</div>
          <div class="stat-label">今日训练时长</div>
        </div>
      </div>
    </div>

    <el-card shadow="never" class="main-card">
      <div class="notice-bar">
        <span class="notice-icon">ℹ️</span>
        后台仅记录小程序用户的训练阶段和训练时长，不记录答题内容或答案明细。
      </div>

      <div v-if="stats.levelDistribution.length" class="level-dist">
        <div v-for="item in stats.levelDistribution" :key="item.level" class="level-item">
          <div class="level-head">
            <span class="level-name">{{ item.levelText }}</span>
            <span class="level-num">{{ item.sessions }} 次 · {{ formatDuration(item.durationSeconds) }}</span>
          </div>
          <div class="level-track">
            <div class="level-fill" :style="{ width: distributionWidth(item.durationSeconds) + '%' }"></div>
          </div>
        </div>
      </div>

      <el-form :inline="true" class="filter">
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            placeholder="昵称/姓名/手机号"
            clearable
            style="width: 190px"
            @keyup.enter="search"
          />
        </el-form-item>
        <el-form-item label="阶段">
          <el-select v-model="filters.level" placeholder="全部" clearable style="width: 120px">
            <el-option label="初阶" value="beginner" />
            <el-option label="中阶" value="middle" />
            <el-option label="高阶" value="advanced" />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
        </el-form-item>
      </el-form>

      <el-table v-loading="loading" :data="rows" border>
        <el-table-column label="用户" min-width="170">
          <template #default="{ row }">
            <div class="user-main">{{ row.nickname }}</div>
            <div v-if="row.realName || row.phone" class="user-sub">
              {{ row.realName || '' }}{{ row.realName && row.phone ? ' · ' : '' }}{{ row.phone || '' }}
            </div>
          </template>
        </el-table-column>
        <el-table-column label="阶段" width="100" align="center">
          <template #default="{ row }">
            <el-tag :type="levelTagType(row.level)" effect="light">{{ row.levelText }}</el-tag>
          </template>
        </el-table-column>
        <el-table-column label="训练时长" width="170" align="center">
          <template #default="{ row }">{{ formatDuration(row.durationSeconds) }}</template>
        </el-table-column>
        <el-table-column label="记录时间" width="180">
          <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
        </el-table-column>
        <el-table-column label="用户ID" min-width="170" prop="userId" />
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
  </div>
</template>

<style scoped>
.thinking-page {
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  min-height: calc(100vh - 60px);
  box-sizing: border-box;
  background: #f7f8fa;
}
.stat-cards {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 16px;
}
.stat-card {
  display: flex;
  align-items: center;
  gap: 14px;
  padding: 18px 20px;
  border-radius: 16px;
  color: #4a3b34;
}
.stat-card.yellow {
  background: linear-gradient(135deg, #fff8db, #ffefb3);
}
.stat-card.blue {
  background: linear-gradient(135deg, #eaf4ff, #d7e9ff);
}
.stat-card.green {
  background: linear-gradient(135deg, #eaf8f1, #d4f0e2);
}
.stat-card.peach {
  background: linear-gradient(135deg, #fff1e6, #ffe0cc);
}
.stat-icon {
  width: 48px;
  height: 48px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 24px;
}
.stat-value {
  font-size: 22px;
  font-weight: 700;
  line-height: 1.25;
}
.stat-label {
  margin-top: 4px;
  font-size: 13px;
  color: #8a7a70;
}
.notice-bar {
  margin-bottom: 14px;
  padding: 10px 14px;
  border-radius: 10px;
  background: #fffaf0;
  border: 1px solid #ffe9bf;
  color: #8a6d3b;
  font-size: 13px;
}
.notice-icon {
  margin-right: 6px;
}
.level-dist {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 16px;
  padding: 14px 16px;
  border-radius: 12px;
  background: #fbfcfe;
  border: 1px solid #eef2f7;
}
.level-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  font-size: 13px;
  color: #606266;
}
.level-name {
  font-weight: 600;
}
.level-num {
  color: #909399;
  font-size: 12px;
}
.level-track {
  height: 8px;
  margin-top: 8px;
  border-radius: 999px;
  background: #eef2f7;
  overflow: hidden;
}
.level-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #ffd66b, #ffb84d);
}
.filter {
  margin-bottom: 4px;
}
.user-main {
  font-weight: 600;
  color: #303133;
}
.user-sub {
  margin-top: 2px;
  font-size: 12px;
  color: #909399;
}
.pagination {
  margin-top: 16px;
  justify-content: flex-end;
}
</style>
