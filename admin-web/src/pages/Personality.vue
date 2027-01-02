<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  getPersonalityRecord,
  getPersonalityRecords,
  getPersonalityTypes,
  updatePersonalityType,
} from '@/api/admin'
import type {
  PersonalityRecordDetail,
  PersonalityRecordItem,
  PersonalityRecordsResponse,
  PersonalityTypeItem,
} from '@/api/types'
import { formatDateTime } from '@/utils/format'

const activeTab = ref<'records' | 'types'>('records')
const loadingRecords = ref(false)
const rows = ref<PersonalityRecordItem[]>([])
const total = ref(0)
const stats = ref<PersonalityRecordsResponse['stats']>({
  totalResults: 0,
  totalUsers: 0,
  distribution: [],
  topType: null,
})
const filters = reactive({
  keyword: '',
  typeCode: '',
  page: 1,
  pageSize: 20,
})

const types = ref<PersonalityTypeItem[]>([])
const loadingTypes = ref(false)

const drawerVisible = ref(false)
const drawerLoading = ref(false)
const recordDetail = ref<PersonalityRecordDetail | null>(null)

const editDialog = ref(false)
const savingType = ref(false)
const typeForm = reactive({
  code: '',
  name: '',
  summary: '',
  description: '',
  traits: '',
  strengths: '',
  growth: '',
  workStyle: '',
  relations: '',
  careers: '',
})

async function loadRecords() {
  loadingRecords.value = true
  try {
    const data = await getPersonalityRecords({
      page: filters.page,
      pageSize: filters.pageSize,
      keyword: filters.keyword || undefined,
      typeCode: filters.typeCode || undefined,
    })
    rows.value = data.list
    total.value = data.total
    stats.value = data.stats
  } finally {
    loadingRecords.value = false
  }
}

async function loadTypes() {
  loadingTypes.value = true
  try {
    types.value = await getPersonalityTypes()
  } finally {
    loadingTypes.value = false
  }
}

function search() {
  filters.page = 1
  loadRecords()
}

function reset() {
  filters.keyword = ''
  filters.typeCode = ''
  filters.page = 1
  loadRecords()
}

async function openRecord(row: PersonalityRecordItem) {
  drawerVisible.value = true
  recordDetail.value = null
  drawerLoading.value = true
  try {
    recordDetail.value = await getPersonalityRecord(row.id)
  } finally {
    drawerLoading.value = false
  }
}

function openEditType(row: PersonalityTypeItem) {
  typeForm.code = row.code
  typeForm.name = row.name
  typeForm.summary = row.summary || ''
  typeForm.description = row.description || ''
  typeForm.traits = row.traits || ''
  typeForm.strengths = row.strengths || ''
  typeForm.growth = row.growth || ''
  typeForm.workStyle = row.workStyle || ''
  typeForm.relations = row.relations || ''
  typeForm.careers = row.careers || ''
  editDialog.value = true
}

async function submitType() {
  const name = typeForm.name.trim()
  if (!name) {
    ElMessage.warning('请输入类型名称')
    return
  }
  savingType.value = true
  try {
    await updatePersonalityType(typeForm.code, {
      name,
      summary: typeForm.summary.trim() || null,
      description: typeForm.description.trim() || null,
      traits: typeForm.traits.trim() || null,
      strengths: typeForm.strengths.trim() || null,
      growth: typeForm.growth.trim() || null,
      workStyle: typeForm.workStyle.trim() || null,
      relations: typeForm.relations.trim() || null,
      careers: typeForm.careers.trim() || null,
    })
    ElMessage.success(`${typeForm.code} 结果说明已保存`)
    editDialog.value = false
    await Promise.all([loadTypes(), loadRecords()])
  } finally {
    savingType.value = false
  }
}

function formatDuration(seconds?: number | null) {
  if (seconds === null || seconds === undefined) return '-'
  const value = Number(seconds)
  if (!value) return '0 秒'
  const minutes = Math.floor(value / 60)
  const rest = value % 60
  if (minutes <= 0) return `${rest} 秒`
  return rest ? `${minutes} 分 ${rest} 秒` : `${minutes} 分钟`
}

function distributionPercent(count: number) {
  if (!stats.value.totalResults) return 0
  return Math.round((count * 100) / stats.value.totalResults)
}

onMounted(() => {
  loadRecords()
  loadTypes()
})
</script>

<template>
  <div class="personality-page">
    <div class="stat-cards">
      <div class="stat-card peach">
        <div class="stat-icon">🧸</div>
        <div class="stat-body">
          <div class="stat-value">{{ stats.totalResults }}</div>
          <div class="stat-label">总测试次数</div>
        </div>
      </div>
      <div class="stat-card mint">
        <div class="stat-icon">🌱</div>
        <div class="stat-body">
          <div class="stat-value">{{ stats.totalUsers }}</div>
          <div class="stat-label">参与人数</div>
        </div>
      </div>
      <div class="stat-card lavender">
        <div class="stat-icon">{{ stats.topType?.emoji || '✨' }}</div>
        <div class="stat-body">
          <div class="stat-value">{{ stats.topType ? stats.topType.typeCode : '-' }}</div>
          <div class="stat-label">
            最热门类型{{ stats.topType ? ` · ${stats.topType.typeName}（${stats.topType.count} 次）` : '' }}
          </div>
        </div>
      </div>
    </div>

    <el-card shadow="never" class="main-card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="测试记录" name="records">
          <div v-if="stats.distribution.length" class="distribution-card">
            <div class="section-title">类型分布</div>
            <div class="distribution-grid">
              <div
                v-for="item in stats.distribution"
                :key="item.typeCode"
                class="distribution-item"
              >
                <div class="dist-head">
                  <span class="dist-emoji">{{ item.emoji }}</span>
                  <span class="dist-code">{{ item.typeCode }}</span>
                  <span class="dist-name">{{ item.typeName }}</span>
                  <span class="dist-count">{{ item.count }} 次</span>
                </div>
                <div class="dist-track">
                  <div
                    class="dist-fill"
                    :style="{ width: distributionPercent(item.count) + '%' }"
                  ></div>
                </div>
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
            <el-form-item label="类型">
              <el-select v-model="filters.typeCode" placeholder="全部" clearable style="width: 170px">
                <el-option
                  v-for="item in types"
                  :key="item.code"
                  :label="`${item.code} ${item.name}`"
                  :value="item.code"
                />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="search">查询</el-button>
              <el-button @click="reset">重置</el-button>
            </el-form-item>
          </el-form>

          <el-table v-loading="loadingRecords" :data="rows" border>
            <el-table-column label="测试人" min-width="150">
              <template #default="{ row }">
                <div class="user-main">{{ row.nickname }}</div>
                <div v-if="row.realName || row.phone" class="user-sub">
                  {{ row.realName || '' }}{{ row.realName && row.phone ? ' · ' : '' }}{{ row.phone || '' }}
                </div>
              </template>
            </el-table-column>
            <el-table-column label="结果类型" width="160">
              <template #default="{ row }">
                <span class="type-emoji">{{ row.typeEmoji }}</span>
                <el-tag type="warning" effect="light">{{ row.typeCode }}</el-tag>
                <span class="type-name">{{ row.typeName }}</span>
              </template>
            </el-table-column>
            <el-table-column label="一句话描述" min-width="220" show-overflow-tooltip prop="summary" />
            <el-table-column label="用时" width="100" align="center">
              <template #default="{ row }">{{ formatDuration(row.durationSeconds) }}</template>
            </el-table-column>
            <el-table-column label="测试时间" width="170">
              <template #default="{ row }">{{ formatDateTime(row.completedAt) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="80" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openRecord(row)">详情</el-button>
              </template>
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
            @current-change="loadRecords"
            @size-change="search"
          />
        </el-tab-pane>

        <el-tab-pane label="结果说明" name="types">
          <el-table v-loading="loadingTypes" :data="types" border>
            <el-table-column label="类型" width="170">
              <template #default="{ row }">
                <span class="type-emoji">{{ row.emoji }}</span>
                <el-tag type="warning" effect="light">{{ row.code }}</el-tag>
                <span class="type-name">{{ row.name }}</span>
              </template>
            </el-table-column>
            <el-table-column label="一句话描述" min-width="240" show-overflow-tooltip prop="summary" />
            <el-table-column label="类型简介" min-width="240" show-overflow-tooltip prop="description" />
            <el-table-column label="更新时间" width="170">
              <template #default="{ row }">{{ formatDateTime(row.updatedAt) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="90" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEditType(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <el-drawer v-model="drawerVisible" title="测试详情" size="820px">
      <div v-loading="drawerLoading" class="drawer-body">
        <template v-if="recordDetail">
          <div class="detail-head">
            <div class="detail-user">
              <div class="detail-nickname">{{ recordDetail.record.nickname }}</div>
              <div class="detail-sub">
                ID：{{ recordDetail.record.userId }}
                <span v-if="recordDetail.record.realName"> · {{ recordDetail.record.realName }}</span>
                <span v-if="recordDetail.record.phone"> · {{ recordDetail.record.phone }}</span>
              </div>
              <div class="detail-sub">
                测试时间：{{ formatDateTime(recordDetail.record.completedAt) }}
                · 用时：{{ formatDuration(recordDetail.record.durationSeconds) }}
              </div>
            </div>
            <div class="detail-type">
              <div class="detail-type-emoji">{{ recordDetail.result.typeEmoji }}</div>
              <div class="detail-type-code">{{ recordDetail.result.typeCode }}</div>
              <div class="detail-type-name">{{ recordDetail.result.typeName }}</div>
            </div>
          </div>

          <div class="detail-summary">{{ recordDetail.result.summary }}</div>

          <div class="dim-list">
            <div
              v-for="dim in recordDetail.result.dimensions"
              :key="dim.key"
              class="dim-item"
            >
              <div class="dim-labels">
                <span :class="{ picked: dim.preferred === dim.left }">
                  {{ dim.left }} {{ dim.leftName }} {{ dim.leftPercent }}%
                </span>
                <span class="dim-strength">倾向 {{ dim.preferred }} · {{ dim.strength }}</span>
                <span :class="{ picked: dim.preferred === dim.right }">
                  {{ dim.right }} {{ dim.rightName }} {{ dim.rightPercent }}%
                </span>
              </div>
              <div class="dim-track">
                <div
                  class="dim-fill"
                  :class="dim.preferred === dim.left ? 'left' : 'right'"
                  :style="{ width: dim.preferredPercent + '%' }"
                ></div>
              </div>
            </div>
          </div>

          <div class="section-title">作答明细（{{ recordDetail.answers.length }} 题）</div>
          <el-table :data="recordDetail.answers" border max-height="420">
            <el-table-column label="题号" width="64" align="center" prop="seq" />
            <el-table-column label="维度" width="74" align="center" prop="dimension" />
            <el-table-column label="题目" min-width="200" prop="question" />
            <el-table-column label="选择" min-width="170">
              <template #default="{ row }">{{ row.answer }}. {{ row.answerText }}</template>
            </el-table-column>
          </el-table>
        </template>
      </div>
    </el-drawer>

    <el-dialog
      v-model="editDialog"
      :title="`编辑 ${typeForm.code} 结果说明`"
      width="760px"
      :close-on-click-modal="false"
    >
      <el-form label-width="96px">
        <el-form-item label="类型名称" required>
          <el-input v-model="typeForm.name" maxlength="50" show-word-limit />
        </el-form-item>
        <el-form-item label="一句话描述">
          <el-input v-model="typeForm.summary" maxlength="500" show-word-limit />
        </el-form-item>
        <el-form-item label="类型简介">
          <el-input v-model="typeForm.description" type="textarea" :rows="3" maxlength="5000" />
        </el-form-item>
        <el-form-item label="性格特点">
          <el-input v-model="typeForm.traits" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <el-form-item label="优势亮点">
          <el-input v-model="typeForm.strengths" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <el-form-item label="成长建议">
          <el-input v-model="typeForm.growth" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <el-form-item label="工作风格">
          <el-input v-model="typeForm.workStyle" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <el-form-item label="人际交往">
          <el-input v-model="typeForm.relations" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <el-form-item label="适合职业">
          <el-input v-model="typeForm.careers" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="editDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingType" @click="submitType">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.personality-page {
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  min-height: calc(100vh - 60px);
  box-sizing: border-box;
  background: #f7f8fa;
}
.stat-cards {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 16px;
  margin-bottom: 16px;
}
.stat-card {
  display: flex;
  align-items: center;
  gap: 16px;
  padding: 20px 22px;
  border-radius: 16px;
  color: #4a3b34;
}
.stat-card.peach {
  background: linear-gradient(135deg, #fff1e6, #ffe0cc);
}
.stat-card.mint {
  background: linear-gradient(135deg, #eaf8f1, #d4f0e2);
}
.stat-card.lavender {
  background: linear-gradient(135deg, #f3edff, #e4d9fb);
}
.stat-icon {
  width: 52px;
  height: 52px;
  border-radius: 50%;
  background: rgba(255, 255, 255, 0.7);
  display: flex;
  align-items: center;
  justify-content: center;
  font-size: 26px;
}
.stat-value {
  font-size: 26px;
  font-weight: 700;
  line-height: 1.2;
}
.stat-label {
  margin-top: 4px;
  font-size: 13px;
  color: #8a7a70;
}
.main-card :deep(.el-card__body) {
  padding-top: 8px;
}
.distribution-card {
  margin-bottom: 16px;
  padding: 14px 16px 8px;
  border-radius: 14px;
  background: #fffaf6;
  border: 1px solid #ffe9d6;
}
.section-title {
  margin-bottom: 10px;
  font-size: 15px;
  font-weight: 600;
  color: #5c4a40;
}
.distribution-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 10px 20px;
}
.distribution-item {
  min-width: 0;
}
.dist-head {
  display: flex;
  align-items: center;
  gap: 6px;
  font-size: 12px;
  color: #6b5b52;
}
.dist-emoji {
  font-size: 14px;
}
.dist-code {
  font-weight: 700;
  color: #c77b50;
}
.dist-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  white-space: nowrap;
  text-overflow: ellipsis;
}
.dist-count {
  color: #9b8b82;
}
.dist-track {
  height: 6px;
  margin-top: 4px;
  border-radius: 999px;
  background: #f5e6da;
  overflow: hidden;
}
.dist-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #ffbe98, #ff9f7a);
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
.type-emoji {
  margin-right: 6px;
}
.type-name {
  margin-left: 6px;
  color: #606266;
}
.pagination {
  margin-top: 16px;
  justify-content: flex-end;
}
.drawer-body {
  min-height: 200px;
}
.detail-head {
  display: flex;
  justify-content: space-between;
  align-items: flex-start;
  gap: 16px;
  padding: 18px 20px;
  border-radius: 16px;
  background: linear-gradient(135deg, #fff7ef, #ffece0);
}
.detail-nickname {
  font-size: 18px;
  font-weight: 700;
  color: #4a3b34;
}
.detail-sub {
  margin-top: 6px;
  font-size: 13px;
  color: #8a7a70;
}
.detail-type {
  flex: none;
  width: 112px;
  padding: 10px 8px;
  border-radius: 14px;
  background: #ffffff;
  text-align: center;
  box-shadow: 0 4px 12px rgba(199, 123, 80, 0.12);
}
.detail-type-emoji {
  font-size: 24px;
}
.detail-type-code {
  margin-top: 2px;
  font-size: 22px;
  font-weight: 800;
  letter-spacing: 2px;
  color: #e88f62;
}
.detail-type-name {
  margin-top: 2px;
  font-size: 13px;
  color: #7a6a60;
}
.detail-summary {
  margin: 14px 2px 10px;
  font-size: 14px;
  color: #5c4a40;
  line-height: 1.6;
}
.dim-list {
  display: flex;
  flex-direction: column;
  gap: 12px;
  margin-bottom: 18px;
}
.dim-item {
  padding: 10px 14px;
  border-radius: 12px;
  background: #faf8f6;
}
.dim-labels {
  display: flex;
  align-items: center;
  justify-content: space-between;
  font-size: 13px;
  color: #9b8b82;
}
.dim-labels .picked {
  font-weight: 700;
  color: #d97d4f;
}
.dim-strength {
  font-size: 12px;
  color: #b0a199;
}
.dim-track {
  height: 8px;
  margin-top: 8px;
  border-radius: 999px;
  background: #efe7e1;
  overflow: hidden;
}
.dim-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #ffc59f, #ff9870);
}
.dim-fill.right {
  margin-left: auto;
  background: linear-gradient(90deg, #a7d8f0, #7fbfe3);
}
</style>
