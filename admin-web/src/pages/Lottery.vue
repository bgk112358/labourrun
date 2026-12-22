<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute } from 'vue-router'

import { drawLottery, getActivities, getLotteryState } from '@/api/admin'
import type { ActivityListItem, LotteryBucket, LotteryState } from '@/api/types'
import { formatDateTime, modeText } from '@/utils/format'

const route = useRoute()
const activities = ref<ActivityListItem[]>([])
const state = ref<LotteryState | null>(null)
const loading = ref(false)
const drawing = ref(false)
const filters = reactive({
  activityId: (route.query.activityId as string) || '',
})

const lotteryActivities = computed(() =>
  activities.value.filter((item) => item.registrationMode === 'lottery'),
)

async function loadActivities() {
  const data = await getActivities({ page: 1, pageSize: 100 })
  activities.value = data.list
  if (!filters.activityId && lotteryActivities.value.length) {
    filters.activityId = lotteryActivities.value[0].id
  }
}

async function loadState() {
  if (!filters.activityId) {
    state.value = null
    return
  }
  loading.value = true
  try {
    state.value = await getLotteryState(filters.activityId)
  } finally {
    loading.value = false
  }
}

async function handleDraw(bucket: LotteryBucket) {
  if (!state.value) return
  try {
    await ElMessageBox.confirm(
      `确认对「${bucket.sessionName}」发起抽签？\n待抽签 ${bucket.enteredCount} 人，可抽名额 ${bucket.remainingQuota ?? '不限'}`,
      '发起抽签',
      { type: 'warning' },
    )
  } catch {
    return
  }
  drawing.value = true
  try {
    state.value = await drawLottery(state.value.activity.id, bucket.sessionId)
    ElMessage.success('抽签已完成')
  } finally {
    drawing.value = false
  }
}

async function handleActivityChange() {
  await loadState()
}

onMounted(async () => {
  await loadActivities()
  if (filters.activityId) await loadState()
})
</script>

<template>
  <div v-loading="loading" class="lottery-page">
    <el-card class="filter-card" shadow="never">
      <el-form inline>
        <el-form-item label="活动">
          <el-select
            v-model="filters.activityId"
            filterable
            placeholder="请选择抽签制活动"
            style="width: 320px"
            @change="handleActivityChange"
          >
            <el-option
              v-for="item in activities"
              :key="item.id"
              :label="`${item.title}${item.registrationMode === 'lottery' ? '' : '（非抽签制）'}`"
              :value="item.id"
            />
          </el-select>
        </el-form-item>
        <el-form-item>
          <el-tag v-if="state" type="info">
            {{ modeText[state.activity.registrationMode] || state.activity.registrationMode }}
          </el-tag>
        </el-form-item>
      </el-form>
    </el-card>

    <template v-if="state">
      <el-card class="activity-card" shadow="never">
        <div class="activity-head">
          <div>
            <div class="activity-title">{{ state.activity.title }}</div>
            <div class="activity-sub">
              报名截止：{{ formatDateTime(state.activity.signupEndAt) }}
            </div>
          </div>
          <el-tag :type="state.activity.canDrawAny ? 'success' : 'info'">
            {{ state.activity.canDrawAny ? '可发起抽签' : '当前不可抽签' }}
          </el-tag>
        </div>
      </el-card>

      <el-card class="table-card" shadow="never">
        <template #header>抽签场次</template>
        <div class="table-body">
        <el-table :data="state.buckets" border height="100%">
          <el-table-column prop="sessionName" label="场次" min-width="150" />
          <el-table-column label="名额" width="90">
            <template #default="{ row }">{{ row.quota ?? '不限' }}</template>
          </el-table-column>
          <el-table-column prop="occupiedCount" label="已占用" width="90" />
          <el-table-column label="剩余名额" width="100">
            <template #default="{ row }">{{ row.remainingQuota ?? '不限' }}</template>
          </el-table-column>
          <el-table-column prop="enteredCount" label="待抽签" width="90" />
          <el-table-column prop="wonCount" label="已中签" width="90" />
          <el-table-column prop="lostCount" label="未中签" width="90" />
          <el-table-column label="操作" width="130" fixed="right">
            <template #default="{ row }">
              <el-button
                type="primary"
                link
                :disabled="!row.canDraw || drawing"
                @click="handleDraw(row)"
              >
                发起抽签
              </el-button>
            </template>
          </el-table-column>
        </el-table>
        </div>
      </el-card>

      <el-card class="table-card" shadow="never">
        <template #header>抽签记录</template>
        <div class="table-body">
        <el-table :data="state.draws" border height="100%">
          <el-table-column prop="drawNo" label="批次" width="80" />
          <el-table-column label="场次" min-width="140">
            <template #default="{ row }">
              {{
                state.buckets.find((item) => item.sessionId === row.sessionId)?.sessionName ||
                '全部'
              }}
            </template>
          </el-table-column>
          <el-table-column prop="participantCount" label="参与人数" width="100" />
          <el-table-column prop="winnerCount" label="中签人数" width="100" />
          <el-table-column prop="quota" label="本次名额" width="100" />
          <el-table-column label="抽签时间" width="170">
            <template #default="{ row }">{{ formatDateTime(row.drawnAt) }}</template>
          </el-table-column>
          <el-table-column label="随机种子哈希" min-width="220" show-overflow-tooltip>
            <template #default="{ row }">{{ row.randomSeedHash || '-' }}</template>
          </el-table-column>
        </el-table>
        </div>
      </el-card>
    </template>
    <el-empty v-else class="empty-state" description="请选择抽签制活动" :image-size="90" />
  </div>
</template>

<style scoped>
.lottery-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 60px);
  box-sizing: border-box;
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  overflow: hidden;
}
.filter-card,
.activity-card {
  flex: 0 0 auto;
  margin-bottom: 14px;
}
.table-card {
  flex: 1 1 0;
  min-height: 0;
  margin-bottom: 14px;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.table-card :deep(.el-card__header) {
  flex: 0 0 auto;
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
.table-card:last-of-type {
  margin-bottom: 0;
}
.empty-state {
  flex: 1;
  justify-content: center;
}
.activity-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
}
.activity-title {
  font-size: 18px;
  font-weight: 600;
  color: #1f2329;
}
.activity-sub {
  margin-top: 6px;
  color: #8b9098;
  font-size: 13px;
}
</style>
