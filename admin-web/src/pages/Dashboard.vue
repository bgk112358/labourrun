<script setup lang="ts">
import { computed, onMounted, ref } from 'vue'
import { useRouter } from 'vue-router'

import { getDashboard } from '@/api/admin'
import type { DashboardStats } from '@/api/types'
import { formatMoney, registrationStatusText } from '@/utils/format'

const router = useRouter()
const loading = ref(false)
const stats = ref<DashboardStats | null>(null)

const maxTrendRegistrations = computed(() => {
  const values = (stats.value?.trend || []).map((item) => item.registrations)
  return Math.max(1, ...values)
})

const statusItems = computed(() => {
  const distribution = stats.value?.statusDistribution || {}
  return Object.entries(distribution)
    .filter(([, count]) => count > 0)
    .map(([status, count]) => ({
      status,
      label: registrationStatusText[status] || status,
      count,
    }))
})

async function load() {
  loading.value = true
  try {
    stats.value = await getDashboard()
  } finally {
    loading.value = false
  }
}

onMounted(load)
</script>

<template>
  <div v-loading="loading">
    <el-row :gutter="16">
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="活动总数" :value="stats?.totals.activities ?? 0" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="已发布活动" :value="stats?.totals.publishedActivities ?? 0" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="报名总数" :value="stats?.totals.registrations ?? 0" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="用户总数" :value="stats?.totals.users ?? 0" />
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="second-row">
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="今日报名" :value="stats?.todayRegistrations ?? 0" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="今日通过" :value="stats?.todayApproved ?? 0" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="今日签到" :value="stats?.todayCheckins ?? 0" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="进行中活动" :value="stats?.ongoingActivities ?? 0" />
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16">
      <el-col :span="6">
        <el-card class="stat-card clickable" @click="router.push('/registrations?status=pending')">
          <el-statistic title="待审核" :value="stats?.pendingAudits ?? 0" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="待处理退款" :value="stats?.pendingRefunds ?? 0" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card">
          <el-statistic title="今日支付金额（元）" :value="(stats?.todayPaidAmount ?? 0) / 100" :precision="2" />
        </el-card>
      </el-col>
      <el-col :span="6">
        <el-card class="stat-card clickable" @click="router.push('/activities')">
          <el-statistic title="活动管理入口" value="进入" />
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="data-row">
      <el-col :span="14">
        <el-card shadow="never">
          <template #header>近 7 天报名趋势</template>
          <div class="trend-list">
            <div v-for="item in stats?.trend || []" :key="item.date" class="trend-item">
              <div class="trend-bar-wrap">
                <div
                  class="trend-bar"
                  :style="{ height: `${Math.max(4, (item.registrations / maxTrendRegistrations) * 100)}%` }"
                />
              </div>
              <div class="trend-value">{{ item.registrations }}</div>
              <div class="trend-date">{{ item.date.slice(5) }}</div>
              <div class="trend-sub">签到 {{ item.checkins }}</div>
              <div class="trend-sub">支付 ¥{{ formatMoney(item.paidAmount) }}</div>
            </div>
          </div>
        </el-card>
      </el-col>
      <el-col :span="10">
        <el-card shadow="never">
          <template #header>报名状态分布</template>
          <div v-if="statusItems.length" class="status-tags">
            <el-tag v-for="item in statusItems" :key="item.status" type="info">
              {{ item.label }}：{{ item.count }}
            </el-tag>
          </div>
          <el-empty v-else description="暂无报名数据" :image-size="60" />
        </el-card>
      </el-col>
    </el-row>

    <el-row :gutter="16" class="data-row">
      <el-col :span="14">
        <el-card shadow="never">
          <template #header>热门活动排行</template>
          <el-table :data="stats?.activityRanking || []" size="small">
            <el-table-column type="index" label="#" width="50" />
            <el-table-column prop="title" label="活动" min-width="200" show-overflow-tooltip />
            <el-table-column prop="registrationCount" label="报名数" width="90" />
            <el-table-column prop="approvedCount" label="已通过" width="90" />
            <el-table-column label="名额" width="80">
              <template #default="{ row }">{{ row.quota ?? '不限' }}</template>
            </el-table-column>
            <el-table-column label="操作" width="80">
              <template #default="{ row }">
                <el-button link type="primary" @click="router.push(`/activities/${row.id}`)">
                  查看
                </el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-card>
      </el-col>
      <el-col :span="10">
        <el-card shadow="never">
          <template #header>待办提醒</template>
          <div class="todo-list">
            <div
              v-for="item in stats?.todo || []"
              :key="item.type"
              class="todo-item"
              @click="router.push(item.path)"
            >
              <span>{{ item.title }}</span>
              <el-badge :value="item.count" :max="99" type="warning" />
            </div>
          </div>
        </el-card>
      </el-col>
    </el-row>

    <el-card class="quick-card">
      <template #header>快捷操作</template>
      <el-space wrap>
        <el-button type="primary" @click="router.push('/activities/new')">新建活动</el-button>
        <el-button @click="router.push('/activities')">活动管理</el-button>
        <el-button @click="router.push('/registrations')">报名管理</el-button>
        <el-button @click="router.push('/registrations/report')">报名报表</el-button>
        <el-button @click="router.push('/checkins')">签到管理</el-button>
      </el-space>
    </el-card>
  </div>
</template>

<style scoped>
.stat-card {
  margin-bottom: 16px;
}
.second-row {
  margin-top: 4px;
}
.clickable {
  cursor: pointer;
}
.data-row {
  margin-top: 8px;
}
.trend-list {
  display: grid;
  grid-template-columns: repeat(7, minmax(0, 1fr));
  gap: 10px;
}
.trend-item {
  text-align: center;
}
.trend-bar-wrap {
  display: flex;
  align-items: flex-end;
  justify-content: center;
  height: 120px;
  padding: 6px 0;
  border-radius: 6px;
  background: #f5f9ff;
}
.trend-bar {
  width: 18px;
  min-height: 4px;
  border-radius: 4px 4px 0 0;
  background: #409eff;
}
.trend-value {
  margin-top: 6px;
  font-weight: 600;
  color: #303133;
}
.trend-date {
  margin-top: 2px;
  color: #606266;
  font-size: 12px;
}
.trend-sub {
  margin-top: 2px;
  color: #909399;
  font-size: 11px;
}
.status-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
}
.todo-list {
  display: grid;
  gap: 10px;
}
.todo-item {
  display: flex;
  align-items: center;
  justify-content: space-between;
  padding: 10px 12px;
  border: 1px solid #eef2f7;
  border-radius: 8px;
  cursor: pointer;
}
.todo-item:hover {
  background: #f7fbff;
}
.quick-card {
  margin-top: 8px;
}
</style>
