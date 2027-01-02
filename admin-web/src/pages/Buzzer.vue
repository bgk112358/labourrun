<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, onUnmounted, reactive, ref } from 'vue'

import {
  cancelBuzzerDestroy,
  getBuzzerChannelDetail,
  getBuzzerChannels,
  requestBuzzerDestroy,
} from '@/api/admin'
import type { BuzzerChannelAdminDetail, BuzzerChannelAdminItem } from '@/api/types'

const loading = ref(false)
const channels = ref<BuzzerChannelAdminItem[]>([])
const filters = reactive({
  status: '',
  keyword: '',
})
const nowTick = ref(Date.now())

const drawerVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<BuzzerChannelAdminDetail | null>(null)
const detailId = ref('')

let listTimer: number | null = null
let tickTimer: number | null = null

function pad(value: number) {
  return String(value).padStart(2, '0')
}

function formatMs(ms?: number | null) {
  if (!ms) return '-'
  const date = new Date(ms)
  return `${date.getFullYear()}-${pad(date.getMonth() + 1)}-${pad(date.getDate())} ${pad(date.getHours())}:${pad(date.getMinutes())}:${pad(date.getSeconds())}`
}

function formatSeconds(ms?: number | null) {
  if (!ms || ms < 0) return '0.0s'
  return `${(ms / 1000).toFixed(1)}s`
}

function destroyRemain(forceAtMs?: number | null) {
  if (!forceAtMs) return ''
  const remain = Math.max(0, Math.ceil((forceAtMs - nowTick.value) / 1000))
  const minutes = Math.floor(remain / 60)
  const seconds = remain % 60
  return `${minutes}:${pad(seconds)}`
}

function statusTagType(status: string) {
  if (status === 'active') return 'success'
  if (status === 'pending_delete') return 'warning'
  return 'info'
}

function roundStatusText(status: string) {
  const map: Record<string, string> = {
    idle: '等待中',
    ready: '红灯准备',
    running: '抢答中',
    judging: '待判定',
    finished: '已结束',
  }
  return map[status] || status || '-'
}

function roundTypeText(type?: string | null) {
  if (type === 'text') return '文字题'
  if (type === 'choice') return '选择题'
  return '-'
}

function roundStatusTag(status: string) {
  const map: Record<string, string> = {
    ready: 'warning',
    running: 'danger',
    judging: 'primary',
    finished: 'info',
  }
  return map[status] || 'info'
}

function finishReasonText(reason?: string | null) {
  const map: Record<string, string> = {
    correct: '最先答对',
    timeout: '超时无人答对',
    judged: '发起人判定答对',
    no_answer: '发起人判定无人答对',
  }
  return reason ? map[reason] || reason : '-'
}

async function loadChannels(silent = false) {
  if (loading.value) return
  if (!silent) loading.value = true
  try {
    channels.value = await getBuzzerChannels({
      status: filters.status || undefined,
      keyword: filters.keyword.trim() || undefined,
    })
  } finally {
    if (!silent) loading.value = false
  }
}

function search() {
  loadChannels()
}

function reset() {
  filters.status = ''
  filters.keyword = ''
  loadChannels()
}

async function loadDetail(silent = false) {
  if (!detailId.value) return
  if (detailLoading.value) return
  if (!silent) detailLoading.value = true
  try {
    detail.value = await getBuzzerChannelDetail(detailId.value)
  } finally {
    if (!silent) detailLoading.value = false
  }
}

async function openDetail(row: BuzzerChannelAdminItem) {
  detailId.value = row.id
  detail.value = null
  drawerVisible.value = true
  await loadDetail()
}

async function handleDestroy(row: BuzzerChannelAdminItem) {
  try {
    await ElMessageBox.confirm(
      `确认销毁频道「${row.name}」吗？销毁后频道立即冻结，需频道内所有成员在 5 分钟内确认后销毁，超时将强制销毁；用户端不可见、不可加入。`,
      '销毁频道',
      { type: 'warning', confirmButtonText: '确认销毁', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  await requestBuzzerDestroy(row.id)
  ElMessage.success('已发起销毁，等待成员确认或 5 分钟后强制销毁')
  await loadChannels()
  if (drawerVisible.value && detailId.value === row.id) await loadDetail()
}

async function handleCancelDestroy(row: BuzzerChannelAdminItem) {
  try {
    await ElMessageBox.confirm(`确认取消销毁频道「${row.name}」吗？`, '取消销毁', {
      type: 'warning',
      confirmButtonText: '取消销毁确认',
    })
  } catch {
    return
  }
  await cancelBuzzerDestroy(row.id)
  ElMessage.success('已取消销毁，频道恢复正常')
  await loadChannels()
  if (drawerVisible.value && detailId.value === row.id) await loadDetail()
}

onMounted(() => {
  loadChannels()
  listTimer = window.setInterval(() => {
    loadChannels(true)
    if (drawerVisible.value && detailId.value) loadDetail(true)
  }, 3000)
  tickTimer = window.setInterval(() => {
    nowTick.value = Date.now()
  }, 1000)
})

onUnmounted(() => {
  if (listTimer) window.clearInterval(listTimer)
  if (tickTimer) window.clearInterval(tickTimer)
})
</script>

<template>
  <div class="buzzer-page">
    <el-card shadow="never">
      <el-form :inline="true" class="filter">
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 150px">
            <el-option label="进行中" value="active" />
            <el-option label="待销毁确认" value="pending_delete" />
            <el-option label="已销毁" value="deleted" />
          </el-select>
        </el-form-item>
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            placeholder="频道名称 / 频道号"
            clearable
            style="width: 200px"
            @keyup.enter="search"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
        </el-form-item>
        <el-form-item>
          <span class="tip-line">每 3 秒自动刷新，可实时观察频道与抢答活动（后台只观察和销毁，不参与活动、不改判）。</span>
        </el-form-item>
      </el-form>

      <el-table v-loading="loading" :data="channels" border>
        <el-table-column label="频道" min-width="180">
          <template #default="{ row }">
            <div class="main-text">{{ row.name }}</div>
            <div class="sub-text">频道号：{{ row.code }}</div>
          </template>
        </el-table-column>
        <el-table-column label="创建人 / 发起人" min-width="140">
          <template #default="{ row }">
            <div class="main-text">{{ row.ownerName }}</div>
            <div class="sub-text">发起人：{{ row.initiatorName || '未指定' }}</div>
          </template>
        </el-table-column>
        <el-table-column label="人数" width="110" align="center">
          <template #default="{ row }">
            <div>{{ row.memberCount }} 人</div>
            <div class="sub-text">在线 {{ row.onlineCount }}</div>
          </template>
        </el-table-column>
        <el-table-column label="状态" width="130" align="center">
          <template #default="{ row }">
            <el-tag :type="statusTagType(row.status)">{{ row.statusText }}</el-tag>
            <div v-if="row.status === 'pending_delete' && row.destroy" class="destroy-count">
              {{ row.destroy.confirmedCount }}/{{ row.destroy.totalMembers }} 已确认 · 剩 {{ destroyRemain(row.destroy.forceAtMs) }}
            </div>
          </template>
        </el-table-column>
        <el-table-column label="当前题目" min-width="220">
          <template #default="{ row }">
            <div v-if="row.roundNo">
              <el-tag size="small" :type="roundStatusTag(row.roundStatus)">
                {{ roundStatusText(row.roundStatus) }}
              </el-tag>
              <span class="round-no">第 {{ row.roundNo }} 题 · {{ roundTypeText(row.roundType) }}</span>
              <div class="sub-text ellipsis">{{ row.roundQuestion }}</div>
            </div>
            <span v-else class="sub-text">暂无题目</span>
          </template>
        </el-table-column>
        <el-table-column label="创建时间" width="165">
          <template #default="{ row }">{{ formatMs(row.createdAtMs) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="200" fixed="right">
          <template #default="{ row }">
            <el-button link type="primary" @click="openDetail(row)">查看</el-button>
            <el-button
              v-if="row.status === 'active'"
              link
              type="danger"
              @click="handleDestroy(row)"
            >销毁频道</el-button>
            <el-button
              v-if="row.status === 'pending_delete'"
              link
              type="warning"
              @click="handleCancelDestroy(row)"
            >取消销毁</el-button>
          </template>
        </el-table-column>
      </el-table>
    </el-card>

    <el-drawer v-model="drawerVisible" title="频道活动详情" size="820px">
      <div v-loading="detailLoading" class="detail-body">
        <template v-if="detail">
          <el-descriptions :column="2" border size="small">
            <el-descriptions-item label="频道名称">
              {{ detail.name }}（{{ detail.code }}）
            </el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="statusTagType(detail.status)">{{ detail.statusText }}</el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="创建人">{{ detail.ownerName }}</el-descriptions-item>
            <el-descriptions-item label="发起人">{{ detail.initiatorName || '未指定' }}</el-descriptions-item>
            <el-descriptions-item label="成员 / 在线">
              {{ detail.memberCount }} 人 / {{ detail.onlineCount }} 在线
            </el-descriptions-item>
            <el-descriptions-item label="创建时间">{{ formatMs(detail.createdAtMs) }}</el-descriptions-item>
            <el-descriptions-item v-if="detail.status === 'deleted'" label="销毁时间">
              {{ formatMs(detail.deletedAtMs) }}
            </el-descriptions-item>
            <el-descriptions-item v-if="detail.status === 'deleted'" label="销毁原因">
              {{ detail.deleteReason || '-' }}
            </el-descriptions-item>
            <el-descriptions-item v-if="detail.destroy" label="销毁确认" :span="2">
              发起人：{{ detail.destroy.requestedBy || '管理员' }}，已确认
              {{ detail.destroy.confirmedCount }}/{{ detail.destroy.totalMembers }}，剩余时间
              {{ destroyRemain(detail.destroy.forceAtMs) }}（{{ formatMs(detail.destroy.forceAtMs) }} 强制销毁）
            </el-descriptions-item>
          </el-descriptions>

          <div v-if="detail.status === 'pending_delete'" class="section">
            <div class="section-title">销毁确认情况</div>
            <el-tag v-for="item in detail.confirms" :key="item.userId" type="success" class="confirm-tag">
              {{ item.nickname }} · {{ formatMs(item.confirmedAtMs) }}
            </el-tag>
            <span v-if="!detail.confirms.length" class="sub-text">暂无成员确认</span>
          </div>

          <div class="section">
            <div class="section-title">成员与积分榜（{{ detail.members.length }}）</div>
            <el-table :data="detail.members" border size="small">
              <el-table-column label="排名" width="60" align="center">
                <template #default="{ row, $index }">{{ $index + 1 }}</template>
              </el-table-column>
              <el-table-column label="昵称" min-width="140">
                <template #default="{ row }">
                  {{ row.nickname }}
                  <el-tag v-if="row.isOwner" size="small" type="warning" class="mini-tag">创建人</el-tag>
                  <el-tag v-if="row.isInitiator" size="small" type="success" class="mini-tag">发起人</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="在线" width="70" align="center">
                <template #default="{ row }">
                  <el-tag :type="row.online ? 'success' : 'info'" size="small">{{ row.online ? '在线' : '离线' }}</el-tag>
                </template>
              </el-table-column>
              <el-table-column label="积分" width="80" align="center" prop="score" />
              <el-table-column label="累计有效用时" width="120" align="center">
                <template #default="{ row }">{{ formatSeconds(row.totalEffectiveMs) }}</template>
              </el-table-column>
              <el-table-column label="加入时间" width="160">
                <template #default="{ row }">{{ formatMs(row.joinedMs) }}</template>
              </el-table-column>
            </el-table>
          </div>

          <div class="section">
            <div class="section-title">题目与作答记录（最近 {{ detail.rounds.length }} 题）</div>
            <div v-if="!detail.rounds.length" class="sub-text">暂无题目记录</div>
            <div v-for="roundItem in detail.rounds" :key="roundItem.id" class="round-card">
              <div class="round-head">
                <div class="round-title">
                  第 {{ roundItem.no }} 题 · {{ roundTypeText(roundItem.type) }} · {{ roundItem.question }}
                </div>
                <el-tag size="small" :type="roundStatusTag(roundItem.status)">
                  {{ roundStatusText(roundItem.status) }}
                </el-tag>
              </div>
              <div class="round-meta">
                发起人：{{ roundItem.createdByName }} · 时长 {{ roundItem.durationSeconds }} 秒 · 发布
                {{ formatMs(roundItem.createdAtMs) }} · 绿灯 {{ formatMs(roundItem.startAtMs) }} · 结束
                {{ formatMs(roundItem.finishedAtMs) }}
              </div>
              <div v-if="roundItem.type === 'choice' && roundItem.options" class="round-options">
                <span v-for="opt in roundItem.options" :key="opt.key" class="option-item">
                  {{ opt.key }}. {{ opt.text }}
                </span>
                <span v-if="roundItem.correctOption" class="correct-text">
                  正确答案：{{ roundItem.correctOption }}
                </span>
              </div>
              <div v-if="roundItem.type === 'text' && roundItem.correctAnswerText" class="correct-text">
                正确答案：{{ roundItem.correctAnswerText }}
              </div>
              <div class="round-meta">
                结果：{{ finishReasonText(roundItem.finishReason) }}
                <template v-if="roundItem.winnerName"> · 正确用户：{{ roundItem.winnerName }}</template>
                <template v-else> · 无人答对</template>
              </div>
              <el-table
                v-if="roundItem.answers.length"
                :data="roundItem.answers"
                border
                size="small"
                class="answer-table"
              >
                <el-table-column label="用户" width="130" prop="nickname" />
                <el-table-column v-if="roundItem.type === 'choice'" label="选项" width="70" align="center" prop="option" />
                <el-table-column v-else label="答案" min-width="180" prop="answerText" show-overflow-tooltip />
                <el-table-column label="结果" width="80" align="center">
                  <template #default="{ row }">
                    <el-tag :type="row.isCorrect ? 'success' : 'info'" size="small">
                      {{ row.isCorrect ? '正确' : '未选中' }}
                    </el-tag>
                  </template>
                </el-table-column>
                <el-table-column label="罚时" width="80" align="center">
                  <template #default="{ row }">{{ formatSeconds(row.penaltyMs) }}</template>
                </el-table-column>
                <el-table-column label="有效用时" width="90" align="center">
                  <template #default="{ row }">{{ formatSeconds(row.effectiveMs) }}</template>
                </el-table-column>
                <el-table-column label="提交时间" width="160">
                  <template #default="{ row }">{{ formatMs(row.submittedMs) }}</template>
                </el-table-column>
              </el-table>
            </div>
          </div>
        </template>
      </div>
    </el-drawer>
  </div>
</template>

<style scoped>
.buzzer-page {
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  min-height: calc(100vh - 60px);
  box-sizing: border-box;
  background: #f7f8fa;
}
.filter {
  margin-bottom: 4px;
}
.tip-line {
  color: #909399;
  font-size: 13px;
}
.main-text {
  font-weight: 600;
  color: #303133;
}
.sub-text {
  margin-top: 2px;
  font-size: 12px;
  color: #909399;
}
.ellipsis {
  max-width: 240px;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.destroy-count {
  margin-top: 4px;
  font-size: 12px;
  color: #e6a23c;
}
.round-no {
  margin-left: 8px;
  font-size: 13px;
  color: #606266;
}
.detail-body {
  min-height: 200px;
}
.section {
  margin-top: 20px;
}
.section-title {
  margin-bottom: 10px;
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.confirm-tag {
  margin: 0 8px 8px 0;
}
.mini-tag {
  margin-left: 6px;
}
.round-card {
  margin-bottom: 14px;
  padding: 14px 16px;
  border-radius: 10px;
  background: #fafbfc;
  border: 1px solid #eef1f5;
}
.round-head {
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 12px;
}
.round-title {
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  line-height: 1.5;
}
.round-meta {
  margin-top: 8px;
  font-size: 12px;
  line-height: 1.6;
  color: #909399;
}
.round-options {
  margin-top: 8px;
  font-size: 13px;
  color: #606266;
  line-height: 1.7;
}
.option-item {
  display: inline-block;
  margin-right: 16px;
}
.correct-text {
  margin-top: 6px;
  font-size: 13px;
  font-weight: 600;
  color: #67c23a;
}
.answer-table {
  margin-top: 10px;
}
</style>
