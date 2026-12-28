<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import { getSurvey, publishSurvey, saveSurvey } from '@/api/admin'
import type { SurveyDetail } from '@/api/types'
import { useAuthStore } from '@/stores/auth'
import { formatDateTime } from '@/utils/format'

type QuestionType = 'single' | 'multiple' | 'text' | 'textarea'

interface DraftOption {
  label: string
}

interface DraftQuestion {
  tempKey: string
  questionType: QuestionType
  title: string
  description: string
  required: boolean
  options: DraftOption[]
}

const QUESTION_TYPE_TEXT: Record<string, string> = {
  single: '单选题',
  multiple: '多选题',
  text: '单行填空',
  textarea: '多行文本',
}

const route = useRoute()
const router = useRouter()
const authStore = useAuthStore()
const surveyId = computed(() => String(route.params.id || ''))

const loading = ref(false)
const saving = ref(false)
const publishing = ref(false)
const detail = ref<SurveyDetail | null>(null)
const questions = ref<DraftQuestion[]>([])
const form = reactive({
  title: '',
  description: '',
  requireLogin: false,
  limitOnePerUser: false,
  startAt: '' as string | null,
  endAt: '' as string | null,
})

let tempSeq = 0
function nextTempKey() {
  tempSeq += 1
  return `question_${tempSeq}`
}

const canManage = computed(() => {
  const permissions = authStore.admin?.permissions || []
  return permissions.includes('*') || permissions.includes('survey:manage')
})
const canEdit = computed(() => canManage.value && detail.value?.canEdit !== false)
const canEditQuestions = computed(
  () => canEdit.value && detail.value?.canEditQuestions !== false,
)

function normalizeDateTime(value?: string | null): string {
  if (!value) return ''
  return value.replace(' ', 'T').slice(0, 19)
}

function isChoiceType(type: string) {
  return type === 'single' || type === 'multiple'
}

function isChoice(question: DraftQuestion) {
  return isChoiceType(question.questionType)
}

function optionKey(index: number) {
  return String.fromCharCode(65 + index)
}

function applyDetail(data: SurveyDetail) {
  detail.value = data
  form.title = data.title || ''
  form.description = data.description || ''
  form.requireLogin = Boolean(data.requireLogin)
  form.limitOnePerUser = Boolean(data.limitOnePerUser)
  form.startAt = normalizeDateTime(data.startAt) || null
  form.endAt = normalizeDateTime(data.endAt) || null
  questions.value = (data.questions || []).map((item) => {
    const type = (
      ['single', 'multiple', 'text', 'textarea'].includes(item.questionType)
        ? item.questionType
        : 'text'
    ) as QuestionType
    const options = isChoiceType(type)
      ? (item.options || []).map((option) => ({ label: option.label || '' }))
      : []
    while (isChoiceType(type) && options.length < 2) {
      options.push({ label: `选项 ${optionKey(options.length)}` })
    }
    return {
      tempKey: nextTempKey(),
      questionType: type,
      title: item.title || '',
      description: item.description || '',
      required: Boolean(item.required),
      options,
    }
  })
}

async function load() {
  if (!surveyId.value) {
    router.replace('/surveys')
    return
  }
  loading.value = true
  try {
    const data = await getSurvey(surveyId.value)
    applyDetail(data)
  } catch {
    router.replace('/surveys')
  } finally {
    loading.value = false
  }
}

watch(
  () => form.requireLogin,
  (value) => {
    if (!value) form.limitOnePerUser = false
  },
)

watch(
  () => form.limitOnePerUser,
  (value) => {
    if (value) form.requireLogin = true
  },
)

function addQuestion(type: QuestionType) {
  if (!canEditQuestions.value) return
  if (questions.value.length >= 100) {
    ElMessage.warning('题目最多 100 道')
    return
  }
  questions.value.push({
    tempKey: nextTempKey(),
    questionType: type,
    title: '',
    description: '',
    required: true,
    options: isChoiceType(type)
      ? [{ label: '选项 A' }, { label: '选项 B' }]
      : [],
  })
}

function removeQuestion(index: number) {
  if (!canEditQuestions.value) return
  questions.value.splice(index, 1)
}

function moveQuestion(index: number, delta: number) {
  if (!canEditQuestions.value) return
  const target = index + delta
  if (target < 0 || target >= questions.value.length) return
  const [item] = questions.value.splice(index, 1)
  questions.value.splice(target, 0, item)
}

function addOption(question: DraftQuestion) {
  if (!canEditQuestions.value) return
  if (question.options.length >= 26) {
    ElMessage.warning('单道选择题最多 26 个选项')
    return
  }
  question.options.push({ label: `选项 ${optionKey(question.options.length)}` })
}

function removeOption(question: DraftQuestion, index: number) {
  if (!canEditQuestions.value) return
  if (question.options.length <= 2) {
    ElMessage.warning('选择题至少需要保留 2 个选项')
    return
  }
  question.options.splice(index, 1)
}

function buildPayload(): Record<string, unknown> | null {
  const title = form.title.trim()
  if (!title) {
    ElMessage.warning('请输入问卷标题')
    return null
  }
  if (form.limitOnePerUser && !form.requireLogin) {
    ElMessage.warning('开启每人限填 1 次时，需要同时开启登录后填写')
    return null
  }
  if (form.startAt && form.endAt && form.startAt >= form.endAt) {
    ElMessage.warning('问卷开始时间必须早于结束时间')
    return null
  }
  const normalizedQuestions: Record<string, unknown>[] = []
  if (canEditQuestions.value) {
    for (let index = 0; index < questions.value.length; index += 1) {
      const question = questions.value[index]
      const questionTitle = question.title.trim()
      if (!questionTitle) {
        ElMessage.warning(`请输入第 ${index + 1} 题的题目`)
        return null
      }
      const description = question.description.trim()
      let options: { label: string }[] | null = null
      if (isChoice(question)) {
        if (question.options.length < 2) {
          ElMessage.warning(`第 ${index + 1} 题至少需要 2 个选项`)
          return null
        }
        options = []
        for (let optionIndex = 0; optionIndex < question.options.length; optionIndex += 1) {
          const label = question.options[optionIndex].label.trim()
          if (!label) {
            ElMessage.warning(`第 ${index + 1} 题第 ${optionIndex + 1} 个选项不能为空`)
            return null
          }
          options.push({ label })
        }
      }
      normalizedQuestions.push({
        questionType: question.questionType,
        title: questionTitle,
        description: description || null,
        required: question.required,
        options,
      })
    }
  }
  return {
    title,
    description: form.description.trim() || null,
    requireLogin: form.requireLogin,
    limitOnePerUser: form.limitOnePerUser,
    startAt: form.startAt || null,
    endAt: form.endAt || null,
    questions: normalizedQuestions,
  }
}

async function save(showMessage = true): Promise<SurveyDetail | null> {
  if (!canEdit.value) return detail.value
  const payload = buildPayload()
  if (!payload) return null
  saving.value = true
  try {
    const updated = await saveSurvey(surveyId.value, payload)
    applyDetail(updated)
    if (showMessage) ElMessage.success('问卷已保存')
    return updated
  } finally {
    saving.value = false
  }
}

async function handlePublish() {
  if (!detail.value || !canManage.value) return
  if (!questions.value.length) {
    ElMessage.warning('请先添加至少 1 道题目后再发布')
    return
  }
  if (form.endAt && new Date(form.endAt.replace(' ', 'T')).getTime() <= Date.now()) {
    ElMessage.warning('问卷结束时间已过，请先修改结束时间后再发布')
    return
  }
  const republish = detail.value.status === 'closed'
  try {
    await ElMessageBox.confirm(
      republish
        ? '确认重新发布当前问卷？将按当前起止时间恢复收集。'
        : '确认发布当前问卷？将按当前起止时间开放填写。',
      republish ? '重新发布问卷' : '发布问卷',
      {
        type: 'info',
        confirmButtonText: republish ? '重新发布' : '发布',
        cancelButtonText: '取消',
      },
    )
  } catch {
    return
  }
  publishing.value = true
  try {
    const saved = await save(false)
    if (!saved) return
    const updated = await publishSurvey(surveyId.value)
    applyDetail(updated)
    const prefix = republish ? '问卷已重新发布' : '问卷已发布'
    if (updated.fillState === 'not_started') {
      ElMessage.success(`${prefix}，将于 ${formatDateTime(updated.startAt)} 开始`)
    } else {
      ElMessage.success(prefix)
    }
  } finally {
    publishing.value = false
  }
}

function stateText() {
  if (!detail.value) return ''
  const map: Record<string, string> = {
    draft: '草稿',
    not_started: '未开始',
    open: '进行中',
    ended: '已结束',
    closed: '已停止',
  }
  return map[detail.value.fillState] || detail.value.status
}

function stateType(): 'info' | 'success' | 'warning' | 'danger' {
  if (!detail.value) return 'info'
  const map: Record<string, 'info' | 'success' | 'warning' | 'danger'> = {
    draft: 'info',
    not_started: 'warning',
    open: 'success',
    ended: 'info',
    closed: 'danger',
  }
  return map[detail.value.fillState] || 'info'
}

onMounted(load)
</script>

<template>
  <div v-loading="loading" class="survey-edit">
    <div class="header-sticky">
      <el-card shadow="never" class="header-card">
        <div class="header-row">
          <div class="header-left">
            <el-button link @click="router.push('/surveys')">← 返回列表</el-button>
            <span class="page-title">{{ detail?.title || '编辑问卷' }}</span>
            <el-tag v-if="detail" :type="stateType()">{{ stateText() }}</el-tag>
            <el-tag v-if="detail" type="info">{{ detail.questionCount }} 题</el-tag>
            <el-tag v-if="detail && detail.responseCount > 0" type="warning">
              已回收 {{ detail.responseCount }} 份
            </el-tag>
          </div>
          <div class="header-actions">
            <el-button v-if="detail" @click="router.push(`/surveys/${detail.id}/stats`)">查看结果</el-button>
            <el-button v-if="canEdit" :loading="saving" @click="save()">保存</el-button>
            <el-button
              v-if="detail && detail.status !== 'published' && canManage"
              type="primary"
              :loading="publishing"
              @click="handlePublish"
            >
              {{ detail.status === 'closed' ? '重新发布' : '发布' }}
            </el-button>
          </div>
        </div>
      </el-card>
    </div>

    <el-card shadow="never" class="content-card">
      <el-alert
        v-if="detail && !canEditQuestions"
        type="warning"
        :closable="false"
        show-icon
        class="edit-alert"
        title="该问卷已有回收数据，题目和选项已锁定；仍可修改基础信息、填写规则和起止时间。"
      />

      <div class="form-card">
        <div class="card-head">基础设置</div>
        <el-form label-width="96px" :disabled="!canEdit">
          <el-form-item label="问卷标题" required>
            <el-input v-model="form.title" maxlength="100" show-word-limit placeholder="请输入问卷标题" />
          </el-form-item>
          <el-form-item label="问卷说明">
            <el-input
              v-model="form.description"
              type="textarea"
              :rows="3"
              maxlength="1000"
              show-word-limit
              placeholder="填写人打开问卷时看到的说明（选填）"
            />
          </el-form-item>
          <div class="setting-row">
            <el-form-item label="填写方式">
              <el-switch
                v-model="form.requireLogin"
                active-text="需要登录"
                inactive-text="匿名可填"
              />
              <span class="setting-hint">
                {{ form.requireLogin ? '仅微信登录用户可以填写' : '未登录用户也可以填写' }}
              </span>
            </el-form-item>
            <el-form-item label="填写次数">
              <el-switch
                v-model="form.limitOnePerUser"
                active-text="每人限填 1 次"
                inactive-text="不限次数"
                :disabled="!canEdit || !form.requireLogin"
              />
              <span class="setting-hint">
                {{ form.limitOnePerUser ? '按微信用户限制，只能提交一次' : '登录后按用户限制，需开启登录后填写' }}
              </span>
            </el-form-item>
          </div>
          <div class="setting-row">
            <el-form-item label="开始时间">
              <el-date-picker
                v-model="form.startAt"
                type="datetime"
                value-format="YYYY-MM-DDTHH:mm:ss"
                placeholder="不限制则留空"
                clearable
                style="width: 220px"
              />
            </el-form-item>
            <el-form-item label="结束时间">
              <el-date-picker
                v-model="form.endAt"
                type="datetime"
                value-format="YYYY-MM-DDTHH:mm:ss"
                placeholder="不限制则留空"
                clearable
                style="width: 220px"
              />
            </el-form-item>
          </div>
        </el-form>
      </div>

      <div class="question-toolbar">
        <div class="toolbar-left">
          <span class="section-title">题目设置</span>
          <span class="muted">共 {{ questions.length }} 题，最多 100 题</span>
          <el-tag v-if="detail && !canEditQuestions" size="small" type="warning">题目已锁定</el-tag>
        </div>
        <div class="toolbar-actions">
          <el-button v-if="canEditQuestions" plain type="primary" @click="addQuestion('single')">+ 单选题</el-button>
          <el-button v-if="canEditQuestions" plain type="primary" @click="addQuestion('multiple')">+ 多选题</el-button>
          <el-button v-if="canEditQuestions" plain type="primary" @click="addQuestion('text')">+ 单行填空</el-button>
          <el-button v-if="canEditQuestions" plain type="primary" @click="addQuestion('textarea')">+ 多行文本</el-button>
        </div>
      </div>

      <el-empty v-if="!questions.length" description="暂无题目，点击上方按钮添加题目" :image-size="80" />

      <div v-for="(question, index) in questions" :key="question.tempKey" class="question-card">
        <div class="question-head">
          <div class="question-title-line">
            <span class="question-index">第 {{ index + 1 }} 题</span>
            <el-tag size="small" type="info">{{ QUESTION_TYPE_TEXT[question.questionType] }}</el-tag>
          </div>
          <div class="question-actions">
            <el-switch
              v-model="question.required"
              active-text="必填"
              inactive-text="选填"
              :disabled="!canEditQuestions"
            />
            <el-button link :disabled="!canEditQuestions || index === 0" @click="moveQuestion(index, -1)">上移</el-button>
            <el-button link :disabled="!canEditQuestions || index === questions.length - 1" @click="moveQuestion(index, 1)">下移</el-button>
            <el-button link type="danger" :disabled="!canEditQuestions" @click="removeQuestion(index)">删除</el-button>
          </div>
        </div>
        <div class="question-body">
          <el-input
            v-model="question.title"
            maxlength="500"
            placeholder="请输入题目标题"
            :disabled="!canEditQuestions"
          />
          <el-input
            v-model="question.description"
            maxlength="500"
            placeholder="题目说明（选填）"
            :disabled="!canEditQuestions"
            class="question-desc"
          />
          <div v-if="isChoice(question)" class="options-editor">
            <div v-for="(option, optionIndex) in question.options" :key="optionIndex" class="option-row">
              <span class="option-key">{{ optionKey(optionIndex) }}</span>
              <el-input
                v-model="option.label"
                maxlength="200"
                :placeholder="`请输入选项 ${optionKey(optionIndex)}`"
                :disabled="!canEditQuestions"
              />
              <el-button
                link
                type="danger"
                :disabled="!canEditQuestions || question.options.length <= 2"
                @click="removeOption(question, optionIndex)"
              >
                删除
              </el-button>
            </div>
            <el-button
              v-if="canEditQuestions"
              link
              type="primary"
              :disabled="question.options.length >= 26"
              @click="addOption(question)"
            >
              + 添加选项
            </el-button>
          </div>
          <div v-else class="text-hint">
            {{
              question.questionType === 'text'
                ? '单行填空：填写人输入一行文字（最多 500 字）'
                : '多行文本：填写人输入多行文字（最多 5000 字）'
            }}
          </div>
        </div>
      </div>
    </el-card>
  </div>
</template>

<style scoped>
.survey-edit {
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
  overflow-y: auto;
  overscroll-behavior: contain;
}
.edit-alert {
  margin-bottom: 16px;
}
.form-card,
.question-card {
  border: 1px solid #ebeef5;
  border-radius: 8px;
  background: #fff;
}
.form-card {
  padding: 18px 20px 6px;
}
.card-head {
  margin-bottom: 16px;
  padding-left: 10px;
  border-left: 3px solid #409eff;
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.setting-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 16px;
}
.setting-hint {
  margin-left: 12px;
  color: #909399;
  font-size: 12px;
}
.question-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin: 22px 0 12px;
  flex-wrap: wrap;
}
.toolbar-left {
  display: flex;
  align-items: baseline;
  gap: 10px;
}
.section-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.muted {
  color: #909399;
  font-size: 12px;
}
.toolbar-actions {
  display: flex;
  gap: 8px;
  flex-wrap: wrap;
}
.question-card {
  padding: 14px 16px;
  margin-bottom: 12px;
}
.question-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
  flex-wrap: wrap;
}
.question-title-line {
  display: flex;
  align-items: center;
  gap: 8px;
}
.question-index {
  font-weight: 600;
  color: #303133;
}
.question-actions {
  display: flex;
  align-items: center;
  gap: 8px;
  flex-wrap: wrap;
}
.question-body {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.question-desc :deep(.el-input__inner) {
  font-size: 13px;
}
.options-editor {
  display: flex;
  flex-direction: column;
  gap: 8px;
  padding: 10px 12px;
  border-radius: 6px;
  background: #fafafa;
  border: 1px solid #f0f2f5;
}
.option-row {
  display: flex;
  align-items: center;
  gap: 8px;
}
.option-key {
  width: 22px;
  text-align: center;
  font-weight: 600;
  color: #606266;
  flex-shrink: 0;
}
.option-row .el-input {
  flex: 1;
}
.text-hint {
  padding: 8px 10px;
  border-radius: 6px;
  background: #f5f7fa;
  color: #909399;
  font-size: 12px;
}
@media (max-width: 900px) {
  .setting-row {
    grid-template-columns: minmax(0, 1fr);
  }
}
</style>
