<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  createEnglishPassage,
  createEnglishVocab,
  deleteEnglishPassage,
  getEnglishPassage,
  getEnglishPassages,
  getEnglishVocab,
  importEnglishPassages,
  updateEnglishPassage,
  updateEnglishVocab,
} from '@/api/admin'
import type {
  EnglishPassageListItem,
  EnglishQuestionItem,
  EnglishVocabItem,
} from '@/api/types'
import { formatDateTime } from '@/utils/format'

const LEVEL_OPTIONS = [
  { value: 'A1', label: 'A1 入门' },
  { value: 'A2', label: 'A2 基础' },
  { value: 'B1', label: 'B1 中级' },
  { value: 'B2', label: 'B2 中高级' },
  { value: 'C1', label: 'C1 高级' },
  { value: 'C2', label: 'C2 精通' },
]

const activeTab = ref<'passages' | 'vocab'>('passages')

const importDialog = ref(false)
const importText = ref('')
const importing = ref(false)

// ---------------- passages ----------------
const loadingPassages = ref(false)
const passages = ref<EnglishPassageListItem[]>([])
const passageTotal = ref(0)
const passageFilters = reactive({
  keyword: '',
  level: '',
  type: '',
  status: '',
  page: 1,
  pageSize: 20,
})

const passageDialog = ref(false)
const savingPassage = ref(false)
const passageForm = reactive({
  id: '',
  title: '',
  level: 'A1',
  questionType: 'cloze',
  source: '',
  content: '',
  translation: '',
  status: true,
  sort: 0,
  questions: [] as EnglishQuestionItem[],
})

function newQuestion(seq: number, type: string): EnglishQuestionItem {
  return {
    seq,
    prompt: type === 'cloze' ? `选择最合适的词填入第 ${seq} 空` : '',
    options: ['', '', '', ''],
    answer: 'A',
    explanation: '',
  }
}

function reindexQuestions() {
  passageForm.questions.forEach((item, index) => {
    item.seq = index + 1
  })
}

async function loadPassages() {
  loadingPassages.value = true
  try {
    const data = await getEnglishPassages({
      page: passageFilters.page,
      pageSize: passageFilters.pageSize,
      keyword: passageFilters.keyword || undefined,
      level: passageFilters.level || undefined,
      type: passageFilters.type || undefined,
      status: passageFilters.status || undefined,
    })
    passages.value = data.list
    passageTotal.value = data.total
  } finally {
    loadingPassages.value = false
  }
}

function searchPassages() {
  passageFilters.page = 1
  loadPassages()
}

function resetPassages() {
  passageFilters.keyword = ''
  passageFilters.level = ''
  passageFilters.type = ''
  passageFilters.status = ''
  passageFilters.page = 1
  loadPassages()
}

function openImportPassages() {
  importText.value = ''
  importDialog.value = true
}

function downloadImportTemplate() {
  const sample = {
    passages: [
      {
        title: 'The Fox and the Grapes',
        level: 'A2',
        questionType: 'cloze',
        source: '改编自《伊索寓言》公版故事 The Fox and the Grapes（Aesop\'s Fables，公版）',
        content: 'One hot afternoon, a fox saw some grapes. The grapes looked sweet and [[1]]. He jumped up to reach them, but they were too [[2]].',
        translation: '一个炎热的下午，一只狐狸看见了一些葡萄。葡萄看起来又甜又新鲜。他跳起来去够，但葡萄太高了。',
        status: true,
        sort: 0,
        questions: [
          {
            prompt: '选择最合适的词填入第 1 空',
            options: ['fresh', 'dirty', 'hard', 'small'],
            answer: 'A',
            explanation: 'fresh 表示“新鲜的”。',
          },
          {
            prompt: '选择最合适的词填入第 2 空',
            options: ['low', 'high', 'soft', 'sweet'],
            answer: 'B',
            explanation: '树上的葡萄位置很高，用 high。',
          },
        ],
      },
      {
        title: 'A Reading Sample',
        level: 'B1',
        questionType: 'reading',
        source: '原创模拟',
        content: 'A short English passage goes here.',
        translation: '这里填写中文全文翻译。',
        status: true,
        sort: 0,
        questions: [
          {
            prompt: 'What is the passage mainly about?',
            options: ['Option A', 'Option B', 'Option C', 'Option D'],
            answer: 'A',
            explanation: '解析可选填。',
          },
        ],
      },
    ],
  }
  const blob = new Blob([JSON.stringify(sample, null, 2)], { type: 'application/json;charset=utf-8' })
  const url = URL.createObjectURL(blob)
  const link = document.createElement('a')
  link.href = url
  link.download = 'english-passages-template.json'
  link.click()
  URL.revokeObjectURL(url)
}

function onImportFileChange(event: Event) {
  const input = event.target as HTMLInputElement
  const file = input.files && input.files[0]
  if (!file) return
  const reader = new FileReader()
  reader.onload = () => {
    importText.value = String(reader.result || '')
    ElMessage.success('文件已读取，请确认内容后点击导入')
  }
  reader.onerror = () => ElMessage.error('文件读取失败')
  reader.readAsText(file, 'utf-8')
  input.value = ''
}

async function submitImport() {
  const raw = importText.value.trim()
  if (!raw) {
    ElMessage.warning('请粘贴 JSON 内容或选择 JSON 文件')
    return
  }
  let parsed: unknown
  try {
    parsed = JSON.parse(raw)
  } catch {
    ElMessage.error('JSON 格式不正确，请检查括号、逗号和引号')
    return
  }
  let passages: unknown
  if (Array.isArray(parsed)) {
    passages = parsed
  } else if (parsed && typeof parsed === 'object' && Array.isArray((parsed as { passages?: unknown }).passages)) {
    passages = (parsed as { passages: unknown }).passages
  } else {
    ElMessage.error('JSON 需要是文章数组，或包含 passages 数组的对象')
    return
  }
  if (!Array.isArray(passages) || !passages.length) {
    ElMessage.warning('没有可导入的文章')
    return
  }
  importing.value = true
  try {
    const result = await importEnglishPassages({ passages })
    const skippedText = result.skipped ? `，跳过 ${result.skipped} 篇同名文章` : ''
    ElMessage.success(`导入完成：成功 ${result.imported} 篇${skippedText}`)
    importDialog.value = false
    await loadPassages()
  } finally {
    importing.value = false
  }
}

function openCreatePassage() {
  passageForm.id = ''
  passageForm.title = ''
  passageForm.level = 'A1'
  passageForm.questionType = 'cloze'
  passageForm.source = ''
  passageForm.content = ''
  passageForm.translation = ''
  passageForm.status = true
  passageForm.sort = 0
  passageForm.questions = [newQuestion(1, 'cloze')]
  passageDialog.value = true
}

async function openEditPassage(row: EnglishPassageListItem) {
  const detail = await getEnglishPassage(row.id)
  passageForm.id = detail.id
  passageForm.title = detail.title
  passageForm.level = detail.level
  passageForm.questionType = detail.questionType
  passageForm.source = detail.source || ''
  passageForm.content = detail.content
  passageForm.translation = detail.translation || ''
  passageForm.status = detail.status
  passageForm.sort = detail.sort || 0
  passageForm.questions = (detail.questions || []).map((item) => ({
    seq: item.seq,
    prompt: item.prompt,
    options: [0, 1, 2, 3].map((idx) => item.options[idx] || ''),
    answer: item.answer,
    explanation: item.explanation || '',
  }))
  passageDialog.value = true
}

function onQuestionTypeChange() {
  if (passageForm.questionType === 'cloze') {
    passageForm.questions.forEach((item, index) => {
      if (!item.prompt || /^选择最合适的词填入第 \d+ 空$/.test(item.prompt)) {
        item.prompt = `选择最合适的词填入第 ${index + 1} 空`
      }
    })
  }
}

function addQuestion() {
  reindexQuestions()
  passageForm.questions.push(
    newQuestion(passageForm.questions.length + 1, passageForm.questionType),
  )
}

function removeQuestion(index: number) {
  passageForm.questions.splice(index, 1)
  reindexQuestions()
}

async function submitPassage() {
  const title = passageForm.title.trim()
  if (!title) {
    ElMessage.warning('请输入文章标题')
    return
  }
  if (!passageForm.content.trim()) {
    ElMessage.warning('请输入英文正文')
    return
  }
  if (!passageForm.questions.length) {
    ElMessage.warning('请至少添加一道题目')
    return
  }
  for (let i = 0; i < passageForm.questions.length; i += 1) {
    const q = passageForm.questions[i]
    if (!q.prompt.trim()) {
      ElMessage.warning(`第 ${i + 1} 题题目不能为空`)
      return
    }
    if (q.options.some((option) => !String(option || '').trim())) {
      ElMessage.warning(`第 ${i + 1} 题需要填写 4 个选项`)
      return
    }
  }
  savingPassage.value = true
  try {
    const payload = {
      title,
      level: passageForm.level,
      questionType: passageForm.questionType,
      source: passageForm.source.trim() || null,
      content: passageForm.content.trim(),
      translation: passageForm.translation.trim() || null,
      status: passageForm.status,
      sort: Number(passageForm.sort) || 0,
      questions: passageForm.questions.map((item) => ({
        prompt: item.prompt.trim(),
        options: item.options.map((option) => String(option).trim()),
        answer: item.answer,
        explanation: (item.explanation || '').trim() || null,
      })),
    }
    if (passageForm.id) {
      await updateEnglishPassage(passageForm.id, payload)
      ElMessage.success('文章已更新')
    } else {
      await createEnglishPassage(payload)
      ElMessage.success('文章已创建')
    }
    passageDialog.value = false
    await loadPassages()
  } finally {
    savingPassage.value = false
  }
}

async function handleDeletePassage(row: EnglishPassageListItem) {
  try {
    await ElMessageBox.confirm(
      `确认删除文章「${row.title}」及其全部题目？删除后不可恢复。`,
      '删除文章',
      { type: 'warning', confirmButtonText: '删除', cancelButtonText: '取消' },
    )
  } catch {
    return
  }
  await deleteEnglishPassage(row.id)
  ElMessage.success('文章已删除')
  await loadPassages()
}

// ---------------- vocab ----------------
const loadingVocab = ref(false)
const vocabList = ref<EnglishVocabItem[]>([])
const vocabTotal = ref(0)
const vocabFilters = reactive({
  keyword: '',
  level: '',
  page: 1,
  pageSize: 20,
})
const vocabDialog = ref(false)
const savingVocab = ref(false)
const vocabEditing = ref(false)
const vocabForm = reactive({
  word: '',
  level: 'A1',
  pos: '',
  definition: '',
})

async function loadVocab() {
  loadingVocab.value = true
  try {
    const data = await getEnglishVocab({
      page: vocabFilters.page,
      pageSize: vocabFilters.pageSize,
      keyword: vocabFilters.keyword || undefined,
      level: vocabFilters.level || undefined,
    })
    vocabList.value = data.list
    vocabTotal.value = data.total
  } finally {
    loadingVocab.value = false
  }
}

function searchVocab() {
  vocabFilters.page = 1
  loadVocab()
}

function resetVocab() {
  vocabFilters.keyword = ''
  vocabFilters.level = ''
  vocabFilters.page = 1
  loadVocab()
}

function openCreateVocab() {
  vocabEditing.value = false
  vocabForm.word = ''
  vocabForm.level = 'A1'
  vocabForm.pos = ''
  vocabForm.definition = ''
  vocabDialog.value = true
}

function openEditVocab(row: EnglishVocabItem) {
  vocabEditing.value = true
  vocabForm.word = row.word
  vocabForm.level = row.level
  vocabForm.pos = row.pos || ''
  vocabForm.definition = row.definition || ''
  vocabDialog.value = true
}

async function submitVocab() {
  const word = vocabForm.word.trim().toLowerCase()
  if (!vocabEditing.value && !word) {
    ElMessage.warning('请输入单词')
    return
  }
  savingVocab.value = true
  try {
    if (vocabEditing.value) {
      await updateEnglishVocab(vocabForm.word, {
        level: vocabForm.level,
        pos: vocabForm.pos.trim() || null,
        definition: vocabForm.definition.trim() || null,
      })
      ElMessage.success('词汇已更新')
    } else {
      await createEnglishVocab({
        word,
        level: vocabForm.level,
        pos: vocabForm.pos.trim() || null,
        definition: vocabForm.definition.trim() || null,
      })
      ElMessage.success('词汇已添加')
    }
    vocabDialog.value = false
    await loadVocab()
  } finally {
    savingVocab.value = false
  }
}

function levelTag(level: string): 'success' | 'info' | 'warning' | 'danger' {
  if (level === 'A1' || level === 'A2') return 'success'
  if (level === 'B1' || level === 'B2') return 'warning'
  return 'danger'
}

onMounted(() => {
  loadPassages()
})
</script>

<template>
  <div class="english-page">
    <el-card shadow="never" class="main-card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="文章管理" name="passages">
          <el-form :inline="true" class="filter">
            <el-form-item label="关键词">
              <el-input
                v-model="passageFilters.keyword"
                placeholder="标题/出处/正文"
                clearable
                style="width: 190px"
                @keyup.enter="searchPassages"
              />
            </el-form-item>
            <el-form-item label="难度">
              <el-select v-model="passageFilters.level" placeholder="全部" clearable style="width: 130px">
                <el-option v-for="item in LEVEL_OPTIONS" :key="item.value" :label="item.label" :value="item.value" />
              </el-select>
            </el-form-item>
            <el-form-item label="题型">
              <el-select v-model="passageFilters.type" placeholder="全部" clearable style="width: 130px">
                <el-option label="完形填空" value="cloze" />
                <el-option label="阅读理解" value="reading" />
              </el-select>
            </el-form-item>
            <el-form-item label="状态">
              <el-select v-model="passageFilters.status" placeholder="全部" clearable style="width: 110px">
                <el-option label="启用" value="1" />
                <el-option label="下架" value="0" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="searchPassages">查询</el-button>
              <el-button @click="resetPassages">重置</el-button>
              <el-button type="success" @click="openCreatePassage">新建文章</el-button>
              <el-button type="warning" plain @click="openImportPassages">批量导入</el-button>
            </el-form-item>
          </el-form>

          <el-table v-loading="loadingPassages" :data="passages" border>
            <el-table-column label="文章标题" min-width="220">
              <template #default="{ row }">
                <el-link type="primary" :underline="false" @click="openEditPassage(row)">
                  {{ row.title }}
                </el-link>
                <div v-if="row.source" class="subtitle ellipsis">{{ row.source }}</div>
              </template>
            </el-table-column>
            <el-table-column label="难度" width="90" align="center">
              <template #default="{ row }">
                <el-tag :type="levelTag(row.level)">{{ row.level }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="题型" width="100" align="center">
              <template #default="{ row }">
                <el-tag :type="row.questionType === 'cloze' ? 'warning' : 'primary'" effect="light">
                  {{ row.typeText }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="题目数" width="80" align="center" prop="questionCount" />
            <el-table-column label="词数" width="76" align="center" prop="wordCount" />
            <el-table-column label="状态" width="80" align="center">
              <template #default="{ row }">
                <el-tag :type="row.status ? 'success' : 'info'">
                  {{ row.status ? '启用' : '下架' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="更新时间" width="160">
              <template #default="{ row }">{{ formatDateTime(row.updatedAt) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="120" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEditPassage(row)">编辑</el-button>
                <el-button link type="danger" @click="handleDeletePassage(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>

          <el-pagination
            v-model:current-page="passageFilters.page"
            v-model:page-size="passageFilters.pageSize"
            class="pagination"
            background
            layout="total, sizes, prev, pager, next"
            :total="passageTotal"
            :page-sizes="[10, 20, 50]"
            @current-change="loadPassages"
            @size-change="searchPassages"
          />
        </el-tab-pane>

        <el-tab-pane label="词汇库" name="vocab">
          <div class="vocab-notice">
            小程序按文章的 CEFR 难度自动匹配词表并高亮正文中的对应词汇；词条需填写英文释义才会高亮，点击后显示这里的英文解释。
          </div>
          <el-form :inline="true" class="filter">
            <el-form-item label="关键词">
              <el-input
                v-model="vocabFilters.keyword"
                placeholder="英文单词"
                clearable
                style="width: 190px"
                @keyup.enter="searchVocab"
              />
            </el-form-item>
            <el-form-item label="难度">
              <el-select v-model="vocabFilters.level" placeholder="全部" clearable style="width: 130px">
                <el-option v-for="item in LEVEL_OPTIONS" :key="item.value" :label="item.label" :value="item.value" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="searchVocab">查询</el-button>
              <el-button @click="resetVocab">重置</el-button>
              <el-button type="success" @click="openCreateVocab">新增词汇</el-button>
            </el-form-item>
          </el-form>

          <el-table v-loading="loadingVocab" :data="vocabList" border>
            <el-table-column label="单词" width="170" prop="word" />
            <el-table-column label="难度" width="80" align="center">
              <template #default="{ row }">
                <el-tag :type="levelTag(row.level)" size="small">{{ row.level }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="词性" width="110" prop="pos" />
            <el-table-column label="英文释义" min-width="300" show-overflow-tooltip>
              <template #default="{ row }">
                <span v-if="row.definition">{{ row.definition }}</span>
                <span v-else class="muted-text">未填写（不会高亮）</span>
              </template>
            </el-table-column>
            <el-table-column label="状态" width="90" align="center">
              <template #default="{ row }">
                <el-tag :type="row.hasDefinition ? 'success' : 'info'" size="small">
                  {{ row.hasDefinition ? '有释义' : '缺释义' }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="80" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openEditVocab(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>

          <el-pagination
            v-model:current-page="vocabFilters.page"
            v-model:page-size="vocabFilters.pageSize"
            class="pagination"
            background
            layout="total, sizes, prev, pager, next"
            :total="vocabTotal"
            :page-sizes="[20, 50, 100]"
            @current-change="loadVocab"
            @size-change="searchVocab"
          />
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <el-dialog
      v-model="passageDialog"
      :title="passageForm.id ? '编辑文章' : '新建文章'"
      width="960px"
      :close-on-click-modal="false"
      top="4vh"
    >
      <el-form label-width="96px">
        <div class="form-row">
          <el-form-item label="文章标题" required class="grow">
            <el-input v-model="passageForm.title" maxlength="200" show-word-limit />
          </el-form-item>
          <el-form-item label="难度" required>
            <el-select v-model="passageForm.level" style="width: 130px">
              <el-option v-for="item in LEVEL_OPTIONS" :key="item.value" :label="item.label" :value="item.value" />
            </el-select>
          </el-form-item>
          <el-form-item label="题型" required>
            <el-select v-model="passageForm.questionType" style="width: 130px" @change="onQuestionTypeChange">
              <el-option label="完形填空" value="cloze" />
              <el-option label="阅读理解" value="reading" />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item label="出处">
          <el-input
            v-model="passageForm.source"
            maxlength="300"
            placeholder="例如：改编自《伊索寓言》公版故事 The Lion and the Mouse（Aesop's Fables，公版）"
          />
        </el-form-item>
        <el-form-item label="英文正文" required>
          <el-input
            v-model="passageForm.content"
            type="textarea"
            :rows="8"
            placeholder="输入英文正文；完形填空用 [[1]]、[[2]] 表示空位，数量需与题目数量一致"
          />
          <div class="form-tip">完形填空空位写法：[[1]]、[[2]]、[[3]]……；阅读理解直接填写正文。</div>
        </el-form-item>
        <el-form-item label="全文翻译">
          <el-input
            v-model="passageForm.translation"
            type="textarea"
            :rows="4"
            placeholder="填写中文全文翻译，小程序底部“全文翻译”按钮会展示"
          />
        </el-form-item>
        <div class="form-row">
          <el-form-item label="启用状态">
            <el-switch v-model="passageForm.status" active-text="启用" inactive-text="下架" />
          </el-form-item>
          <el-form-item label="排序">
            <el-input-number v-model="passageForm.sort" :min="0" :max="99999" controls-position="right" />
          </el-form-item>
        </div>
      </el-form>

      <div class="questions-head">
        <span class="questions-title">题目（{{ passageForm.questions.length }} 道）</span>
        <el-button type="primary" plain size="small" @click="addQuestion">添加题目</el-button>
      </div>
      <div class="questions-list">
        <div v-for="(q, qi) in passageForm.questions" :key="qi" class="question-card">
          <div class="question-head">
            <span class="question-seq">第 {{ qi + 1 }} 题</span>
            <el-button link type="danger" :disabled="passageForm.questions.length <= 1" @click="removeQuestion(qi)">
              删除
            </el-button>
          </div>
          <el-form label-width="72px" size="small">
            <el-form-item label="题目">
              <el-input v-model="q.prompt" maxlength="500" placeholder="题目/题干" />
            </el-form-item>
            <div class="options-row">
              <el-form-item v-for="(opt, oi) in q.options" :key="oi" :label="`选项${'ABCD'[oi]}`">
                <el-input v-model="q.options[oi]" maxlength="300" />
              </el-form-item>
            </div>
            <div class="answer-row">
              <el-form-item label="正确答案">
                <el-select v-model="q.answer" style="width: 90px">
                  <el-option label="A" value="A" />
                  <el-option label="B" value="B" />
                  <el-option label="C" value="C" />
                  <el-option label="D" value="D" />
                </el-select>
              </el-form-item>
              <el-form-item label="解析" class="grow">
                <el-input v-model="q.explanation" maxlength="2000" placeholder="可选，查看答案时展示" />
              </el-form-item>
            </div>
          </el-form>
        </div>
      </div>

      <template #footer>
        <el-button @click="passageDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingPassage" @click="submitPassage">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="importDialog"
      title="批量导入文章"
      width="720px"
      :close-on-click-modal="false"
    >
      <div class="import-tip">
        支持一次导入多篇文章（最多 200 篇）。JSON 格式为文章数组，或 <code>{ "passages": [...] }</code>；
        每篇文章字段：title、level（A1-C2）、questionType（cloze/reading）、source、content、translation、status、sort、questions。
        完形填空的 content 使用 [[1]]、[[2]] 等空位；同标题、同难度、同题型的文章会自动跳过。
      </div>
      <div class="import-toolbar">
        <input type="file" accept=".json,application/json" @change="onImportFileChange" />
        <el-button size="small" @click="downloadImportTemplate">下载 JSON 模板</el-button>
      </div>
      <el-input
        v-model="importText"
        type="textarea"
        :rows="16"
        placeholder="粘贴 JSON 内容，或在上方选择 JSON 文件"
      />
      <template #footer>
        <el-button @click="importDialog = false">取消</el-button>
        <el-button type="primary" :loading="importing" @click="submitImport">开始导入</el-button>
      </template>
    </el-dialog>

    <el-dialog
      v-model="vocabDialog"
      :title="vocabEditing ? '编辑词汇' : '新增词汇'"
      width="560px"
      :close-on-click-modal="false"
    >
      <el-form label-width="90px">
        <el-form-item label="单词" required>
          <el-input v-model="vocabForm.word" :disabled="vocabEditing" maxlength="64" placeholder="小写英文单词或短语" />
        </el-form-item>
        <el-form-item label="难度" required>
          <el-select v-model="vocabForm.level" style="width: 140px">
            <el-option v-for="item in LEVEL_OPTIONS" :key="item.value" :label="item.label" :value="item.value" />
          </el-select>
        </el-form-item>
        <el-form-item label="词性">
          <el-input v-model="vocabForm.pos" maxlength="30" placeholder="例如 noun / verb / adj." />
        </el-form-item>
        <el-form-item label="英文释义">
          <el-input
            v-model="vocabForm.definition"
            type="textarea"
            :rows="4"
            maxlength="5000"
            placeholder="填写英文解释，小程序点击高亮词时展示"
          />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="vocabDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingVocab" @click="submitVocab">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.english-page {
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  min-height: calc(100vh - 60px);
  box-sizing: border-box;
  background: #f7f8fa;
}
.main-card :deep(.el-card__body) {
  padding-top: 8px;
}
.filter {
  margin-bottom: 4px;
}
.subtitle {
  margin-top: 2px;
  max-width: 360px;
  color: #909399;
  font-size: 12px;
}
.ellipsis {
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.muted-text {
  color: #c0c4cc;
}
.pagination {
  margin-top: 16px;
  justify-content: flex-end;
}
.vocab-notice {
  margin-bottom: 14px;
  padding: 10px 14px;
  border-radius: 8px;
  background: #f2f8ff;
  border: 1px solid #d9ecff;
  color: #4d7aa8;
  font-size: 13px;
  line-height: 1.6;
}
.form-row {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
}
.grow {
  flex: 1;
  min-width: 220px;
}
.form-tip {
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
  line-height: 1.5;
}
.import-tip {
  margin-bottom: 12px;
  padding: 10px 14px;
  border-radius: 8px;
  background: #f6f8fb;
  border: 1px solid #e6ecf5;
  color: #5b6b7f;
  font-size: 13px;
  line-height: 1.7;
}
.import-toolbar {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.questions-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  margin: 8px 0 10px;
}
.questions-title {
  font-size: 15px;
  font-weight: 600;
  color: #303133;
}
.questions-list {
  max-height: 46vh;
  overflow-y: auto;
  padding-right: 4px;
}
.question-card {
  margin-bottom: 14px;
  padding: 12px 14px 4px;
  border: 1px solid #ebeef5;
  border-radius: 10px;
  background: #fafbfc;
}
.question-head {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 8px;
}
.question-seq {
  font-size: 13px;
  font-weight: 600;
  color: #409eff;
}
.options-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 12px;
}
.answer-row {
  display: flex;
  gap: 12px;
}
</style>
