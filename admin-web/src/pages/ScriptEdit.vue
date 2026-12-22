<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { computed, onMounted, reactive, ref } from 'vue'
import { useRoute, useRouter } from 'vue-router'

import {
  deleteScript,
  getScript,
  offlineScript,
  publishScript,
  saveScript,
  uploadScriptCover,
} from '@/api/admin'
import type { ScriptDetail } from '@/api/types'
import ClueImageEditor from '@/components/ClueImageEditor.vue'
import {
  scriptClueTypeText,
  scriptDifficultyText,
  scriptGameModeText,
  scriptQuestionTypeText,
  scriptStatusTagType,
  scriptStatusText,
  showPublishError,
} from '@/utils/script'

interface RoleActForm {
  actNo: number
  content: string
}

interface RoleForm {
  key: string
  name: string
  emoji: string
  avatarUrl: string
  publicProfile: string
  isAnswer: boolean
  actContents: RoleActForm[]
}

interface ActForm {
  actNo: number
  title: string
  publicContent: string
  hostTips: string
}

type ClueType = 'public' | 'searchable' | 'private'

interface ClueForm {
  actNo: number
  clueType: ClueType
  characterKey: string
  title: string
  content: string
  imageUrls: string[]
  searchTarget: string
  searchLimit: number
}

interface TaskForm {
  actNo: number
  characterKey: string
  title: string
  description: string
}

interface VoteForm {
  actNo: number
  title: string
  description: string
  allowAbstain: boolean
  isCulpritVote: boolean
}

interface SoloClueForm {
  title: string
  content: string
  imageUrls: string[]
}

interface SoloOptionForm {
  key: string
  text: string
}

type QuestionType = 'single' | 'multiple' | 'judge'

interface SoloQuestionForm {
  questionType: QuestionType
  prompt: string
  options: SoloOptionForm[]
  answerSingle: string
  answerMultiple: string[]
  answerJudge: string
  explanation: string
  score: number
}

const route = useRoute()
const router = useRouter()
const scriptId = computed(() => String(route.params.id || ''))
const isMulti = computed(() => meta.gameMode === 'multi')

const loading = ref(false)
const saving = ref(false)
const coverUploading = ref(false)
const activeTab = ref('basic')

const meta = reactive({
  id: '',
  gameMode: 'multi',
  status: 'draft',
  publishedAt: '',
  createdAt: '',
  updatedAt: '',
})

const basic = reactive({
  title: '',
  subtitle: '',
  coverUrl: '',
  author: '',
  difficulty: 'medium',
  durationMinutes: 180,
  minPlayers: 4,
  maxPlayers: 4,
  tags: [] as string[],
  summary: '',
  background: '',
  notice: '',
  searchPointsPerAct: 1,
  truthContent: '',
  hostGuide: '',
  sortOrder: 0,
})

const roles = ref<RoleForm[]>([])
const acts = ref<ActForm[]>([])
const clues = ref<ClueForm[]>([])
const tasks = ref<TaskForm[]>([])
const votes = ref<VoteForm[]>([])
const endings = reactive({
  correct: { title: '', content: '' },
  wrong: { title: '', content: '' },
})
const soloClues = ref<SoloClueForm[]>([])
const soloQuestions = ref<SoloQuestionForm[]>([])

let tempKeySeed = 1
const OPTION_KEYS = ['A', 'B', 'C', 'D', 'E', 'F', 'G', 'H']

const answerRoleKey = computed<string>({
  get() {
    return roles.value.find((role) => role.isAnswer)?.key || ''
  },
  set(key: string) {
    roles.value.forEach((role) => {
      role.isAnswer = role.key === key
    })
  },
})

const difficultyOptions = [
  { label: '简单', value: 'easy' },
  { label: '中等', value: 'medium' },
  { label: '困难', value: 'hard' },
]

const clueTypeOptions = [
  { label: '公共线索', value: 'public' },
  { label: '可搜证线索', value: 'searchable' },
  { label: '角色私密线索', value: 'private' },
]

const questionTypeOptions = [
  { label: '单选', value: 'single' },
  { label: '多选', value: 'multiple' },
  { label: '判断', value: 'judge' },
]

function resetContent() {
  roles.value = []
  acts.value = []
  clues.value = []
  tasks.value = []
  votes.value = []
  endings.correct = { title: '', content: '' }
  endings.wrong = { title: '', content: '' }
  soloClues.value = []
  soloQuestions.value = []
}

function applyDetail(data: ScriptDetail) {
  meta.id = data.id
  meta.gameMode = data.gameMode || 'multi'
  meta.status = data.status || 'draft'
  meta.publishedAt = data.publishedAt || ''
  meta.createdAt = data.createdAt || ''
  meta.updatedAt = data.updatedAt || ''
  Object.assign(basic, {
    title: data.title || '',
    subtitle: data.subtitle || '',
    coverUrl: data.coverUrl || '',
    author: data.author || '',
    difficulty: data.difficulty || 'medium',
    durationMinutes: data.durationMinutes || 180,
    minPlayers: data.minPlayers || 1,
    maxPlayers: data.maxPlayers || 1,
    tags: [...(data.tags || [])],
    summary: data.summary || '',
    background: data.background || '',
    notice: data.notice || '',
    searchPointsPerAct: data.searchPointsPerAct ?? 1,
    truthContent: data.truthContent || '',
    hostGuide: data.hostGuide || '',
    sortOrder: data.sortOrder || 0,
  })
  roles.value = (data.roles || []).map((role) => ({
    key: role.key || String(role.id || ''),
    name: role.name || '',
    emoji: role.emoji || '',
    avatarUrl: role.avatarUrl || '',
    publicProfile: role.publicProfile || '',
    isAnswer: Boolean(role.isAnswer),
    actContents: (role.actContents || []).map((item) => ({
      actNo: Number(item.actNo),
      content: item.content || '',
    })),
  }))
  acts.value = (data.acts || [])
    .map((act) => ({
      actNo: Number(act.actNo),
      title: act.title || '',
      publicContent: act.publicContent || '',
      hostTips: act.hostTips || '',
    }))
    .sort((a, b) => a.actNo - b.actNo)
  clues.value = (data.clues || []).map((clue) => ({
    actNo: Number(clue.actNo),
    clueType: (clue.clueType || 'public') as ClueType,
    characterKey: clue.characterKey || (clue.characterId ? String(clue.characterId) : ''),
    title: clue.title || '',
    content: clue.content || '',
    imageUrls: Array.isArray(clue.imageUrls) ? clue.imageUrls.slice(0, 3) : [],
    searchTarget: clue.searchTarget || '',
    searchLimit: clue.searchLimit || 1,
  }))
  tasks.value = (data.tasks || []).map((task) => ({
    actNo: Number(task.actNo),
    characterKey: task.characterKey || (task.characterId ? String(task.characterId) : ''),
    title: task.title || '',
    description: task.description || '',
  }))
  votes.value = (data.votes || []).map((vote) => ({
    actNo: Number(vote.actNo),
    title: vote.title || '',
    description: vote.description || '',
    allowAbstain: Boolean(vote.allowAbstain),
    isCulpritVote: Boolean(vote.isCulpritVote),
  }))
  const endingsList = data.endings || []
  const correct = endingsList.find((item) => item.endingType === 'correct')
  const wrong = endingsList.find((item) => item.endingType === 'wrong')
  endings.correct = { title: correct?.title || '', content: correct?.content || '' }
  endings.wrong = { title: wrong?.title || '', content: wrong?.content || '' }
  soloClues.value = (data.soloClues || []).map((clue) => ({
    title: clue.title || '',
    content: clue.content || '',
    imageUrls: Array.isArray(clue.imageUrls) ? clue.imageUrls.slice(0, 3) : [],
  }))
  soloQuestions.value = (data.soloQuestions || []).map((question) => {
    const type = (question.questionType || 'single') as QuestionType
    const options = (question.options || []).map((option) => ({
      key: option.key,
      text: option.text || '',
    }))
    const answer = question.correctAnswer
    return {
      questionType: type,
      prompt: question.prompt || '',
      options: type === 'judge' ? [] : options,
      answerSingle: type === 'single' && typeof answer === 'string' ? answer : '',
      answerMultiple: type === 'multiple' && Array.isArray(answer) ? [...answer] : [],
      answerJudge:
        type === 'judge' && typeof answer === 'string' && ['true', 'false'].includes(answer)
          ? answer
          : '',
      explanation: question.explanation || '',
      score: question.score || 20,
    }
  })
}

async function load() {
  loading.value = true
  try {
    const data = await getScript(scriptId.value)
    applyDetail(data)
  } catch {
    router.replace('/scripts')
  } finally {
    loading.value = false
  }
}

function moveItem<T>(list: T[], index: number, delta: number) {
  const target = index + delta
  if (target < 0 || target >= list.length) return
  const [item] = list.splice(index, 1)
  list.splice(target, 0, item)
}

/* ---------- 角色 ---------- */
function addRole() {
  if (roles.value.length >= 12) {
    ElMessage.warning('最多配置12个角色')
    return
  }
  roles.value.push({
    key: `new-${Date.now()}-${tempKeySeed++}`,
    name: '',
    emoji: '🎭',
    avatarUrl: '',
    publicProfile: '',
    isAnswer: roles.value.length === 0,
    actContents: [],
  })
}

async function removeRole(index: number) {
  const role = roles.value[index]
  if (!role) return
  try {
    await ElMessageBox.confirm(
      `删除角色「${role.name || `角色${index + 1}`}」将同时删除其私密线索和任务，确认？`,
      '删除角色',
      { type: 'warning' },
    )
  } catch {
    return
  }
  roles.value.splice(index, 1)
  clues.value = clues.value.filter(
    (clue) => !(clue.clueType === 'private' && clue.characterKey === role.key),
  )
  tasks.value = tasks.value.filter((task) => task.characterKey !== role.key)
}

function getRoleContent(role: RoleForm, actNo: number): string {
  return role.actContents.find((item) => item.actNo === actNo)?.content || ''
}

function setRoleContent(role: RoleForm, actNo: number, value: string) {
  const item = role.actContents.find((row) => row.actNo === actNo)
  if (item) item.content = value
  else role.actContents.push({ actNo, content: value })
}

/* ---------- 分幕 ---------- */
function applyActMap(map: Record<number, number>) {
  roles.value.forEach((role) => {
    role.actContents.forEach((item) => {
      if (map[item.actNo] !== undefined) item.actNo = map[item.actNo]
    })
  })
  clues.value.forEach((item) => {
    if (map[item.actNo] !== undefined) item.actNo = map[item.actNo]
  })
  tasks.value.forEach((item) => {
    if (map[item.actNo] !== undefined) item.actNo = map[item.actNo]
  })
  votes.value.forEach((item) => {
    if (map[item.actNo] !== undefined) item.actNo = map[item.actNo]
  })
}

function setActsOrdered(next: ActForm[]) {
  const map: Record<number, number> = {}
  next.forEach((act, index) => {
    map[act.actNo] = index + 1
  })
  applyActMap(map)
  next.forEach((act, index) => {
    act.actNo = index + 1
  })
  acts.value = next
}

function addAct() {
  if (acts.value.length >= 20) {
    ElMessage.warning('最多配置20幕')
    return
  }
  const maxNo = acts.value.reduce((max, act) => Math.max(max, act.actNo), 0)
  if (maxNo >= 20) {
    ElMessage.warning('幕序号不能超过20')
    return
  }
  acts.value.push({
    actNo: maxNo + 1,
    title: '',
    publicContent: '',
    hostTips: '',
  })
}

function moveAct(index: number, delta: number) {
  const target = index + delta
  if (target < 0 || target >= acts.value.length) return
  const next = [...acts.value]
  const [item] = next.splice(index, 1)
  next.splice(target, 0, item)
  setActsOrdered(next)
}

async function removeAct(index: number) {
  const act = acts.value[index]
  if (!act) return
  try {
    await ElMessageBox.confirm(
      `删除第${act.actNo}幕将同时删除关联的线索、任务、投票及角色本内容，确认？`,
      '删除分幕',
      { type: 'warning' },
    )
  } catch {
    return
  }
  const oldNo = act.actNo
  roles.value.forEach((role) => {
    role.actContents = role.actContents.filter((item) => item.actNo !== oldNo)
  })
  clues.value = clues.value.filter((item) => item.actNo !== oldNo)
  tasks.value = tasks.value.filter((item) => item.actNo !== oldNo)
  votes.value = votes.value.filter((item) => item.actNo !== oldNo)
  setActsOrdered(acts.value.filter((_, idx) => idx !== index))
}

function actLabel(actNo: number) {
  return `第${actNo}幕`
}

/* ---------- 线索 / 任务 / 投票 ---------- */
function addClue() {
  if (!acts.value.length) {
    ElMessage.warning('请先在“分幕剧情”中添加分幕')
    return
  }
  clues.value.push({
    actNo: acts.value[0].actNo,
    clueType: 'public',
    characterKey: '',
    title: '',
    content: '',
    imageUrls: [],
    searchTarget: '',
    searchLimit: 1,
  })
}

function handleClueTypeChange(clue: ClueForm) {
  if (clue.clueType !== 'private') clue.characterKey = ''
  if (clue.clueType !== 'searchable') {
    clue.searchTarget = ''
    clue.searchLimit = 1
  }
}

function addTask() {
  if (!acts.value.length) {
    ElMessage.warning('请先在“分幕剧情”中添加分幕')
    return
  }
  if (!roles.value.length) {
    ElMessage.warning('请先在“角色”中添加角色')
    return
  }
  tasks.value.push({
    actNo: acts.value[0].actNo,
    characterKey: roles.value[0].key,
    title: '',
    description: '',
  })
}

function addVote() {
  if (!acts.value.length) {
    ElMessage.warning('请先在“分幕剧情”中添加分幕')
    return
  }
  votes.value.push({
    actNo: acts.value[acts.value.length - 1].actNo,
    title: '',
    description: '',
    allowAbstain: true,
    isCulpritVote: false,
  })
}

/* ---------- 单人推理 ---------- */
function addSoloClue() {
  soloClues.value.push({ title: '', content: '', imageUrls: [] })
}

function addSoloQuestion() {
  soloQuestions.value.push({
    questionType: 'single',
    prompt: '',
    options: [
      { key: 'A', text: '' },
      { key: 'B', text: '' },
    ],
    answerSingle: '',
    answerMultiple: [],
    answerJudge: '',
    explanation: '',
    score: 20,
  })
}

function handleQuestionTypeChange(question: SoloQuestionForm) {
  if (question.questionType === 'judge') {
    question.options = []
    question.answerSingle = ''
    question.answerMultiple = []
    if (!['true', 'false'].includes(question.answerJudge)) question.answerJudge = 'true'
    return
  }
  if (!question.options.length) {
    question.options = [
      { key: 'A', text: '' },
      { key: 'B', text: '' },
    ]
  }
  if (question.questionType === 'single') {
    question.answerMultiple = []
    question.answerJudge = ''
    if (typeof question.answerSingle !== 'string') question.answerSingle = ''
  } else {
    question.answerSingle = ''
    question.answerJudge = ''
  }
}

function addOption(question: SoloQuestionForm) {
  if (question.options.length >= 8) {
    ElMessage.warning('最多配置8个选项')
    return
  }
  const used = new Set(question.options.map((option) => option.key))
  const key = OPTION_KEYS.find((item) => !used.has(item)) || String(question.options.length + 1)
  question.options.push({ key, text: '' })
}

function removeOption(question: SoloQuestionForm, index: number) {
  if (question.options.length <= 2) {
    ElMessage.warning('至少保留2个选项')
    return
  }
  const [removed] = question.options.splice(index, 1)
  if (!removed) return
  if (question.answerSingle === removed.key) question.answerSingle = ''
  question.answerMultiple = question.answerMultiple.filter((key) => key !== removed.key)
}

/* ---------- 保存 ---------- */
function beforeCoverUpload(file: File) {
  const allowed = ['image/jpeg', 'image/png', 'image/webp']
  if (!allowed.includes(file.type)) {
    ElMessage.error('剧本封面仅支持 JPG/PNG/WebP')
    return false
  }
  if (file.size > 5 * 1024 * 1024) {
    ElMessage.error('剧本封面不能超过 5MB')
    return false
  }
  return true
}

async function handleCoverUpload(options: any) {
  coverUploading.value = true
  try {
    const result = await uploadScriptCover(options.file as File)
    basic.coverUrl = result.url
    options.onSuccess?.(result)
    ElMessage.success('封面已上传')
  } catch (error) {
    options.onError?.(error)
  } finally {
    coverUploading.value = false
  }
}

function validateBasic(): boolean {
  if (!basic.title.trim()) {
    ElMessage.warning('请填写剧本名称')
    return false
  }
  const cleanedTags = Array.from(
    new Set(basic.tags.map((tag) => String(tag).trim()).filter(Boolean)),
  )
  if (cleanedTags.length > 5) {
    ElMessage.warning('标签最多5个')
    return false
  }
  if (cleanedTags.some((tag) => tag.length > 12)) {
    ElMessage.warning('单个标签不能超过12个字符')
    return false
  }
  basic.tags = cleanedTags
  if (isMulti.value && basic.minPlayers > basic.maxPlayers) {
    ElMessage.warning('最少人数不能大于最多人数')
    return false
  }
  return true
}

function buildPayload(): Record<string, unknown> {
  const multi = isMulti.value
  return {
    title: basic.title.trim(),
    subtitle: basic.subtitle.trim() || null,
    coverUrl: basic.coverUrl || null,
    author: basic.author.trim() || null,
    difficulty: basic.difficulty,
    durationMinutes: basic.durationMinutes,
    minPlayers: multi ? basic.minPlayers : 1,
    maxPlayers: multi ? basic.maxPlayers : 1,
    tags: basic.tags,
    summary: basic.summary.trim(),
    background: basic.background || null,
    notice: basic.notice || null,
    searchPointsPerAct: multi ? basic.searchPointsPerAct : 1,
    truthContent: basic.truthContent || null,
    hostGuide: multi ? basic.hostGuide || null : null,
    sortOrder: basic.sortOrder,
    roles: multi
      ? roles.value.map((role, index) => ({
          key: role.key,
          name: role.name.trim(),
          emoji: role.emoji.trim() || null,
          avatarUrl: role.avatarUrl.trim() || null,
          publicProfile: role.publicProfile.trim(),
          isAnswer: role.isAnswer,
          sortOrder: (index + 1) * 10,
          actContents: role.actContents
            .filter((item) => item.content.trim() !== '')
            .sort((a, b) => a.actNo - b.actNo)
            .map((item) => ({ actNo: item.actNo, content: item.content })),
        }))
      : [],
    acts: multi
      ? acts.value.map((act) => ({
          actNo: act.actNo,
          title: act.title.trim(),
          publicContent: act.publicContent,
          hostTips: act.hostTips.trim() || null,
        }))
      : [],
    clues: multi
      ? clues.value.map((clue, index) => ({
          actNo: clue.actNo,
          clueType: clue.clueType,
          characterKey: clue.clueType === 'private' ? clue.characterKey || null : null,
          title: clue.title.trim(),
          content: clue.content,
          imageUrls: clue.imageUrls.map((url) => url.trim()).filter(Boolean).slice(0, 3),
          searchTarget:
            clue.clueType === 'searchable' ? clue.searchTarget.trim() || null : null,
          searchLimit: clue.clueType === 'searchable' ? clue.searchLimit : 1,
          sortOrder: (index + 1) * 10,
        }))
      : [],
    tasks: multi
      ? tasks.value.map((task, index) => ({
          actNo: task.actNo,
          characterKey: task.characterKey,
          title: task.title.trim(),
          description: task.description.trim() || null,
          sortOrder: (index + 1) * 10,
        }))
      : [],
    votes: multi
      ? votes.value.map((vote, index) => ({
          actNo: vote.actNo,
          title: vote.title.trim(),
          description: vote.description.trim() || null,
          allowAbstain: vote.allowAbstain,
          isCulpritVote: vote.isCulpritVote,
          sortOrder: (index + 1) * 10,
        }))
      : [],
    endings: multi
      ? [
          {
            endingType: 'correct',
            title: endings.correct.title.trim(),
            content: endings.correct.content,
          },
          {
            endingType: 'wrong',
            title: endings.wrong.title.trim(),
            content: endings.wrong.content,
          },
        ]
      : [],
    soloClues: multi
      ? []
      : soloClues.value.map((clue, index) => ({
          title: clue.title.trim(),
          content: clue.content,
          imageUrls: clue.imageUrls.map((url) => url.trim()).filter(Boolean).slice(0, 3),
          sortOrder: (index + 1) * 10,
        })),
    soloQuestions: multi
      ? []
      : soloQuestions.value.map((question, index) => {
          let correctAnswer: string | string[]
          if (question.questionType === 'single') correctAnswer = question.answerSingle
          else if (question.questionType === 'multiple') correctAnswer = [...question.answerMultiple]
          else correctAnswer = question.answerJudge || 'true'
          return {
            questionType: question.questionType,
            prompt: question.prompt,
            options:
              question.questionType === 'judge'
                ? []
                : question.options.map((option) => ({
                    key: option.key,
                    text: option.text.trim(),
                  })),
            correctAnswer,
            explanation: question.explanation,
            score: question.score,
            sortOrder: (index + 1) * 10,
          }
        }),
  }
}

async function handleSave() {
  if (!validateBasic()) return
  saving.value = true
  try {
    const updated = await saveScript(scriptId.value, buildPayload())
    applyDetail(updated)
    ElMessage.success('已保存')
  } catch {
    // 错误提示由 http 拦截器展示
  } finally {
    saving.value = false
  }
}

async function handlePublish() {
  if (!validateBasic()) return
  saving.value = true
  try {
    try {
      const updated = await saveScript(scriptId.value, buildPayload())
      applyDetail(updated)
    } catch {
      return
    }
    try {
      const published = await publishScript(scriptId.value)
      applyDetail(published)
      ElMessage.success('剧本已发布')
    } catch (error) {
      showPublishError(error)
    }
  } finally {
    saving.value = false
  }
}

async function handleOffline() {
  try {
    await ElMessageBox.confirm('确认下架当前剧本？已创建的房间不受影响。', '下架剧本')
  } catch {
    return
  }
  await offlineScript(scriptId.value)
  ElMessage.success('已下架')
  await load()
}

async function handleDelete() {
  try {
    await ElMessageBox.confirm('确认删除当前草稿？删除后不可恢复。', '删除剧本', {
      type: 'warning',
    })
  } catch {
    return
  }
  await deleteScript(scriptId.value)
  ElMessage.success('已删除')
  router.push('/scripts')
}

onMounted(() => {
  if (!scriptId.value) {
    router.replace('/scripts')
    return
  }
  load()
})
</script>

<template>
  <div v-loading="loading" class="script-edit">
    <div class="header-sticky">
      <el-card shadow="never" class="header-card">
        <div class="header-row">
        <div class="header-left">
          <el-button link @click="router.push('/scripts')">← 返回列表</el-button>
          <span class="page-title">{{ basic.title || '未命名剧本' }}</span>
          <el-tag :type="meta.gameMode === 'solo' ? 'warning' : 'primary'">
            {{ scriptGameModeText[meta.gameMode] || meta.gameMode }}
          </el-tag>
          <el-tag :type="scriptStatusTagType(meta.status)">
            {{ scriptStatusText[meta.status] || meta.status }}
          </el-tag>
          <span v-if="basic.coverUrl" class="header-cover">
            <el-image :src="basic.coverUrl" fit="cover" :preview-src-list="[basic.coverUrl]" preview-teleported />
          </span>
        </div>
        <div class="header-actions">
          <el-button @click="router.push('/scripts')">返回</el-button>
          <el-button type="primary" :loading="saving" @click="handleSave">保存</el-button>
          <el-button
            v-if="meta.status !== 'published'"
            type="success"
            :loading="saving"
            @click="handlePublish"
          >
            保存并发布
          </el-button>
          <el-button v-if="meta.status === 'published'" type="warning" @click="handleOffline">
            下架
          </el-button>
            <el-button v-if="meta.status === 'draft'" type="danger" plain @click="handleDelete">
              删除草稿
            </el-button>
          </div>
        </div>
      </el-card>
    </div>

    <el-card shadow="never" class="content-card">
      <el-tabs v-model="activeTab">
        <el-tab-pane label="基础信息" name="basic">
          <el-form label-width="116px" class="edit-form">
            <el-form-item label="剧本封面">
              <div class="cover-upload">
                <div class="cover-preview-wrap">
                  <el-image
                    v-if="basic.coverUrl"
                    :src="basic.coverUrl"
                    fit="cover"
                    class="cover-preview"
                    :preview-src-list="[basic.coverUrl]"
                    preview-teleported
                  />
                  <div v-else class="cover-empty">暂无封面</div>
                </div>
                <div class="cover-actions">
                  <el-upload
                    :show-file-list="false"
                    :before-upload="beforeCoverUpload"
                    :http-request="handleCoverUpload"
                    accept="image/jpeg,image/png,image/webp"
                  >
                    <el-button :loading="coverUploading">
                      {{ basic.coverUrl ? '重新上传封面' : '上传封面' }}
                    </el-button>
                  </el-upload>
                  <div class="tip">16:9，JPG/PNG/WebP，不超过 5MB，服务端裁剪为 1280×720</div>
                </div>
              </div>
            </el-form-item>

            <el-row :gutter="18">
              <el-col :span="12">
                <el-form-item label="剧本名称" required>
                  <el-input v-model="basic.title" maxlength="100" show-word-limit placeholder="请输入剧本名称" />
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="副标题">
                  <el-input v-model="basic.subtitle" maxlength="200" placeholder="一句话简介（不剧透）" />
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="作者">
                  <el-input v-model="basic.author" maxlength="100" placeholder="可选" />
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="难度">
                  <el-select v-model="basic.difficulty" style="width: 100%">
                    <el-option
                      v-for="item in difficultyOptions"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="预计时长">
                  <el-input-number v-model="basic.durationMinutes" :min="5" :max="600" style="width: 160px" />
                  <span class="unit">分钟</span>
                </el-form-item>
              </el-col>
              <el-col v-if="isMulti" :span="12">
                <el-form-item label="人数范围">
                  <div class="range-input">
                    <el-input-number v-model="basic.minPlayers" :min="1" :max="12" controls-position="right" />
                    <span class="range-sep">至</span>
                    <el-input-number v-model="basic.maxPlayers" :min="1" :max="12" controls-position="right" />
                  </div>
                </el-form-item>
              </el-col>
              <el-col v-if="isMulti" :span="12">
                <el-form-item label="每幕搜证次数">
                  <el-input-number v-model="basic.searchPointsPerAct" :min="0" :max="5" style="width: 160px" />
                </el-form-item>
              </el-col>
              <el-col v-if="!isMulti" :span="12">
                <el-form-item label="剧本类型">
                  <span class="muted">单人推理（固定 1 人）</span>
                </el-form-item>
              </el-col>
              <el-col :span="12">
                <el-form-item label="排序权重">
                  <el-input-number v-model="basic.sortOrder" :min="-9999" :max="9999" style="width: 160px" />
                </el-form-item>
              </el-col>
              <el-col :span="24">
                <el-form-item label="标签">
                  <el-select
                    v-model="basic.tags"
                    multiple
                    filterable
                    allow-create
                    default-first-option
                    :reserve-keyword="false"
                    placeholder="输入标签后回车添加（最多5个，每个不超过12字）"
                    style="width: 100%"
                  />
                </el-form-item>
              </el-col>
              <el-col :span="24">
                <el-form-item label="简介">
                  <el-input
                    v-model="basic.summary"
                    type="textarea"
                    :rows="2"
                    maxlength="500"
                    show-word-limit
                    placeholder="列表和详情页展示，不得剧透"
                  />
                </el-form-item>
              </el-col>
              <el-col :span="24">
                <el-form-item :label="isMulti ? '故事背景' : '案情背景'">
                  <el-input
                    v-model="basic.background"
                    type="textarea"
                    :rows="5"
                    placeholder="不得剧透真相"
                  />
                </el-form-item>
              </el-col>
              <el-col :span="24">
                <el-form-item label="玩家须知">
                  <el-input v-model="basic.notice" type="textarea" :rows="3" placeholder="规则、时长、准备事项等" />
                </el-form-item>
              </el-col>
              <el-col v-if="isMulti" :span="24">
                <el-form-item label="主持提示">
                  <el-input
                    v-model="basic.hostGuide"
                    type="textarea"
                    :rows="3"
                    placeholder="仅房主可见的开局/控场说明"
                  />
                </el-form-item>
              </el-col>
            </el-row>
          </el-form>
        </el-tab-pane>

        <template v-if="isMulti">
          <el-tab-pane label="角色" name="roles">
            <div class="tab-toolbar">
              <el-button type="primary" @click="addRole">新增角色</el-button>
              <span class="hint">角色数量 2～12 个，必须且只能标记 1 个答案角色；公开简介不得剧透。</span>
            </div>
            <el-empty v-if="!roles.length" description="暂无角色，请点击新增角色" />
            <div v-for="(role, index) in roles" :key="role.key" class="item-card">
              <div class="item-head">
                <div class="item-title">
                  角色 {{ index + 1 }}
                  <el-tag v-if="role.isAnswer" type="danger" size="small">答案角色</el-tag>
                </div>
                <div class="item-actions">
                  <el-button size="small" :disabled="index === 0" @click="moveItem(roles, index, -1)">上移</el-button>
                  <el-button
                    size="small"
                    :disabled="index === roles.length - 1"
                    @click="moveItem(roles, index, 1)"
                  >
                    下移
                  </el-button>
                  <el-button size="small" type="danger" plain @click="removeRole(index)">删除</el-button>
                </div>
              </div>
              <el-form label-width="92px" class="compact-form">
                <el-row :gutter="16">
                  <el-col :span="8">
                    <el-form-item label="角色名称" required>
                      <el-input v-model="role.name" maxlength="50" placeholder="角色名" />
                    </el-form-item>
                  </el-col>
                  <el-col :span="8">
                    <el-form-item label="图标">
                      <el-input v-model="role.emoji" maxlength="20" placeholder="如 🎭" />
                    </el-form-item>
                  </el-col>
                  <el-col :span="8">
                    <el-form-item label="答案角色">
                      <el-radio-group v-model="answerRoleKey">
                        <el-radio :value="role.key">设为答案角色</el-radio>
                      </el-radio-group>
                    </el-form-item>
                  </el-col>
                  <el-col :span="24">
                    <el-form-item label="头像 URL">
                      <el-input v-model="role.avatarUrl" maxlength="500" placeholder="可选，1:1 图片地址" />
                    </el-form-item>
                  </el-col>
                  <el-col :span="24">
                    <el-form-item label="公开简介" required>
                      <el-input
                        v-model="role.publicProfile"
                        type="textarea"
                        :rows="2"
                        maxlength="500"
                        show-word-limit
                        placeholder="所有玩家可见，不得包含秘密和凶手信息"
                      />
                    </el-form-item>
                  </el-col>
                </el-row>
              </el-form>
            </div>
          </el-tab-pane>

          <el-tab-pane label="分幕剧情" name="acts">
            <div class="tab-toolbar">
              <el-button type="primary" @click="addAct">新增分幕</el-button>
              <span class="hint">至少 1 幕；幕序号按顺序自动连续编号，删改分幕会同步调整线索、任务、投票的所属幕。</span>
            </div>
            <el-empty v-if="!acts.length" description="暂无分幕，请点击新增分幕" />
            <div v-for="(act, index) in acts" :key="`${act.actNo}-${index}`" class="item-card">
              <div class="item-head">
                <div class="item-title">第 {{ act.actNo }} 幕</div>
                <div class="item-actions">
                  <el-button size="small" :disabled="index === 0" @click="moveAct(index, -1)">上移</el-button>
                  <el-button
                    size="small"
                    :disabled="index === acts.length - 1"
                    @click="moveAct(index, 1)"
                  >
                    下移
                  </el-button>
                  <el-button size="small" type="danger" plain @click="removeAct(index)">删除</el-button>
                </div>
              </div>
              <el-form label-width="92px" class="compact-form">
                <el-form-item label="幕标题" required>
                  <el-input v-model="act.title" maxlength="100" placeholder="如：第一幕 停摆的钟" />
                </el-form-item>
                <el-form-item label="公共剧情" required>
                  <el-input v-model="act.publicContent" type="textarea" :rows="4" placeholder="进入该幕后所有玩家可见" />
                </el-form-item>
                <el-form-item label="主持提示">
                  <el-input v-model="act.hostTips" type="textarea" :rows="2" placeholder="仅房主可见" />
                </el-form-item>
                <el-form-item label="角色本内容">
                  <div v-if="!roles.length" class="muted">请先在“角色”页添加角色</div>
                  <div v-else class="role-content-list">
                    <div v-for="role in roles" :key="role.key" class="role-content-item">
                      <div class="role-content-label">
                        {{ role.emoji || '🎭' }} {{ role.name || '未命名角色' }}
                      </div>
                      <el-input
                        type="textarea"
                        :rows="3"
                        :model-value="getRoleContent(role, act.actNo)"
                        placeholder="该角色在本幕的剧本内容"
                        @update:model-value="setRoleContent(role, act.actNo, $event)"
                      />
                    </div>
                  </div>
                </el-form-item>
              </el-form>
            </div>
          </el-tab-pane>

          <el-tab-pane label="线索" name="clues">
            <div class="tab-toolbar">
              <el-button type="primary" @click="addClue">新增线索</el-button>
              <span class="hint">私密线索需绑定角色；可搜证线索需填写搜查对象与上限；每条线索最多配置 3 张图片。</span>
            </div>
            <el-empty v-if="!clues.length" description="暂无线索" />
            <el-table v-else :data="clues" border size="small" class="edit-table">
              <el-table-column label="排序" width="150" fixed="left">
                <template #default="{ row, $index }">
                  <el-button size="small" :disabled="$index === 0" @click="moveItem(clues, $index, -1)">↑</el-button>
                  <el-button
                    size="small"
                    :disabled="$index === clues.length - 1"
                    @click="moveItem(clues, $index, 1)"
                  >
                    ↓
                  </el-button>
                  <el-button size="small" type="danger" plain @click="clues.splice($index, 1)">删</el-button>
                </template>
              </el-table-column>
              <el-table-column label="所属幕" width="100">
                <template #default="{ row }">
                  <el-select v-model="row.actNo" size="small">
                    <el-option
                      v-for="act in acts"
                      :key="act.actNo"
                      :label="actLabel(act.actNo)"
                      :value="act.actNo"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="线索类型" width="140">
                <template #default="{ row }">
                  <el-select v-model="row.clueType" size="small" @change="handleClueTypeChange(row)">
                    <el-option
                      v-for="item in clueTypeOptions"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="绑定角色" width="140">
                <template #default="{ row }">
                  <el-select
                    v-model="row.characterKey"
                    size="small"
                    clearable
                    placeholder="仅私密线索"
                    :disabled="row.clueType !== 'private'"
                  >
                    <el-option
                      v-for="role in roles"
                      :key="role.key"
                      :label="role.name || '未命名角色'"
                      :value="role.key"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="线索标题" min-width="150">
                <template #default="{ row }">
                  <el-input v-model="row.title" size="small" maxlength="100" />
                </template>
              </el-table-column>
              <el-table-column label="线索内容" min-width="240">
                <template #default="{ row }">
                  <el-input
                    v-model="row.content"
                    type="textarea"
                    :autosize="{ minRows: 1, maxRows: 4 }"
                    maxlength="5000"
                  />
                </template>
              </el-table-column>
              <el-table-column label="线索图片" min-width="230">
                <template #default="{ row }">
                  <ClueImageEditor v-model="row.imageUrls" />
                </template>
              </el-table-column>
              <el-table-column label="搜查对象" width="140">
                <template #default="{ row }">
                  <el-input
                    v-model="row.searchTarget"
                    size="small"
                    maxlength="100"
                    placeholder="仅可搜证"
                    :disabled="row.clueType !== 'searchable'"
                  />
                </template>
              </el-table-column>
              <el-table-column label="搜查上限" width="125">
                <template #default="{ row }">
                  <el-input-number
                    v-model="row.searchLimit"
                    size="small"
                    :min="1"
                    :max="20"
                    controls-position="right"
                    style="width: 100%"
                    :disabled="row.clueType !== 'searchable'"
                  />
                </template>
              </el-table-column>
            </el-table>
          </el-tab-pane>

          <el-tab-pane label="任务" name="tasks">
            <div class="tab-toolbar">
              <el-button type="primary" @click="addTask">新增任务</el-button>
              <span class="hint">任务只在对应角色的界面展示，完成状态仅自己可见。</span>
            </div>
            <el-empty v-if="!tasks.length" description="暂无任务" />
            <el-table v-else :data="tasks" border size="small" class="edit-table">
              <el-table-column label="排序" width="150" fixed="left">
                <template #default="{ $index }">
                  <el-button size="small" :disabled="$index === 0" @click="moveItem(tasks, $index, -1)">↑</el-button>
                  <el-button
                    size="small"
                    :disabled="$index === tasks.length - 1"
                    @click="moveItem(tasks, $index, 1)"
                  >
                    ↓
                  </el-button>
                  <el-button size="small" type="danger" plain @click="tasks.splice($index, 1)">删</el-button>
                </template>
              </el-table-column>
              <el-table-column label="所属幕" width="110">
                <template #default="{ row }">
                  <el-select v-model="row.actNo" size="small">
                    <el-option
                      v-for="act in acts"
                      :key="act.actNo"
                      :label="actLabel(act.actNo)"
                      :value="act.actNo"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="所属角色" width="150">
                <template #default="{ row }">
                  <el-select v-model="row.characterKey" size="small">
                    <el-option
                      v-for="role in roles"
                      :key="role.key"
                      :label="role.name || '未命名角色'"
                      :value="role.key"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="任务标题" min-width="180">
                <template #default="{ row }">
                  <el-input v-model="row.title" size="small" maxlength="100" />
                </template>
              </el-table-column>
              <el-table-column label="任务说明" min-width="280">
                <template #default="{ row }">
                  <el-input v-model="row.description" size="small" type="textarea" :autosize="{ minRows: 1, maxRows: 3 }" />
                </template>
              </el-table-column>
            </el-table>
          </el-tab-pane>

          <el-tab-pane label="投票" name="votes">
            <div class="tab-toolbar">
              <el-button type="primary" @click="addVote">新增投票题</el-button>
              <span class="hint">最后一幕必须且只能配置 1 道“指认凶手”投票题，其他幕可配置普通投票题。</span>
            </div>
            <el-empty v-if="!votes.length" description="暂无投票题" />
            <el-table v-else :data="votes" border size="small" class="edit-table">
              <el-table-column label="排序" width="150" fixed="left">
                <template #default="{ $index }">
                  <el-button size="small" :disabled="$index === 0" @click="moveItem(votes, $index, -1)">↑</el-button>
                  <el-button
                    size="small"
                    :disabled="$index === votes.length - 1"
                    @click="moveItem(votes, $index, 1)"
                  >
                    ↓
                  </el-button>
                  <el-button size="small" type="danger" plain @click="votes.splice($index, 1)">删</el-button>
                </template>
              </el-table-column>
              <el-table-column label="所属幕" width="110">
                <template #default="{ row }">
                  <el-select v-model="row.actNo" size="small">
                    <el-option
                      v-for="act in acts"
                      :key="act.actNo"
                      :label="actLabel(act.actNo)"
                      :value="act.actNo"
                    />
                  </el-select>
                </template>
              </el-table-column>
              <el-table-column label="投票标题" min-width="160">
                <template #default="{ row }">
                  <el-input v-model="row.title" size="small" maxlength="100" placeholder="如：指认凶手" />
                </template>
              </el-table-column>
              <el-table-column label="投票说明" min-width="220">
                <template #default="{ row }">
                  <el-input v-model="row.description" size="small" />
                </template>
              </el-table-column>
              <el-table-column label="允许弃权" width="95">
                <template #default="{ row }">
                  <el-switch v-model="row.allowAbstain" />
                </template>
              </el-table-column>
              <el-table-column label="指认凶手题" width="110">
                <template #default="{ row }">
                  <el-switch v-model="row.isCulpritVote" />
                </template>
              </el-table-column>
            </el-table>
          </el-tab-pane>

          <el-tab-pane label="结局与复盘" name="endings">
            <el-form label-width="116px" class="edit-form">
              <el-divider content-position="left">正确结局（得票最高且唯一为答案角色）</el-divider>
              <el-form-item label="结局标题" required>
                <el-input v-model="endings.correct.title" maxlength="100" />
              </el-form-item>
              <el-form-item label="结局内容" required>
                <el-input v-model="endings.correct.content" type="textarea" :rows="4" />
              </el-form-item>
              <el-divider content-position="left">错误结局（其他投票结果）</el-divider>
              <el-form-item label="结局标题" required>
                <el-input v-model="endings.wrong.title" maxlength="100" />
              </el-form-item>
              <el-form-item label="结局内容" required>
                <el-input v-model="endings.wrong.content" type="textarea" :rows="4" />
              </el-form-item>
              <el-divider content-position="left">完整真相复盘</el-divider>
              <el-form-item label="完整真相" required>
                <el-input
                  v-model="basic.truthContent"
                  type="textarea"
                  :rows="7"
                  placeholder="最后一幕揭晓时展示的完整真相与复盘，发布前必填"
                />
              </el-form-item>
            </el-form>
          </el-tab-pane>
        </template>

        <template v-else>
          <el-tab-pane label="案情线索" name="solo-clues">
            <div class="tab-toolbar">
              <el-button type="primary" @click="addSoloClue">新增线索</el-button>
              <span class="hint">线索全部对玩家公开；至少配置 1 条；每条线索最多配置 3 张图片。</span>
            </div>
            <el-empty v-if="!soloClues.length" description="暂无线索" />
            <div v-for="(clue, index) in soloClues" :key="index" class="item-card">
              <div class="item-head">
                <div class="item-title">线索 {{ index + 1 }}</div>
                <div class="item-actions">
                  <el-button size="small" :disabled="index === 0" @click="moveItem(soloClues, index, -1)">上移</el-button>
                  <el-button
                    size="small"
                    :disabled="index === soloClues.length - 1"
                    @click="moveItem(soloClues, index, 1)"
                  >
                    下移
                  </el-button>
                  <el-button size="small" type="danger" plain @click="soloClues.splice(index, 1)">删除</el-button>
                </div>
              </div>
              <el-form label-width="92px" class="compact-form">
                <el-form-item label="线索标题" required>
                  <el-input v-model="clue.title" maxlength="100" />
                </el-form-item>
                <el-form-item label="线索内容" required>
                  <el-input v-model="clue.content" type="textarea" :rows="3" maxlength="5000" />
                </el-form-item>
                <el-form-item label="线索图片">
                  <ClueImageEditor v-model="clue.imageUrls" />
                </el-form-item>
              </el-form>
            </div>
          </el-tab-pane>

          <el-tab-pane label="题目与解析" name="solo-questions">
            <div class="tab-toolbar">
              <el-button type="primary" @click="addSoloQuestion">新增题目</el-button>
              <span class="hint">单选、多选、判断；多选题全对得分；每题需填写正确答案与解析。</span>
            </div>
            <el-empty v-if="!soloQuestions.length" description="暂无题目" />
            <div v-for="(question, index) in soloQuestions" :key="index" class="item-card">
              <div class="item-head">
                <div class="item-title question-title">
                  第 {{ index + 1 }} 题
                  <el-select
                    v-model="question.questionType"
                    size="small"
                    style="width: 100px; margin-left: 10px"
                    @change="handleQuestionTypeChange(question)"
                  >
                    <el-option
                      v-for="item in questionTypeOptions"
                      :key="item.value"
                      :label="item.label"
                      :value="item.value"
                    />
                  </el-select>
                  <span class="score-input">
                    分值
                    <el-input-number v-model="question.score" size="small" :min="1" :max="100" />
                  </span>
                </div>
                <div class="item-actions">
                  <el-button size="small" :disabled="index === 0" @click="moveItem(soloQuestions, index, -1)">上移</el-button>
                  <el-button
                    size="small"
                    :disabled="index === soloQuestions.length - 1"
                    @click="moveItem(soloQuestions, index, 1)"
                  >
                    下移
                  </el-button>
                  <el-button size="small" type="danger" plain @click="soloQuestions.splice(index, 1)">删除</el-button>
                </div>
              </div>
              <el-form label-width="92px" class="compact-form">
                <el-form-item label="题干" required>
                  <el-input v-model="question.prompt" type="textarea" :rows="2" maxlength="2000" />
                </el-form-item>
                <el-form-item v-if="question.questionType !== 'judge'" label="选项" required>
                  <div class="option-list">
                    <div v-for="(option, optionIndex) in question.options" :key="option.key" class="option-row">
                      <span class="option-key">{{ option.key }}</span>
                      <el-input v-model="option.text" maxlength="500" placeholder="选项内容" />
                      <el-button
                        size="small"
                        type="danger"
                        plain
                        :disabled="question.options.length <= 2"
                        @click="removeOption(question, optionIndex)"
                      >
                        删除
                      </el-button>
                    </div>
                    <el-button size="small" :disabled="question.options.length >= 8" @click="addOption(question)">
                      新增选项
                    </el-button>
                  </div>
                </el-form-item>
                <el-form-item v-else label="选项">
                  <span class="muted">判断题固定选项：正确 / 错误</span>
                </el-form-item>
                <el-form-item label="正确答案" required>
                  <template v-if="question.questionType === 'single'">
                    <el-select v-model="question.answerSingle" placeholder="请选择正确选项" style="width: 280px">
                      <el-option
                        v-for="option in question.options"
                        :key="option.key"
                        :label="`${option.key}. ${option.text || '未填写'}`"
                        :value="option.key"
                      />
                    </el-select>
                  </template>
                  <template v-else-if="question.questionType === 'multiple'">
                    <el-checkbox-group v-model="question.answerMultiple">
                      <el-checkbox
                        v-for="option in question.options"
                        :key="option.key"
                        :value="option.key"
                      >
                        {{ option.key }}. {{ option.text || '未填写' }}
                      </el-checkbox>
                    </el-checkbox-group>
                  </template>
                  <template v-else>
                    <el-radio-group v-model="question.answerJudge">
                      <el-radio value="true">正确</el-radio>
                      <el-radio value="false">错误</el-radio>
                    </el-radio-group>
                  </template>
                </el-form-item>
                <el-form-item label="答案解析" required>
                  <el-input v-model="question.explanation" type="textarea" :rows="2" maxlength="2000" />
                </el-form-item>
              </el-form>
            </div>

            <el-divider content-position="left">完整真相</el-divider>
            <el-form label-width="116px" class="edit-form">
              <el-form-item label="完整真相" required>
                <el-input
                  v-model="basic.truthContent"
                  type="textarea"
                  :rows="7"
                  placeholder="提交答案后展示的完整真相与推理，发布前必填"
                />
              </el-form-item>
            </el-form>
          </el-tab-pane>
        </template>
      </el-tabs>
    </el-card>
  </div>
</template>

<style scoped>
.script-edit {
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
  background: #f5f7fa;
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
  gap: 12px;
  min-width: 0;
  flex-wrap: wrap;
}
.page-title {
  font-size: 18px;
  font-weight: 600;
  color: #303133;
}
.header-cover {
  display: inline-flex;
}
.header-cover :deep(.el-image) {
  width: 96px;
  height: 54px;
  border-radius: 4px;
  display: block;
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
.edit-form {
  max-width: 1100px;
  padding-top: 8px;
}
.compact-form :deep(.el-form-item) {
  margin-bottom: 14px;
}
.cover-upload {
  display: flex;
  gap: 18px;
  align-items: flex-start;
}
.cover-preview-wrap {
  width: 240px;
  height: 135px;
  border-radius: 6px;
  overflow: hidden;
  background: #f5f7fa;
  border: 1px solid #ebeef5;
}
.cover-preview,
.cover-preview-wrap :deep(.el-image) {
  width: 240px;
  height: 135px;
  display: block;
}
.cover-empty {
  width: 240px;
  height: 135px;
  display: flex;
  align-items: center;
  justify-content: center;
  color: #a8abb2;
  font-size: 13px;
}
.cover-actions {
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.tip,
.hint,
.muted,
.unit {
  color: #909399;
  font-size: 12px;
}
.unit {
  margin-left: 8px;
}
.tab-toolbar {
  display: flex;
  align-items: center;
  gap: 12px;
  margin-bottom: 14px;
  flex-wrap: wrap;
}
.item-card {
  border: 1px solid #ebeef5;
  border-radius: 6px;
  padding: 14px 16px;
  margin-bottom: 14px;
  background: #fff;
}
.item-head {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 12px;
  margin-bottom: 12px;
}
.item-title {
  font-weight: 600;
  color: #303133;
  display: flex;
  align-items: center;
  gap: 8px;
}
.item-actions {
  display: flex;
  gap: 6px;
}
.range-input {
  display: flex;
  align-items: center;
  gap: 10px;
}
.range-input :deep(.el-input-number) {
  width: 120px;
}
.range-sep {
  color: #909399;
}
.role-content-list {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 12px;
}
.role-content-item {
  border: 1px dashed #dcdfe6;
  border-radius: 6px;
  padding: 10px 12px;
}
.role-content-label {
  font-size: 13px;
  color: #606266;
  margin-bottom: 6px;
}
.edit-table :deep(.el-input-number .el-input__wrapper) {
  padding-left: 6px;
  padding-right: 30px;
}
.question-title {
  flex-wrap: wrap;
}
.score-input {
  display: inline-flex;
  align-items: center;
  gap: 6px;
  font-size: 13px;
  font-weight: 400;
  color: #606266;
  margin-left: 12px;
}
.score-input :deep(.el-input-number) {
  width: 100px;
}
.option-list {
  width: 100%;
  display: flex;
  flex-direction: column;
  gap: 8px;
}
.option-row {
  display: flex;
  align-items: center;
  gap: 8px;
  width: 100%;
}
.option-key {
  width: 26px;
  height: 26px;
  border-radius: 50%;
  background: #f0f2f5;
  color: #606266;
  font-size: 12px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  flex-shrink: 0;
}
.option-row :deep(.el-input) {
  flex: 1;
}
</style>
