<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { computed, onMounted, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { exportSurveyResponses, getSurveyResponses, getSurveyStats } from '@/api/admin'
import type { SurveyResponseItem, SurveyQuestionItem, SurveyStats } from '@/api/types'
import { useAuthStore } from '@/stores/auth'
import { formatDateTime } from '@/utils/format'

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const surveyId = computed(() => String(route.params.id || ''))
const canManage = computed(() => {
  const permissions = authStore.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('survey:manage')
})

const loading = ref(false)
const responsesLoading = ref(false)
const exporting = ref(false)
const stats = ref<SurveyStats | null>(null)
const activeTab = ref('stats')

const responseRows = ref<SurveyResponseItem[]>([])
const responseQuestions = ref<SurveyQuestionItem[]>([])
const responseTotal = ref(0)
const responsePage = ref(1)
const responsePageSize = ref(20)

const QUESTION_TYPE_TEXT: Record<string, string> = {
  single: '单选题',
  multiple: '多选题',
  text: '单行填空',
  textarea: '多行文本',
}

async function loadStats() {
  loading.value = true
  try {
    stats.value = await getSurveyStats(surveyId.value)
  } catch {
    router.replace('/surveys')
  } finally {
    loading.value = false
  }
}

async function loadResponses(page = responsePage.value) {
  responsesLoading.value = true
  try {
    const data = await getSurveyResponses(surveyId.value, {
      page,
      pageSize: responsePageSize.value,
    })
    responseRows.value = data.list
    responseQuestions.value = data.questions || []
    responseTotal.value = data.total
    responsePage.value = data.page || page
  } finally {
    responsesLoading.value = false
  }
}

function stateText() {
  const survey = stats.value?.survey
  if (!survey) return ''
  const map: Record<string, string> = {
    draft: '草稿',
    not_started: '未开始',
    open: '进行中',
    ended: '已结束',
    closed: '已停止',
  }
  return map[survey.fillState] || survey.status
}

function stateType(): 'info' | 'success' | 'warning' | 'danger' {
  const survey = stats.value?.survey
  if (!survey) return 'info'
  const map: Record<string, 'info' | 'success' | 'warning' | 'danger'> = {
    draft: 'info',
    not_started: 'warning',
    open: 'success',
    ended: 'info',
    closed: 'danger',
  }
  return map[survey.fillState] || 'info'
}

function ruleText() {
  const survey = stats.value?.survey
  if (!survey) return '-'
  const parts = [survey.requireLogin ? '需登录' : '匿名可填']
  if (survey.limitOnePerUser) parts.push('限填 1 次')
  return parts.join(' · ')
}

function periodText() {
  const survey = stats.value?.survey
  if (!survey) return '-'
  if (!survey.startAt && !survey.endAt) return '不限时间'
  const start = survey.startAt ? formatDateTime(survey.startAt).slice(5) : '不限'
  const end = survey.endAt ? formatDateTime(survey.endAt).slice(5) : '不限'
  return `${start} ~ ${end}`
}

function formatAnswer(row: SurveyResponseItem, questionId: string) {
  const answer = row.answers.find((item) => item.questionId === questionId)
  if (!answer) return '-'
  if (answer.questionType === 'single' || answer.questionType === 'multiple') {
    return answer.selectedLabels.length ? answer.selectedLabels.join('、') : '-'
  }
  return answer.text?.trim() || '-'
}

function isChoiceQuestion(question: SurveyQuestionItem) {
  return question.questionType === 'single' || question.questionType === 'multiple'
}

async function handleExport() {
  exporting.value = true
  try {
    const { blob, filename } = await exportSurveyResponses(surveyId.value)
    const url = URL.createObjectURL(blob)
    const link = document.createElement('a')
    link.href = url
    link.download = filename
    document.body.appendChild(link)
    link.click()
    link.remove()
    window.setTimeout(() => URL.revokeObjectURL(url), 1000)
    ElMessage.success('Excel 已导出')
  } catch (err) {
    ElMessage.error(err instanceof Error ? err.message : '导出失败')
  } finally {
    exporting.value = false
  }
}

onMounted(async () => {
  if (!surveyId.value) {
    router.replace('/surveys')
    return
  }
  await Promise.all([loadStats(), loadResponses(1)])
})
</script>

<template>
  <div v-loading="loading" class="survey-stats-page">
    <div class="header-sticky">
      <el-card shadow="never" class="header-card">
        <div class="header-row">
          <div class="header-left">
            <el-button link @click="router.push('/surveys')">← 返回列表</el-button>
            <span class="page-title">{{ stats?.survey.title || '问卷结果' }}</span>
            <el-tag v-if="stats" :type="stateType()">{{ stateText() }}</el-tag>
            <el-tag v-if="stats" type="info">{{ stats.questionCount }} 题</el-tag>
            <el-tag v-if="stats" type="success">已回收 {{ stats.responseCount }} 份</el-tag>
          </div>
          <div class="header-actions">
            <el-button v-if="stats && canManage" @click="router.push(`/surveys/${stats.survey.id}/edit`)">
              编辑问卷
            </el-button>
            <el-button v-if="canManage" type="success" :loading="exporting" @click="handleExport">
              导出 Excel
            </el-button>
          </div>
        </div>
      </el-card>
    </div>

    <el-card shadow="never" class="content-card">
      <el-tabs v-model="activeTab" class="stats-tabs">
        <el-tab-pane label="结果统计" name="stats">
          <div class="panel stats-panel">
            <div class="summary-grid">
              <div class="summary-block">
                <span>回收份数</span>
                <strong>{{ stats?.responseCount ?? 0 }}</strong>
                <em>全部提交记录</em>
              </div>
              <div class="summary-block">
                <span>题目数量</span>
                <strong>{{ stats?.questionCount ?? 0 }}</strong>
                <em>单选 / 多选 / 填空 / 文本</em>
              </div>
              <div class="summary-block">
                <span>填写规则</span>
                <strong class="summary-text">{{ ruleText() }}</strong>
                <em>后台可配置</em>
              </div>
              <div class="summary-block">
                <span>收集时间</span>
                <strong class="summary-text">{{ periodText() }}</strong>
                <em>按起止时间自动控制</em>
              </div>
            </div>

            <el-empty
              v-if="stats && stats.responseCount === 0"
              description="暂无回答数据，问卷被填写后这里会显示统计结果"
              :image-size="90"
            />

            <div
              v-for="(question, index) in stats?.questions || []"
              :key="question.id || index"
              class="stat-card"
            >
              <div class="stat-head">
                <div class="stat-title">
                  <span class="stat-index">第 {{ index + 1 }} 题</span>
                  <el-tag size="small" type="info">
                    {{ question.questionTypeText || QUESTION_TYPE_TEXT[question.questionType] || question.questionType }}
                  </el-tag>
                  <el-tag v-if="question.required" size="small" type="danger">必填</el-tag>
                </div>
                <span class="muted">{{ question.answeredCount ?? 0 }} 人回答</span>
              </div>
              <div class="stat-question-title">{{ question.title }}</div>
              <div v-if="question.description" class="stat-question-desc">{{ question.description }}</div>

              <template v-if="isChoiceQuestion(question)">
                <div v-if="!(question.options || []).length" class="muted">暂无选项</div>
                <div v-for="option in question.options || []" :key="option.key" class="option-stat">
                  <div class="option-line">
                    <span class="option-label">{{ option.key }}. {{ option.label }}</span>
                    <span class="option-num">{{ option.count ?? 0 }} 票 · {{ option.percent ?? 0 }}%</span>
                  </div>
                  <div class="bar-track">
                    <div
                      class="bar-fill"
                      :style="{ width: `${Math.min(100, Number(option.percent || 0))}%` }"
                    ></div>
                  </div>
                </div>
                <div v-if="question.questionType === 'multiple'" class="muted multi-tip">
                  多选题百分比按回收总份数计算，各选项百分比之和可能超过 100%。
                </div>
              </template>

              <template v-else>
                <div v-if="!(question.textAnswers || []).length" class="muted">暂无文字回答</div>
                <div v-else class="text-answer-list">
                  <div
                    v-for="(answer, answerIndex) in question.textAnswers || []"
                    :key="answer.responseId || answerIndex"
                    class="text-answer-item"
                  >
                    <span class="text-answer-index">{{ answerIndex + 1 }}</span>
                    <div class="text-answer-main">
                      <div class="text-answer-content">{{ answer.text }}</div>
                      <div class="text-answer-time">{{ formatDateTime(answer.submittedAt) }}</div>
                    </div>
                  </div>
                  <div
                    v-if="(question.textCount ?? 0) > (question.textAnswers || []).length"
                    class="muted"
                  >
                    仅展示最近 {{ (question.textAnswers || []).length }} 条，共 {{ question.textCount }} 条；
                    完整文字回答请查看“回答明细”或导出 Excel。
                  </div>
                </div>
              </template>
            </div>
          </div>
        </el-tab-pane>

        <el-tab-pane label="回答明细" name="responses">
          <div class="panel response-panel">
            <div class="table-body">
              <el-table v-loading="responsesLoading" :data="responseRows" border height="100%">
                <el-table-column label="序号" width="64" align="center">
                  <template #default="{ $index }">
                    {{ (responsePage - 1) * responsePageSize + $index + 1 }}
                  </template>
                </el-table-column>
                <el-table-column label="提交时间" width="156">
                  <template #default="{ row }">{{ formatDateTime(row.submittedAt) }}</template>
                </el-table-column>
                <el-table-column label="填写人" width="150" class-name="nowrap-cell">
                  <template #default="{ row }">
                    <span>{{ row.respondentName }}</span>
                    <el-tag v-if="row.isAnonymous" size="small" type="info" class="anon-tag">匿名</el-tag>
                    <div v-if="row.phoneMasked" class="respondent-phone">{{ row.phoneMasked }}</div>
                  </template>
                </el-table-column>
                <el-table-column
                  v-for="(question, questionIndex) in responseQuestions"
                  :key="question.id || questionIndex"
                  :label="`${questionIndex + 1}. ${question.title}`"
                  min-width="200"
                  show-overflow-tooltip
                >
                  <template #default="{ row }">
                    {{ formatAnswer(row, question.id || '') }}
                  </template>
                </el-table-column>
              </el-table>
            </div>
            <el-pagination
              v-model:current-page="responsePage"
              v-model:page-size="responsePageSize"
              class="pagination"
              background
              layout="total, prev, pager, next"
              :total="responseTotal"
              :page-sizes="[20]"
              @current-change="loadResponses"
            />
          </div>
        </el-tab-pane>
      </el-tabs>
    </el-card>
  </div>
</template>

<style scoped>
.survey-stats-page {
  display: flex;
  flex-direction: column;
  height: calc(100vh - 60px);
  box-sizing: border-box;
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  overflow: hidden;
}
.header-sticky {
  flex: 0 0 auto;
}
.header-row {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 16px;
  flex-wrap: wrap;
}
.header-left {
  display: flex;
  align-items: center;
  gap: 10px;
  flex-wrap: wrap;
}
.page-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}
.header-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.content-card {
  flex: 1;
  min-height: 0;
  margin-top: 16px;
  display: flex;
  flex-direction: column;
}
.content-card :deep(.el-card__body) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
  overflow: hidden;
}
.content-card :deep(.el-tabs) {
  flex: 1;
  min-height: 0;
  display: flex;
  flex-direction: column;
}
.content-card :deep(.el-tabs__header) {
  flex: 0 0 auto;
}
.content-card :deep(.el-tabs__content) {
  flex: 1;
  min-height: 0;
}
.content-card :deep(.el-tab-pane) {
  height: 100%;
}
.panel {
  display: flex;
  flex-direction: column;
  height: 100%;
  min-height: 0;
}
.stats-panel {
  overflow-y: auto;
  padding-right: 6px;
}
.summary-grid {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 12px;
  margin-bottom: 18px;
}
.summary-block {
  padding: 12px 14px;
  border: 1px solid #e4edf8;
  border-radius: 8px;
  background: #f7fbff;
}
.summary-block span {
  display: block;
  color: #909399;
  font-size: 12px;
}
.summary-block strong {
  display: block;
  margin-top: 6px;
  color: #409eff;
  font-size: 22px;
  line-height: 1.3;
}
.summary-block strong.summary-text {
  color: #303133;
  font-size: 14px;
  line-height: 1.6;
  min-height: 29px;
}
.summary-block em {
  display: block;
  margin-top: 4px;
  color: #a0a4aa;
  font-size: 12px;
  font-style: normal;
}
.stat-card {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  padding: 14px 16px;
  margin-bottom: 12px;
  background: #fff;
}
.stat-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
}
.stat-title {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.stat-index {
  font-weight: 600;
  color: #303133;
}
.muted {
  color: #909399;
  font-size: 12px;
}
.stat-question-title {
  margin-top: 8px;
  font-size: 14px;
  font-weight: 600;
  color: #303133;
  line-height: 1.6;
  word-break: break-word;
}
.stat-question-desc {
  margin-top: 4px;
  color: #909399;
  font-size: 12px;
  line-height: 1.6;
}
.option-stat {
  margin-top: 12px;
}
.option-line {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 5px;
  font-size: 13px;
  color: #606266;
}
.option-label {
  min-width: 0;
  word-break: break-word;
}
.option-num {
  flex-shrink: 0;
  color: #409eff;
  font-size: 12px;
}
.bar-track {
  height: 8px;
  border-radius: 999px;
  background: #f0f2f5;
  overflow: hidden;
}
.bar-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #66b1ff, #409eff);
  transition: width 0.25s ease;
}
.multi-tip {
  margin-top: 10px;
}
.text-answer-list {
  display: flex;
  flex-direction: column;
  gap: 8px;
  margin-top: 10px;
}
.text-answer-item {
  display: flex;
  align-items: flex-start;
  gap: 10px;
  padding: 10px 12px;
  border-radius: 6px;
  background: #fafafa;
  border: 1px solid #f0f2f5;
}
.text-answer-index {
  width: 22px;
  height: 22px;
  line-height: 22px;
  text-align: center;
  border-radius: 50%;
  background: #ecf5ff;
  color: #409eff;
  font-size: 12px;
  flex-shrink: 0;
}
.text-answer-main {
  flex: 1;
  min-width: 0;
}
.text-answer-content {
  color: #606266;
  font-size: 13px;
  line-height: 1.7;
  white-space: pre-wrap;
  word-break: break-word;
}
.text-answer-time {
  margin-top: 4px;
  color: #a8abb2;
  font-size: 12px;
}
.response-panel {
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
  margin-top: 12px;
  justify-content: flex-end;
}
:deep(.nowrap-cell .cell) {
  white-space: normal;
}
.anon-tag {
  margin-left: 6px;
}
.respondent-phone {
  margin-top: 2px;
  color: #909399;
  font-size: 12px;
}
@media (max-width: 1100px) {
  .summary-grid {
    grid-template-columns: repeat(2, minmax(0, 1fr));
  }
}
</style>
