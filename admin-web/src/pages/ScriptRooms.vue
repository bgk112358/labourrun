<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import { getScriptRoom, getScriptRooms, removeScriptRoomPlayer } from '@/api/admin'
import type { ScriptRoomDetail, ScriptRoomListItem, ScriptRoomPlayerInfo } from '@/api/types'
import { formatDateTime } from '@/utils/format'
import {
  scriptPhaseText,
  scriptRoomStatusTagType,
  scriptRoomStatusText,
} from '@/utils/script'

const loading = ref(false)
const rows = ref<ScriptRoomListItem[]>([])
const total = ref(0)
const dateRange = ref<string[]>([])
const filters = reactive({
  keyword: '',
  status: '',
  page: 1,
  pageSize: 20,
})

const drawerVisible = ref(false)
const detailLoading = ref(false)
const detail = ref<ScriptRoomDetail | null>(null)
const removingUserId = ref('')

async function load() {
  loading.value = true
  try {
    const data = await getScriptRooms({
      page: filters.page,
      pageSize: filters.pageSize,
      keyword: filters.keyword || undefined,
      status: filters.status || undefined,
      dateFrom: dateRange.value?.[0] || undefined,
      dateTo: dateRange.value?.[1] || undefined,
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
  filters.status = ''
  dateRange.value = []
  filters.page = 1
  load()
}

async function openDetail(row: ScriptRoomListItem) {
  drawerVisible.value = true
  detailLoading.value = true
  detail.value = null
  try {
    detail.value = await getScriptRoom(row.id)
  } finally {
    detailLoading.value = false
  }
}

function phaseActText(row: { phase: string; currentActNo: number; totalActs: number }) {
  const phase = scriptPhaseText[row.phase] || row.phase
  if (!row.currentActNo) return phase
  return `${phase} · 第${row.currentActNo}/${row.totalActs}幕`
}

function resultTypeText(value?: string | null) {
  if (value === 'correct') return '正确结局'
  if (value === 'wrong') return '错误结局'
  return '-'
}

function playerStatusText(status: string) {
  if (status === 'active') return '在场'
  if (status === 'left') return '已离开'
  if (status === 'removed') return '已移出'
  return status
}

async function handleRemovePlayer(row: ScriptRoomPlayerInfo) {
  if (!detail.value || removingUserId.value) return
  try {
    await ElMessageBox.confirm(
      `确认将玩家「${row.nickname || '该玩家'}」移出房间「${detail.value.roomCode}」？移出后该玩家不能再次加入本房间，已选角色会被释放。`,
      '移出成员',
      { type: 'warning', confirmButtonText: '移出' },
    )
  } catch {
    return
  }
  removingUserId.value = row.userId
  try {
    detail.value = await removeScriptRoomPlayer(detail.value.id, row.userId)
    ElMessage.success('已移出成员')
    await load()
  } finally {
    removingUserId.value = ''
  }
}

onMounted(load)
</script>

<template>
  <div>
    <div class="page-shell">
    <el-card shadow="never" class="top-card">
      <el-form :inline="true" class="filter">
        <el-form-item label="关键词">
          <el-input
            v-model="filters.keyword"
            placeholder="房间码/剧本名/房主"
            clearable
            style="width: 200px"
            @keyup.enter="search"
          />
        </el-form-item>
        <el-form-item label="状态">
          <el-select v-model="filters.status" placeholder="全部" clearable style="width: 120px">
            <el-option label="等待中" value="waiting" />
            <el-option label="游戏中" value="playing" />
            <el-option label="已结束" value="finished" />
            <el-option label="已解散" value="dissolved" />
          </el-select>
        </el-form-item>
        <el-form-item label="创建时间">
          <el-date-picker
            v-model="dateRange"
            type="daterange"
            value-format="YYYY-MM-DD"
            range-separator="至"
            start-placeholder="开始日期"
            end-placeholder="结束日期"
            style="width: 260px"
          />
        </el-form-item>
        <el-form-item>
          <el-button type="primary" @click="search">查询</el-button>
          <el-button @click="reset">重置</el-button>
        </el-form-item>
      </el-form>
    </el-card>

    <el-card class="table-card" shadow="never">
      <div class="table-body">
      <el-table v-loading="loading" :data="rows" border height="100%">
        <el-table-column label="房间码" width="78">
          <template #default="{ row }">
            <el-link type="primary" :underline="false" @click="openDetail(row)">
              {{ row.roomCode }}
            </el-link>
          </template>
        </el-table-column>
        <el-table-column prop="scriptTitle" label="剧本" min-width="90" show-overflow-tooltip />
        <el-table-column label="房主" min-width="70" show-overflow-tooltip>
          <template #default="{ row }">{{ row.host?.nickname || '-' }}</template>
        </el-table-column>
        <el-table-column label="人数" width="56">
          <template #default="{ row }">{{ row.playerCount }} / {{ row.roleCount }}</template>
        </el-table-column>
        <el-table-column label="状态" width="74">
          <template #default="{ row }">
            <el-tag :type="scriptRoomStatusTagType(row.status)">
              {{ scriptRoomStatusText[row.status] || row.status }}
            </el-tag>
          </template>
        </el-table-column>
        <el-table-column label="当前进度" width="122" show-overflow-tooltip>
          <template #default="{ row }">{{ phaseActText(row) }}</template>
        </el-table-column>
        <el-table-column label="开始时间" width="148">
          <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
        </el-table-column>
        <el-table-column label="结束时间" width="148">
          <template #default="{ row }">{{ formatDateTime(row.finishedAt) }}</template>
        </el-table-column>
        <el-table-column label="操作" width="64">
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

    <el-drawer v-model="drawerVisible" title="游戏记录详情" size="880px">
      <div v-loading="detailLoading" class="drawer-body">
        <template v-if="detail">
          <el-descriptions :column="3" border>
            <el-descriptions-item label="房间码">{{ detail.roomCode }}</el-descriptions-item>
            <el-descriptions-item label="剧本">{{ detail.scriptTitle }}</el-descriptions-item>
            <el-descriptions-item label="状态">
              <el-tag :type="scriptRoomStatusTagType(detail.status)">
                {{ scriptRoomStatusText[detail.status] || detail.status }}
              </el-tag>
            </el-descriptions-item>
            <el-descriptions-item label="当前进度">{{ phaseActText(detail) }}</el-descriptions-item>
            <el-descriptions-item label="房主">{{ detail.host?.nickname || '-' }}</el-descriptions-item>
            <el-descriptions-item label="人数">{{ detail.playerCount }} / {{ detail.roleCount }}</el-descriptions-item>
            <el-descriptions-item label="房间开始时间">{{ formatDateTime(detail.createdAt) }}</el-descriptions-item>
            <el-descriptions-item label="游戏开始时间">{{ formatDateTime(detail.startedAt) }}</el-descriptions-item>
            <el-descriptions-item label="结束时间">{{ formatDateTime(detail.finishedAt) }}</el-descriptions-item>
          </el-descriptions>

          <h3 class="section-title">角色列表</h3>
          <div class="role-tags">
            <el-tag v-for="role in detail.roles" :key="role.id" :type="role.isAnswer ? 'danger' : 'info'">
              {{ role.emoji || '🎭' }} {{ role.name }}
              <span v-if="role.isAnswer">（答案角色）</span>
            </el-tag>
            <span v-if="!detail.roles.length" class="muted">暂无角色数据</span>
          </div>

          <h3 class="section-title">玩家与角色</h3>
          <el-table :data="detail.players" border size="small">
            <el-table-column label="玩家" min-width="130">
              <template #default="{ row }">{{ row.nickname || '-' }}</template>
            </el-table-column>
            <el-table-column label="角色" min-width="120">
              <template #default="{ row }">{{ row.characterName || '未选角' }}</template>
            </el-table-column>
            <el-table-column label="身份" width="80">
              <template #default="{ row }">{{ row.isHost ? '房主' : '玩家' }}</template>
            </el-table-column>
            <el-table-column label="状态" width="90">
              <template #default="{ row }">{{ playerStatusText(row.status) }}</template>
            </el-table-column>
            <el-table-column label="加入时间" width="150">
              <template #default="{ row }">{{ formatDateTime(row.joinedAt) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="90">
              <template #default="{ row }">
                <el-button
                  v-if="detail.status === 'waiting' && row.status === 'active' && !row.isHost"
                  link
                  type="danger"
                  :loading="removingUserId === row.userId"
                  @click="handleRemovePlayer(row)"
                >
                  移出
                </el-button>
                <span v-else>-</span>
              </template>
            </el-table-column>
          </el-table>

          <h3 class="section-title">投票结果</h3>
          <div v-if="!detail.votes.length" class="muted">暂无投票记录</div>
          <el-card v-for="vote in detail.votes" :key="vote.voteId" shadow="never" class="vote-card">
            <div class="vote-head">
              <strong>
                第{{ vote.actNo ?? '-' }}幕 · {{ vote.title || '投票' }}
              </strong>
              <el-tag v-if="vote.isCulpritVote" type="danger" size="small">指认凶手</el-tag>
              <span class="vote-meta">
                已投 {{ vote.submittedCount }}/{{ vote.totalPlayers }} · 弃权 {{ vote.abstainCount }} · 未投 {{ vote.notVotedCount }}
              </span>
            </div>
            <el-table v-if="vote.counts.length" :data="vote.counts" border size="small" class="vote-counts">
              <el-table-column prop="characterName" label="角色" />
              <el-table-column prop="votes" label="得票数" width="100" />
            </el-table>
            <el-table v-if="vote.details.length" :data="vote.details" border size="small">
              <el-table-column prop="nickname" label="投票人" min-width="120" />
              <el-table-column label="投给" min-width="130">
                <template #default="{ row }">
                  {{ row.abstain ? '弃权' : (row.targetCharacterName || row.targetCharacterId || '-') }}
                </template>
              </el-table-column>
              <el-table-column label="时间" width="150">
                <template #default="{ row }">{{ formatDateTime(row.updatedAt) }}</template>
              </el-table-column>
            </el-table>
          </el-card>

          <h3 class="section-title">搜证记录</h3>
          <el-table v-if="detail.searches.length" :data="detail.searches" border size="small">
            <el-table-column prop="actNo" label="幕" width="60" />
            <el-table-column prop="nickname" label="搜证玩家" min-width="110" />
            <el-table-column prop="characterName" label="角色" min-width="100" />
            <el-table-column prop="searchTarget" label="搜查对象" min-width="110" />
            <el-table-column prop="clueTitle" label="线索" min-width="130" show-overflow-tooltip />
            <el-table-column label="公开" width="75">
              <template #default="{ row }">{{ row.isShared ? '已公开' : '未公开' }}</template>
            </el-table-column>
            <el-table-column label="时间" width="150">
              <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
            </el-table-column>
          </el-table>
          <div v-else class="muted">暂无搜证记录</div>

          <h3 class="section-title">结局判定</h3>
          <el-card v-if="detail.result" shadow="never" class="result-card">
            <div class="result-head">
              <el-tag :type="detail.result.resultType === 'correct' ? 'success' : 'warning'">
                {{ resultTypeText(detail.result.resultType) }}
              </el-tag>
              <strong>{{ detail.result.endingTitle || '' }}</strong>
            </div>
            <div v-if="detail.result.endingContent" class="result-content">
              {{ detail.result.endingContent }}
            </div>
            <div v-if="detail.result.truthContent" class="truth-content">
              <div class="truth-title">完整真相复盘</div>
              <div class="result-content">{{ detail.result.truthContent }}</div>
            </div>
          </el-card>
          <div v-else class="muted">游戏尚未结束或尚未进入最终揭晓</div>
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
.drawer-body {
  min-height: 200px;
  padding-bottom: 24px;
}
.section-title {
  margin: 22px 0 10px;
  font-size: 15px;
  color: #303133;
}
.role-tags {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  align-items: center;
}
.muted {
  color: #909399;
  font-size: 13px;
}
.vote-card {
  margin-bottom: 12px;
}
.vote-head {
  display: flex;
  align-items: center;
  gap: 8px;
  margin-bottom: 10px;
  flex-wrap: wrap;
}
.vote-meta {
  color: #909399;
  font-size: 12px;
  margin-left: auto;
}
.vote-counts {
  margin-bottom: 8px;
}
.result-head {
  display: flex;
  align-items: center;
  gap: 10px;
}
.result-content {
  margin-top: 10px;
  color: #606266;
  line-height: 1.8;
  white-space: pre-wrap;
}
.truth-content {
  margin-top: 14px;
  padding-top: 12px;
  border-top: 1px dashed #dcdfe6;
}
.truth-title {
  font-weight: 600;
  color: #303133;
}
</style>
