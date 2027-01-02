<script setup lang="ts">
import { ElMessage, ElMessageBox } from 'element-plus'
import { onMounted, reactive, ref } from 'vue'

import {
  createAdminCulture,
  createAdminDreamEntry,
  createAdminTarotSpread,
  deleteAdminCulture,
  deleteAdminDreamEntry,
  deleteAdminTarotSpread,
  getAdminAspects,
  getAdminDreamEntries,
  getAdminFortuneSigns,
  getAdminHexagrams,
  getAdminHouses,
  getAdminPlanets,
  getAdminSigns,
  getAdminTarotCards,
  getAdminTarotSpreads,
  getAdminCulture,
  getDivinationRecord,
  getDivinationRecords,
  getDivinationStats,
  saveAdminTarotSpread,
  updateAdminAspect,
  updateAdminHexagram,
  updateAdminHouse,
  updateAdminPlanet,
  updateAdminSign,
  updateAdminCulture,
  updateAdminDreamEntry,
  updateAdminFortuneSign,
  updateAdminTarotCard,
} from '@/api/admin'
import type {
  AstroAspectAdminItem,
  AstroHouseAdminItem,
  AstroPlanetAdminItem,
  AstroSignAdminItem,
  DivinationCultureAdminItem,
  DivinationRecordAdminDetail,
  DreamEntryAdminItem,
  FortuneSignAdminItem,
  DivinationRecordAdminItem,
  DivinationRecordsResponse,
  DivinationStats,
  IChingHexagramAdminItem,
  TarotCardAdminItem,
  TarotSpreadAdminItem,
} from '@/api/types'
import { formatDateTime } from '@/utils/format'

const activeTab = ref('records')
const astroTab = ref('planets')

// ---------------- stats ----------------
const loadingStats = ref(false)
const statsData = ref<DivinationStats | null>(null)

async function loadStats() {
  loadingStats.value = true
  try {
    statsData.value = await getDivinationStats()
  } finally {
    loadingStats.value = false
  }
}

function trendPercent(count: number) {
  const trend = statsData.value?.trend || []
  const max = Math.max(1, ...trend.map((item) => item.count))
  return Math.max(4, Math.round((count / max) * 100))
}

// ---------------- culture ----------------
const loadingCulture = ref(false)
const cultureList = ref<DivinationCultureAdminItem[]>([])
const cultureDialog = ref(false)
const savingCulture = ref(false)
const cultureForm = reactive({
  id: '',
  category: '元素对照',
  title: '',
  subtitle: '',
  content: '',
  sort: 0,
  status: true,
  isEdit: false,
})

async function loadCulture() {
  loadingCulture.value = true
  try {
    cultureList.value = await getAdminCulture()
  } finally {
    loadingCulture.value = false
  }
}

function openCultureCreate() {
  cultureForm.isEdit = false
  cultureForm.id = ''
  cultureForm.category = '元素对照'
  cultureForm.title = ''
  cultureForm.subtitle = ''
  cultureForm.content = ''
  cultureForm.sort = 0
  cultureForm.status = true
  cultureDialog.value = true
}

function openCultureEdit(row: DivinationCultureAdminItem) {
  cultureForm.isEdit = true
  cultureForm.id = row.id
  cultureForm.category = row.category
  cultureForm.title = row.title
  cultureForm.subtitle = row.subtitle || ''
  cultureForm.content = row.content
  cultureForm.sort = row.sort || 0
  cultureForm.status = row.status
  cultureDialog.value = true
}

async function submitCulture() {
  if (!cultureForm.title.trim()) {
    ElMessage.warning('请输入标题')
    return
  }
  if (!cultureForm.content.trim()) {
    ElMessage.warning('请输入正文内容')
    return
  }
  savingCulture.value = true
  try {
    const payload = {
      category: cultureForm.category.trim() || '元素对照',
      title: cultureForm.title.trim(),
      subtitle: cultureForm.subtitle.trim() || null,
      content: cultureForm.content.trim(),
      sort: Number(cultureForm.sort) || 0,
      status: cultureForm.status,
    }
    if (cultureForm.isEdit) {
      await updateAdminCulture(cultureForm.id, payload)
      ElMessage.success('文化内容已更新')
    } else {
      await createAdminCulture(payload)
      ElMessage.success('文化内容已创建')
    }
    cultureDialog.value = false
    await loadCulture()
  } finally {
    savingCulture.value = false
  }
}

async function removeCulture(row: DivinationCultureAdminItem) {
  try {
    await ElMessageBox.confirm(`确认删除「${row.title}」？`, '删除文化内容', {
      type: 'warning',
      confirmButtonText: '删除',
    })
  } catch {
    return
  }
  await deleteAdminCulture(row.id)
  ElMessage.success('文化内容已删除')
  await loadCulture()
}

// ---------------- records ----------------
const loadingRecords = ref(false)
const records = ref<DivinationRecordAdminItem[]>([])
const recordTotal = ref(0)
const recordStats = ref<DivinationRecordsResponse['stats']>([])
const recordFilters = reactive({
  keyword: '',
  category: '',
  page: 1,
  pageSize: 20,
})
const drawerVisible = ref(false)
const drawerLoading = ref(false)
const recordDetail = ref<DivinationRecordAdminDetail | null>(null)

async function loadRecords() {
  loadingRecords.value = true
  try {
    const data = await getDivinationRecords({
      page: recordFilters.page,
      pageSize: recordFilters.pageSize,
      keyword: recordFilters.keyword || undefined,
      category: recordFilters.category || undefined,
    })
    records.value = data.list
    recordTotal.value = data.total
    recordStats.value = data.stats
  } finally {
    loadingRecords.value = false
  }
}

function searchRecords() {
  recordFilters.page = 1
  loadRecords()
}

function resetRecords() {
  recordFilters.keyword = ''
  recordFilters.category = ''
  recordFilters.page = 1
  loadRecords()
}

async function openRecord(row: DivinationRecordAdminItem) {
  drawerVisible.value = true
  recordDetail.value = null
  drawerLoading.value = true
  try {
    recordDetail.value = await getDivinationRecord(row.id)
  } finally {
    drawerLoading.value = false
  }
}

// ---------------- tarot cards ----------------
const loadingTarot = ref(false)
const tarotCards = ref<TarotCardAdminItem[]>([])
const tarotDialog = ref(false)
const savingTarot = ref(false)
const tarotForm = reactive({
  cardNo: 0,
  nameCn: '',
  keyword: '',
  keywordsUpright: '',
  meaningUpright: '',
  meaningReversed: '',
  element: '',
  astrology: '',
})

async function loadTarot() {
  loadingTarot.value = true
  try {
    tarotCards.value = await getAdminTarotCards()
  } finally {
    loadingTarot.value = false
  }
}

function openTarotEdit(row: TarotCardAdminItem) {
  tarotForm.cardNo = row.cardNo
  tarotForm.nameCn = row.nameCn
  tarotForm.keyword = row.keyword || ''
  tarotForm.keywordsUpright = row.keywordsUpright || ''
  tarotForm.meaningUpright = row.meaningUpright || ''
  tarotForm.meaningReversed = row.meaningReversed || ''
  tarotForm.element = row.element || ''
  tarotForm.astrology = row.astrology || ''
  tarotDialog.value = true
}

async function submitTarot() {
  savingTarot.value = true
  try {
    await updateAdminTarotCard(tarotForm.cardNo, {
      keyword: tarotForm.keyword.trim() || null,
      keywords_upright: tarotForm.keywordsUpright.trim() || null,
      meaning_upright: tarotForm.meaningUpright.trim() || null,
      meaning_reversed: tarotForm.meaningReversed.trim() || null,
      element: tarotForm.element.trim() || null,
      astrology: tarotForm.astrology.trim() || null,
    })
    ElMessage.success('塔罗牌牌意已保存')
    tarotDialog.value = false
    await loadTarot()
  } finally {
    savingTarot.value = false
  }
}

// ---------------- spreads ----------------
const loadingSpreads = ref(false)
const spreads = ref<TarotSpreadAdminItem[]>([])
const spreadDialog = ref(false)
const savingSpread = ref(false)
const spreadForm = reactive({
  code: '',
  name: '',
  description: '',
  positionsText: '',
  enabled: true,
  sort: 0,
  isEdit: false,
})

async function loadSpreads() {
  loadingSpreads.value = true
  try {
    spreads.value = await getAdminTarotSpreads()
  } finally {
    loadingSpreads.value = false
  }
}

function parsePositions(text: string) {
  return text
    .split(/[\n,，、]+/)
    .map((item) => item.trim())
    .filter(Boolean)
}

function openSpreadCreate() {
  spreadForm.isEdit = false
  spreadForm.code = ''
  spreadForm.name = ''
  spreadForm.description = ''
  spreadForm.positionsText = ''
  spreadForm.enabled = true
  spreadForm.sort = 0
  spreadDialog.value = true
}

function openSpreadEdit(row: TarotSpreadAdminItem) {
  spreadForm.isEdit = true
  spreadForm.code = row.code
  spreadForm.name = row.name
  spreadForm.description = row.description || ''
  spreadForm.positionsText = (row.positions || []).join('\n')
  spreadForm.enabled = row.enabled
  spreadForm.sort = row.sort || 0
  spreadDialog.value = true
}

async function submitSpread() {
  const code = spreadForm.code.trim().toLowerCase()
  if (!code) {
    ElMessage.warning('请输入牌阵编码')
    return
  }
  if (!spreadForm.name.trim()) {
    ElMessage.warning('请输入牌阵名称')
    return
  }
  const positions = parsePositions(spreadForm.positionsText)
  if (!positions.length) {
    ElMessage.warning('请填写至少一个牌位名称')
    return
  }
  savingSpread.value = true
  try {
    const payload = {
      code,
      name: spreadForm.name.trim(),
      description: spreadForm.description.trim() || null,
      positions,
      enabled: spreadForm.enabled,
      sort: Number(spreadForm.sort) || 0,
    }
    if (spreadForm.isEdit) {
      await saveAdminTarotSpread(code, payload)
      ElMessage.success('牌阵已更新')
    } else {
      await createAdminTarotSpread(payload)
      ElMessage.success('牌阵已创建')
    }
    spreadDialog.value = false
    await loadSpreads()
  } finally {
    savingSpread.value = false
  }
}

async function handleDeleteSpread(row: TarotSpreadAdminItem) {
  try {
    await ElMessageBox.confirm(`确认删除牌阵「${row.name}」？`, '删除牌阵', {
      type: 'warning',
      confirmButtonText: '删除',
    })
  } catch {
    return
  }
  await deleteAdminTarotSpread(row.code)
  ElMessage.success('牌阵已删除')
  await loadSpreads()
}

// ---------------- signs ----------------
const loadingSigns = ref(false)
const signs = ref<AstroSignAdminItem[]>([])
const signDialog = ref(false)
const savingSign = ref(false)
const signForm = reactive({
  code: '',
  nameCn: '',
  dates: '',
  element: '',
  modality: '',
  keywords: '',
  description: '',
  personality: '',
  love: '',
  career: '',
  compatibility: '',
})

async function loadSigns() {
  loadingSigns.value = true
  try {
    signs.value = await getAdminSigns()
  } finally {
    loadingSigns.value = false
  }
}

function openSignEdit(row: AstroSignAdminItem) {
  signForm.code = row.code
  signForm.nameCn = row.nameCn
  signForm.dates = row.dates || ''
  signForm.element = row.element || ''
  signForm.modality = row.modality || ''
  signForm.keywords = row.keywords || ''
  signForm.description = row.description || ''
  signForm.personality = row.personality || ''
  signForm.love = row.love || ''
  signForm.career = row.career || ''
  signForm.compatibility = row.compatibility || ''
  signDialog.value = true
}

async function submitSign() {
  if (!signForm.nameCn.trim()) {
    ElMessage.warning('请输入星座名称')
    return
  }
  savingSign.value = true
  try {
    await updateAdminSign(signForm.code, {
      name_cn: signForm.nameCn.trim(),
      dates: signForm.dates.trim() || null,
      element: signForm.element.trim() || null,
      modality: signForm.modality.trim() || null,
      keywords: signForm.keywords.trim() || null,
      description: signForm.description.trim() || null,
      personality: signForm.personality.trim() || null,
      love: signForm.love.trim() || null,
      career: signForm.career.trim() || null,
      compatibility: signForm.compatibility.trim() || null,
    })
    ElMessage.success('星座内容已保存')
    signDialog.value = false
    await loadSigns()
  } finally {
    savingSign.value = false
  }
}

// ---------------- astrology content ----------------
const loadingAstro = ref(false)
const planets = ref<AstroPlanetAdminItem[]>([])
const houses = ref<AstroHouseAdminItem[]>([])
const aspects = ref<AstroAspectAdminItem[]>([])
const astroDialog = ref(false)
const savingAstro = ref(false)
const astroForm = reactive({
  type: 'planet',
  key: '',
  title: '',
  keywords: '',
  description: '',
  extra: 0,
  orb: 6,
  nature: '',
})

async function loadAstroContent() {
  loadingAstro.value = true
  try {
    const [p, h, a] = await Promise.all([
      getAdminPlanets(),
      getAdminHouses(),
      getAdminAspects(),
    ])
    planets.value = p
    houses.value = h
    aspects.value = a
  } finally {
    loadingAstro.value = false
  }
}

function openPlanetEdit(row: AstroPlanetAdminItem) {
  astroForm.type = 'planet'
  astroForm.key = row.code
  astroForm.title = row.nameCn
  astroForm.keywords = row.keywords || ''
  astroForm.description = row.meaning || ''
  astroForm.extra = row.sort || 0
  astroDialog.value = true
}

function openHouseEdit(row: AstroHouseAdminItem) {
  astroForm.type = 'house'
  astroForm.key = String(row.houseNo)
  astroForm.title = row.name
  astroForm.keywords = row.keywords || ''
  astroForm.description = row.description || ''
  astroDialog.value = true
}

function openAspectEdit(row: AstroAspectAdminItem) {
  astroForm.type = 'aspect'
  astroForm.key = row.code
  astroForm.title = row.nameCn
  astroForm.nature = row.nature || ''
  astroForm.orb = row.orb
  astroForm.description = row.description || ''
  astroDialog.value = true
}

async function submitAstro() {
  if (!astroForm.title.trim()) {
    ElMessage.warning('请填写名称')
    return
  }
  savingAstro.value = true
  try {
    if (astroForm.type === 'planet') {
      await updateAdminPlanet(astroForm.key, {
        name_cn: astroForm.title.trim(),
        keywords: astroForm.keywords.trim() || null,
        meaning: astroForm.description.trim() || null,
        sort: Number(astroForm.extra) || 0,
      })
    } else if (astroForm.type === 'house') {
      await updateAdminHouse(Number(astroForm.key), {
        name: astroForm.title.trim(),
        keywords: astroForm.keywords.trim() || null,
        description: astroForm.description.trim() || null,
      })
    } else {
      await updateAdminAspect(astroForm.key, {
        name_cn: astroForm.title.trim(),
        nature: astroForm.nature.trim() || null,
        orb: Number(astroForm.orb) || 6,
        description: astroForm.description.trim() || null,
      })
    }
    ElMessage.success('占星释义已保存')
    astroDialog.value = false
    await loadAstroContent()
  } finally {
    savingAstro.value = false
  }
}

// ---------------- iching ----------------
const loadingHex = ref(false)
const hexagrams = ref<IChingHexagramAdminItem[]>([])
const hexDialog = ref(false)
const savingHex = ref(false)
const hexForm = reactive({
  seq: 0,
  name: '',
  fullName: '',
  keywords: '',
  interpretation: '',
  advice: '',
})

async function loadHexagrams() {
  loadingHex.value = true
  try {
    hexagrams.value = await getAdminHexagrams()
  } finally {
    loadingHex.value = false
  }
}

function openHexEdit(row: IChingHexagramAdminItem) {
  hexForm.seq = row.seq
  hexForm.name = row.name
  hexForm.fullName = row.fullName
  hexForm.keywords = row.keywords || ''
  hexForm.interpretation = row.interpretation || ''
  hexForm.advice = row.advice || ''
  hexDialog.value = true
}

async function submitHex() {
  if (!hexForm.name.trim() || !hexForm.fullName.trim()) {
    ElMessage.warning('请填写卦名和全名')
    return
  }
  savingHex.value = true
  try {
    await updateAdminHexagram(hexForm.seq, {
      name: hexForm.name.trim(),
      full_name: hexForm.fullName.trim(),
      keywords: hexForm.keywords.trim() || null,
      interpretation: hexForm.interpretation.trim() || null,
      advice: hexForm.advice.trim() || null,
    })
    ElMessage.success('卦象内容已保存')
    hexDialog.value = false
    await loadHexagrams()
  } finally {
    savingHex.value = false
  }
}

// ---------------- fortune ----------------
const loadingFortune = ref(false)
const fortuneSigns = ref<FortuneSignAdminItem[]>([])
const fortuneDialog = ref(false)
const savingFortune = ref(false)
const fortuneForm = reactive({
  signNo: 0,
  title: '',
  level: '中签',
  story: '',
  poem: '',
  meaning: '',
  advice: '',
  keywords: '',
})

async function loadFortune() {
  loadingFortune.value = true
  try {
    fortuneSigns.value = await getAdminFortuneSigns()
  } finally {
    loadingFortune.value = false
  }
}

function openFortuneEdit(row: FortuneSignAdminItem) {
  fortuneForm.signNo = row.signNo
  fortuneForm.title = row.title
  fortuneForm.level = row.level
  fortuneForm.story = row.story || ''
  fortuneForm.poem = row.poem || (row.poemLines || []).join('\n')
  fortuneForm.meaning = row.meaning || ''
  fortuneForm.advice = row.advice || ''
  fortuneForm.keywords = row.keywords || ''
  fortuneDialog.value = true
}

async function submitFortune() {
  if (!fortuneForm.title.trim() || !fortuneForm.poem.trim() || !fortuneForm.meaning.trim()) {
    ElMessage.warning('请填写签题、签诗和解曰')
    return
  }
  savingFortune.value = true
  try {
    await updateAdminFortuneSign(fortuneForm.signNo, {
      title: fortuneForm.title.trim(),
      level: fortuneForm.level.trim(),
      story: fortuneForm.story.trim() || null,
      poem: fortuneForm.poem.trim(),
      meaning: fortuneForm.meaning.trim(),
      advice: fortuneForm.advice.trim() || null,
      keywords: fortuneForm.keywords.trim() || null,
    })
    ElMessage.success('签文已保存')
    fortuneDialog.value = false
    await loadFortune()
  } finally {
    savingFortune.value = false
  }
}

// ---------------- dream ----------------
const loadingDream = ref(false)
const dreamEntries = ref<DreamEntryAdminItem[]>([])
const dreamDialog = ref(false)
const savingDream = ref(false)
const dreamForm = reactive({
  id: '',
  keyword: '',
  aliases: '',
  category: '其他',
  luck: '平',
  title: '',
  traditional: '',
  psychology: '',
  advice: '',
  sort: 0,
  status: true,
  isEdit: false,
})

async function loadDream() {
  loadingDream.value = true
  try {
    dreamEntries.value = await getAdminDreamEntries()
  } finally {
    loadingDream.value = false
  }
}

function openDreamCreate() {
  dreamForm.isEdit = false
  dreamForm.id = ''
  dreamForm.keyword = ''
  dreamForm.aliases = ''
  dreamForm.category = '其他'
  dreamForm.luck = '平'
  dreamForm.title = ''
  dreamForm.traditional = ''
  dreamForm.psychology = ''
  dreamForm.advice = ''
  dreamForm.sort = 0
  dreamForm.status = true
  dreamDialog.value = true
}

function openDreamEdit(row: DreamEntryAdminItem) {
  dreamForm.isEdit = true
  dreamForm.id = row.id
  dreamForm.keyword = row.keyword
  dreamForm.aliases = row.aliases || ''
  dreamForm.category = row.category || '其他'
  dreamForm.luck = row.luck || '平'
  dreamForm.title = row.title
  dreamForm.traditional = row.traditional
  dreamForm.psychology = row.psychology
  dreamForm.advice = row.advice || ''
  dreamForm.sort = row.sort || 0
  dreamForm.status = !!row.status
  dreamDialog.value = true
}

async function submitDream() {
  if (
    !dreamForm.keyword.trim() ||
    !dreamForm.title.trim() ||
    !dreamForm.traditional.trim() ||
    !dreamForm.psychology.trim()
  ) {
    ElMessage.warning('请填写关键词、标题、传统解梦和心理视角')
    return
  }
  savingDream.value = true
  try {
    const payload = {
      keyword: dreamForm.keyword.trim(),
      aliases: dreamForm.aliases.trim() || null,
      category: dreamForm.category.trim() || '其他',
      luck: dreamForm.luck,
      title: dreamForm.title.trim(),
      traditional: dreamForm.traditional.trim(),
      psychology: dreamForm.psychology.trim(),
      advice: dreamForm.advice.trim() || null,
      sort: Number(dreamForm.sort) || 0,
      status: dreamForm.status,
    }
    if (dreamForm.isEdit) await updateAdminDreamEntry(dreamForm.id, payload)
    else await createAdminDreamEntry(payload)
    ElMessage.success(dreamForm.isEdit ? '梦象词条已保存' : '梦象词条已新增')
    dreamDialog.value = false
    await loadDream()
  } finally {
    savingDream.value = false
  }
}

async function removeDream(row: DreamEntryAdminItem) {
  try {
    await ElMessageBox.confirm(`确认删除梦象词条「${row.keyword}」？`, '删除梦象词条', {
      type: 'warning',
      confirmButtonText: '删除',
    })
  } catch {
    return
  }
  await deleteAdminDreamEntry(row.id)
  ElMessage.success('梦象词条已删除')
  await loadDream()
}

function onTabChange(tab: string) {
  if (tab === 'stats') loadStats()
  if (tab === 'culture' && !cultureList.value.length) loadCulture()
  if (tab === 'tarot' && !tarotCards.value.length) loadTarot()
  if (tab === 'spreads' && !spreads.value.length) loadSpreads()
  if (tab === 'signs' && !signs.value.length) loadSigns()
  if (tab === 'astro' && !planets.value.length) loadAstroContent()
  if (tab === 'iching' && !hexagrams.value.length) loadHexagrams()
  if (tab === 'fortune' && !fortuneSigns.value.length) loadFortune()
  if (tab === 'dream' && !dreamEntries.value.length) loadDream()
}

onMounted(loadRecords)
</script>

<template>
  <div class="divination-page">
    <el-card shadow="never">
      <el-tabs v-model="activeTab" @tab-change="onTabChange">
        <el-tab-pane label="占卜记录" name="records">
          <div class="stats-row">
            <el-tag v-for="item in recordStats" :key="item.category" effect="plain" size="large">
              {{ item.categoryText }}：{{ item.count }} 条
            </el-tag>
          </div>
          <el-form :inline="true" class="filter">
            <el-form-item label="关键词">
              <el-input
                v-model="recordFilters.keyword"
                placeholder="用户/标题/问题"
                clearable
                style="width: 190px"
                @keyup.enter="searchRecords"
              />
            </el-form-item>
            <el-form-item label="类型">
              <el-select v-model="recordFilters.category" placeholder="全部" clearable style="width: 120px">
                <el-option label="塔罗牌" value="tarot" />
                <el-option label="占星术" value="astrology" />
                <el-option label="周易" value="iching" />
                <el-option label="玄武解签" value="fortune" />
                <el-option label="周公解梦" value="dream" />
              </el-select>
            </el-form-item>
            <el-form-item>
              <el-button type="primary" @click="searchRecords">查询</el-button>
              <el-button @click="resetRecords">重置</el-button>
            </el-form-item>
          </el-form>
          <el-table v-loading="loadingRecords" :data="records" border>
            <el-table-column label="用户" min-width="150">
              <template #default="{ row }">
                <div class="user-main">{{ row.nickname }}</div>
                <div v-if="row.realName || row.phone" class="user-sub">
                  {{ row.realName || '' }}{{ row.realName && row.phone ? ' · ' : '' }}{{ row.phone || '' }}
                </div>
              </template>
            </el-table-column>
            <el-table-column label="类型" width="90" align="center">
              <template #default="{ row }">
                <el-tag
                  :type="row.category === 'tarot' ? 'warning' : row.category === 'astrology' ? 'primary' : row.category === 'iching' ? 'success' : row.category === 'fortune' ? 'danger' : 'info'"
                >
                  {{ row.categoryText }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="标题" min-width="200" prop="title" show-overflow-tooltip />
            <el-table-column label="问题" min-width="180" prop="question" show-overflow-tooltip />
            <el-table-column label="记录时间" width="170">
              <template #default="{ row }">{{ formatDateTime(row.createdAt) }}</template>
            </el-table-column>
            <el-table-column label="操作" width="80" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openRecord(row)">查看</el-button>
              </template>
            </el-table-column>
          </el-table>
          <el-pagination
            v-model:current-page="recordFilters.page"
            v-model:page-size="recordFilters.pageSize"
            class="pagination"
            background
            layout="total, sizes, prev, pager, next"
            :total="recordTotal"
            :page-sizes="[10, 20, 50]"
            @current-change="loadRecords"
            @size-change="searchRecords"
          />
        </el-tab-pane>

        <el-tab-pane label="运营统计" name="stats">
          <div v-loading="loadingStats" class="stats-panel">
            <template v-if="statsData">
              <div class="stat-cards">
                <div class="stat-card total">
                  <div class="stat-value">{{ statsData.totalRecords }}</div>
                  <div class="stat-label">累计占卜记录</div>
                </div>
                <div class="stat-card users">
                  <div class="stat-value">{{ statsData.totalUsers }}</div>
                  <div class="stat-label">使用用户数</div>
                </div>
                <div class="stat-card today">
                  <div class="stat-value">{{ statsData.todayRecords }}</div>
                  <div class="stat-label">今日记录</div>
                </div>
                <div class="stat-card content">
                  <div class="stat-value">{{ statsData.contentCounts.culture }}</div>
                  <div class="stat-label">文化对照内容</div>
                </div>
              </div>

              <div class="stats-grid">
                <div class="stats-box">
                  <div class="box-title">最近 7 天记录趋势</div>
                  <div class="trend-list">
                    <div v-for="item in statsData.trend" :key="item.date" class="trend-row">
                      <span class="trend-date">{{ item.date.slice(5) }}</span>
                      <div class="trend-track">
                        <div class="trend-fill" :style="{ width: trendPercent(item.count) + '%' }"></div>
                      </div>
                      <span class="trend-count">{{ item.count }}</span>
                    </div>
                  </div>
                </div>

                <div class="stats-box">
                  <div class="box-title">各板块使用次数</div>
                  <div class="rank-row" v-for="item in statsData.categoryStats" :key="item.category">
                    <span class="rank-name">{{ item.categoryText }}</span>
                    <span class="rank-count">{{ item.count }} 次</span>
                  </div>
                  <div class="box-title sub-title">占星术类型</div>
                  <div class="rank-row" v-for="item in statsData.astrologyStats" :key="item.kind">
                    <span class="rank-name">{{ item.label }}</span>
                    <span class="rank-count">{{ item.count }} 次</span>
                  </div>
                  <div class="content-counts">
                    <span>塔罗牌 {{ statsData.contentCounts.tarotCards }} 张</span>
                    <span>牌阵 {{ statsData.contentCounts.enabledSpreads }}/{{ statsData.contentCounts.spreads }} 启用</span>
                    <span>星座 {{ statsData.contentCounts.signs }}</span>
                    <span>卦象 {{ statsData.contentCounts.hexagrams }}</span>
                    <span>灵签 {{ statsData.contentCounts.fortuneSigns }} 支</span>
                    <span>梦象 {{ statsData.contentCounts.dreamEntries }} 条</span>
                  </div>
                </div>
              </div>

              <div class="stats-box">
                <div class="box-title">塔罗牌阵使用排行</div>
                <div v-if="!statsData.tarotRanking.length" class="empty-line">暂无塔罗抽牌记录</div>
                <div class="rank-row" v-for="(item, index) in statsData.tarotRanking" :key="item.name">
                  <span class="rank-index">{{ index + 1 }}</span>
                  <span class="rank-name">{{ item.name }}</span>
                  <span class="rank-count">{{ item.count }} 次</span>
                </div>
              </div>
            </template>
          </div>
        </el-tab-pane>

        <el-tab-pane label="文化对照" name="culture">
          <div class="toolbar">
            <el-button type="success" @click="openCultureCreate">新建文化内容</el-button>
            <span class="tip-line">小程序“算什么”首页展示启用的文化对照内容。</span>
          </div>
          <el-table v-loading="loadingCulture" :data="cultureList" border>
            <el-table-column label="分类" width="100" prop="category" />
            <el-table-column label="标题" min-width="190">
              <template #default="{ row }">
                <div class="user-main">{{ row.title }}</div>
                <div v-if="row.subtitle" class="user-sub">{{ row.subtitle }}</div>
              </template>
            </el-table-column>
            <el-table-column label="正文" min-width="260" prop="content" show-overflow-tooltip />
            <el-table-column label="排序" width="70" align="center" prop="sort" />
            <el-table-column label="状态" width="80" align="center">
              <template #default="{ row }">
                <el-tag :type="row.status ? 'success' : 'info'">{{ row.status ? '启用' : '下架' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="120" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openCultureEdit(row)">编辑</el-button>
                <el-button link type="danger" @click="removeCulture(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="塔罗牌" name="tarot">
          <div class="tip-line">共 {{ tarotCards.length }} 张牌，可编辑牌意、关键词、正逆位解释。</div>
          <el-table v-loading="loadingTarot" :data="tarotCards" border max-height="620">
            <el-table-column label="编号" width="64" align="center" prop="cardNo" />
            <el-table-column label="牌名" width="160">
              <template #default="{ row }">
                <div class="user-main">{{ row.nameCn }}</div>
                <div class="user-sub">{{ row.nameEn }}</div>
              </template>
            </el-table-column>
            <el-table-column label="类型" width="86" align="center">
              <template #default="{ row }">{{ row.arcana === 'major' ? '大牌' : row.suitCn }}</template>
            </el-table-column>
            <el-table-column label="关键词" width="140" prop="keyword" show-overflow-tooltip />
            <el-table-column label="正位解释" min-width="240" prop="meaningUpright" show-overflow-tooltip />
            <el-table-column label="逆位解释" min-width="220" prop="meaningReversed" show-overflow-tooltip />
            <el-table-column label="操作" width="72" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openTarotEdit(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="牌阵" name="spreads">
          <div class="toolbar">
            <el-button type="success" @click="openSpreadCreate">新建牌阵</el-button>
          </div>
          <el-table v-loading="loadingSpreads" :data="spreads" border>
            <el-table-column label="编码" width="110" prop="code" />
            <el-table-column label="名称" width="130" prop="name" />
            <el-table-column label="牌位" min-width="200">
              <template #default="{ row }">{{ (row.positions || []).join(' / ') }}</template>
            </el-table-column>
            <el-table-column label="张数" width="70" align="center">
              <template #default="{ row }">{{ row.cardCount }}</template>
            </el-table-column>
            <el-table-column label="启用" width="76" align="center">
              <template #default="{ row }">
                <el-tag :type="row.enabled ? 'success' : 'info'">{{ row.enabled ? '启用' : '停用' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="排序" width="70" align="center" prop="sort" />
            <el-table-column label="操作" width="120" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openSpreadEdit(row)">编辑</el-button>
                <el-button link type="danger" @click="handleDeleteSpread(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="星座" name="signs">
          <el-table v-loading="loadingSigns" :data="signs" border>
            <el-table-column label="星座" width="150">
              <template #default="{ row }">
                <el-link type="primary" :underline="false" @click="openSignEdit(row)">{{ row.nameCn }}</el-link>
                <div class="user-sub">{{ row.nameEn }} · {{ row.dates }}</div>
              </template>
            </el-table-column>
            <el-table-column label="属性" width="120">
              <template #default="{ row }">{{ row.element }} · {{ row.modality }}</template>
            </el-table-column>
            <el-table-column label="关键词" min-width="160" prop="keywords" show-overflow-tooltip />
            <el-table-column label="性格简介" min-width="260" prop="personality" show-overflow-tooltip />
            <el-table-column label="操作" width="72" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openSignEdit(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="占星释义" name="astro">
          <el-tabs v-model="astroTab">
            <el-tab-pane label="行星" name="planets">
              <el-table v-loading="loadingAstro" :data="planets" border>
                <el-table-column label="行星" width="150">
                  <template #default="{ row }">{{ row.symbol }} {{ row.nameCn }}（{{ row.nameEn }}）</template>
                </el-table-column>
                <el-table-column label="关键词" width="200" prop="keywords" />
                <el-table-column label="释义" min-width="300" prop="meaning" show-overflow-tooltip />
                <el-table-column label="操作" width="72" align="center">
                  <template #default="{ row }">
                    <el-button link type="primary" @click="openPlanetEdit(row)">编辑</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
            <el-tab-pane label="宫位" name="houses">
              <el-table v-loading="loadingAstro" :data="houses" border>
                <el-table-column label="宫位" width="140">
                  <template #default="{ row }">第{{ row.houseNo }}宫 · {{ row.name }}</template>
                </el-table-column>
                <el-table-column label="关键词" width="200" prop="keywords" />
                <el-table-column label="释义" min-width="320" prop="description" show-overflow-tooltip />
                <el-table-column label="操作" width="72" align="center">
                  <template #default="{ row }">
                    <el-button link type="primary" @click="openHouseEdit(row)">编辑</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
            <el-tab-pane label="相位" name="aspects">
              <el-table v-loading="loadingAstro" :data="aspects" border>
                <el-table-column label="相位" width="140">
                  <template #default="{ row }">{{ row.symbol }} {{ row.nameCn }}（{{ row.angle }}°）</template>
                </el-table-column>
                <el-table-column label="性质" width="90" prop="nature" />
                <el-table-column label="容许度" width="80" align="center" prop="orb" />
                <el-table-column label="释义" min-width="320" prop="description" show-overflow-tooltip />
                <el-table-column label="操作" width="72" align="center">
                  <template #default="{ row }">
                    <el-button link type="primary" @click="openAspectEdit(row)">编辑</el-button>
                  </template>
                </el-table-column>
              </el-table>
            </el-tab-pane>
          </el-tabs>
        </el-tab-pane>

        <el-tab-pane label="周易六十四卦" name="iching">
          <el-table v-loading="loadingHex" :data="hexagrams" border max-height="620">
            <el-table-column label="卦序" width="64" align="center" prop="seq" />
            <el-table-column label="卦象" width="130">
              <template #default="{ row }">
                <span class="hex-symbol">{{ row.symbol }}</span>
                <span>{{ row.name }} · {{ row.fullName }}</span>
              </template>
            </el-table-column>
            <el-table-column label="上卦/下卦" width="100" align="center">
              <template #default="{ row }">{{ row.upperTrigram }}/{{ row.lowerTrigram }}</template>
            </el-table-column>
            <el-table-column label="关键词" width="160" prop="keywords" show-overflow-tooltip />
            <el-table-column label="卦意解读" min-width="260" prop="interpretation" show-overflow-tooltip />
            <el-table-column label="操作" width="72" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openHexEdit(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="玄武灵签" name="fortune">
          <div class="toolbar">
            <span class="tip-line">小程序“玄武解签”使用，共 36 支签，支持编辑签题、签等、签诗、解曰与建议。</span>
          </div>
          <el-table v-loading="loadingFortune" :data="fortuneSigns" border max-height="620">
            <el-table-column label="签号" width="70" align="center">
              <template #default="{ row }">第{{ row.signNo }}签</template>
            </el-table-column>
            <el-table-column label="签题" width="120" prop="title" />
            <el-table-column label="签等" width="90" align="center" prop="level" />
            <el-table-column label="典故" width="120" prop="story" show-overflow-tooltip />
            <el-table-column label="签诗" min-width="220" prop="poem" show-overflow-tooltip />
            <el-table-column label="解曰" min-width="240" prop="meaning" show-overflow-tooltip />
            <el-table-column label="操作" width="72" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openFortuneEdit(row)">编辑</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>

        <el-tab-pane label="周公解梦" name="dream">
          <div class="toolbar">
            <el-button type="primary" @click="openDreamCreate">新增梦象词条</el-button>
            <span class="tip-line">共 {{ dreamEntries.length }} 条，用于小程序“周公解梦”关键词匹配。</span>
          </div>
          <el-table v-loading="loadingDream" :data="dreamEntries" border max-height="620">
            <el-table-column label="关键词" width="110" prop="keyword" />
            <el-table-column label="分类" width="80" align="center" prop="category" />
            <el-table-column label="吉凶" width="70" align="center">
              <template #default="{ row }">
                <el-tag :type="row.luck === '吉' ? 'success' : row.luck === '凶' ? 'danger' : 'info'" size="small">
                  {{ row.luck }}
                </el-tag>
              </template>
            </el-table-column>
            <el-table-column label="标题" width="140" prop="title" />
            <el-table-column label="别名" min-width="180" prop="aliases" show-overflow-tooltip />
            <el-table-column label="排序" width="70" align="center" prop="sort" />
            <el-table-column label="状态" width="80" align="center">
              <template #default="{ row }">
                <el-tag :type="row.status ? 'success' : 'info'" size="small">{{ row.status ? '启用' : '下架' }}</el-tag>
              </template>
            </el-table-column>
            <el-table-column label="操作" width="130" align="center">
              <template #default="{ row }">
                <el-button link type="primary" @click="openDreamEdit(row)">编辑</el-button>
                <el-button link type="danger" @click="removeDream(row)">删除</el-button>
              </template>
            </el-table-column>
          </el-table>
        </el-tab-pane>
      </el-tabs>
    </el-card>

    <el-drawer v-model="drawerVisible" title="占卜记录详情" size="760px">
      <div v-loading="drawerLoading">
        <template v-if="recordDetail">
          <div class="detail-head">
            <div class="user-main">{{ recordDetail.nickname }} · {{ recordDetail.categoryText }}</div>
            <div class="user-sub">
              {{ recordDetail.title }} · {{ formatDateTime(recordDetail.createdAt) }}
            </div>
            <div v-if="recordDetail.question" class="user-sub">问题：{{ recordDetail.question }}</div>
          </div>
          <pre class="json-view">{{ JSON.stringify(recordDetail.result, null, 2) }}</pre>
        </template>
      </div>
    </el-drawer>

    <el-dialog v-model="tarotDialog" :title="`编辑塔罗牌 · ${tarotForm.nameCn}`" width="640px">
      <el-form label-width="96px">
        <el-form-item label="核心关键词">
          <el-input v-model="tarotForm.keyword" maxlength="100" />
        </el-form-item>
        <el-form-item label="正位关键词">
          <el-input v-model="tarotForm.keywordsUpright" maxlength="200" />
        </el-form-item>
        <el-form-item label="正位解释">
          <el-input v-model="tarotForm.meaningUpright" type="textarea" :rows="3" maxlength="5000" />
        </el-form-item>
        <el-form-item label="逆位解释">
          <el-input v-model="tarotForm.meaningReversed" type="textarea" :rows="3" maxlength="5000" />
        </el-form-item>
        <el-form-item label="元素">
          <el-input v-model="tarotForm.element" maxlength="20" />
        </el-form-item>
        <el-form-item label="占星对应">
          <el-input v-model="tarotForm.astrology" maxlength="50" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="tarotDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingTarot" @click="submitTarot">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="spreadDialog" :title="spreadForm.isEdit ? '编辑牌阵' : '新建牌阵'" width="560px">
      <el-form label-width="90px">
        <el-form-item label="牌阵编码" required>
          <el-input v-model="spreadForm.code" :disabled="spreadForm.isEdit" maxlength="30" placeholder="英文小写，如 daily" />
        </el-form-item>
        <el-form-item label="牌阵名称" required>
          <el-input v-model="spreadForm.name" maxlength="50" />
        </el-form-item>
        <el-form-item label="牌位名称" required>
          <el-input
            v-model="spreadForm.positionsText"
            type="textarea"
            :rows="4"
            placeholder="每行一个牌位，或用逗号分隔，如：过去、现在、未来"
          />
        </el-form-item>
        <el-form-item label="说明">
          <el-input v-model="spreadForm.description" type="textarea" :rows="2" maxlength="500" />
        </el-form-item>
        <el-form-item label="启用">
          <el-switch v-model="spreadForm.enabled" />
        </el-form-item>
        <el-form-item label="排序">
          <el-input-number v-model="spreadForm.sort" :min="0" :max="99999" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="spreadDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingSpread" @click="submitSpread">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="signDialog" :title="`编辑星座 · ${signForm.nameCn}`" width="720px">
      <el-form label-width="90px">
        <div class="form-row">
          <el-form-item label="名称" required>
            <el-input v-model="signForm.nameCn" maxlength="20" />
          </el-form-item>
          <el-form-item label="日期">
            <el-input v-model="signForm.dates" maxlength="30" />
          </el-form-item>
          <el-form-item label="元素">
            <el-input v-model="signForm.element" maxlength="20" />
          </el-form-item>
          <el-form-item label="模式">
            <el-input v-model="signForm.modality" maxlength="20" />
          </el-form-item>
        </div>
        <el-form-item label="关键词">
          <el-input v-model="signForm.keywords" maxlength="200" />
        </el-form-item>
        <el-form-item label="简介">
          <el-input v-model="signForm.description" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <el-form-item label="性格">
          <el-input v-model="signForm.personality" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <el-form-item label="恋爱">
          <el-input v-model="signForm.love" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <el-form-item label="事业">
          <el-input v-model="signForm.career" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <el-form-item label="配对">
          <el-input v-model="signForm.compatibility" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="signDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingSign" @click="submitSign">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="astroDialog" title="编辑占星释义" width="600px">
      <el-form label-width="90px">
        <el-form-item label="名称" required>
          <el-input v-model="astroForm.title" maxlength="30" />
        </el-form-item>
        <template v-if="astroForm.type !== 'aspect'">
          <el-form-item label="关键词">
            <el-input v-model="astroForm.keywords" maxlength="200" />
          </el-form-item>
        </template>
        <template v-if="astroForm.type === 'planet'">
          <el-form-item label="排序">
            <el-input-number v-model="astroForm.extra" :min="0" :max="9999" />
          </el-form-item>
        </template>
        <template v-if="astroForm.type === 'aspect'">
          <el-form-item label="性质">
            <el-input v-model="astroForm.nature" maxlength="20" />
          </el-form-item>
          <el-form-item label="容许度">
            <el-input-number v-model="astroForm.orb" :min="1" :max="15" />
          </el-form-item>
        </template>
        <el-form-item label="释义">
          <el-input v-model="astroForm.description" type="textarea" :rows="4" maxlength="5000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="astroDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingAstro" @click="submitAstro">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="hexDialog" :title="`编辑卦象 · 第${hexForm.seq}卦`" width="640px">
      <el-form label-width="90px">
        <el-form-item label="卦名" required>
          <el-input v-model="hexForm.name" maxlength="20" />
        </el-form-item>
        <el-form-item label="全名" required>
          <el-input v-model="hexForm.fullName" maxlength="50" />
        </el-form-item>
        <el-form-item label="关键词">
          <el-input v-model="hexForm.keywords" maxlength="100" />
        </el-form-item>
        <el-form-item label="卦意解读">
          <el-input v-model="hexForm.interpretation" type="textarea" :rows="4" maxlength="5000" />
        </el-form-item>
        <el-form-item label="建议">
          <el-input v-model="hexForm.advice" type="textarea" :rows="3" maxlength="5000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="hexDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingHex" @click="submitHex">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="cultureDialog" :title="cultureForm.isEdit ? '编辑文化内容' : '新建文化内容'" width="700px">
      <el-form label-width="80px">
        <div class="form-row">
          <el-form-item label="分类">
            <el-input v-model="cultureForm.category" maxlength="30" placeholder="如：元素对照 / 体系比较" />
          </el-form-item>
          <el-form-item label="排序">
            <el-input-number v-model="cultureForm.sort" :min="0" :max="99999" controls-position="right" />
          </el-form-item>
          <el-form-item label="状态">
            <el-switch v-model="cultureForm.status" active-text="启用" inactive-text="下架" />
          </el-form-item>
        </div>
        <el-form-item label="标题" required>
          <el-input v-model="cultureForm.title" maxlength="100" show-word-limit />
        </el-form-item>
        <el-form-item label="副标题">
          <el-input v-model="cultureForm.subtitle" maxlength="200" show-word-limit />
        </el-form-item>
        <el-form-item label="正文" required>
          <el-input v-model="cultureForm.content" type="textarea" :rows="8" maxlength="10000" show-word-limit />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="cultureDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingCulture" @click="submitCulture">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="fortuneDialog" :title="`编辑签文 · 第${fortuneForm.signNo}签`" width="680px">
      <el-form label-width="90px">
        <div class="form-row">
          <el-form-item label="签题" required>
            <el-input v-model="fortuneForm.title" maxlength="50" />
          </el-form-item>
          <el-form-item label="签等" required>
            <el-select v-model="fortuneForm.level" style="width: 100%">
              <el-option label="上上签" value="上上签" />
              <el-option label="上签" value="上签" />
              <el-option label="中签" value="中签" />
              <el-option label="下签" value="下签" />
            </el-select>
          </el-form-item>
        </div>
        <div class="form-row">
          <el-form-item label="典故">
            <el-input v-model="fortuneForm.story" maxlength="100" />
          </el-form-item>
          <el-form-item label="关键词">
            <el-input v-model="fortuneForm.keywords" maxlength="200" />
          </el-form-item>
        </div>
        <el-form-item label="签诗" required>
          <el-input v-model="fortuneForm.poem" type="textarea" :rows="4" maxlength="2000" placeholder="每行一句，共四句" />
        </el-form-item>
        <el-form-item label="解曰" required>
          <el-input v-model="fortuneForm.meaning" type="textarea" :rows="3" maxlength="5000" />
        </el-form-item>
        <el-form-item label="断曰/建议">
          <el-input v-model="fortuneForm.advice" type="textarea" :rows="3" maxlength="5000" />
        </el-form-item>
      </el-form>
      <template #footer>
        <el-button @click="fortuneDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingFortune" @click="submitFortune">保存</el-button>
      </template>
    </el-dialog>

    <el-dialog v-model="dreamDialog" :title="dreamForm.isEdit ? '编辑梦象词条' : '新增梦象词条'" width="700px">
      <el-form label-width="96px">
        <div class="form-row">
          <el-form-item label="关键词" required>
            <el-input v-model="dreamForm.keyword" maxlength="50" placeholder="如：蛇" />
          </el-form-item>
          <el-form-item label="标题" required>
            <el-input v-model="dreamForm.title" maxlength="100" placeholder="如：梦见蛇" />
          </el-form-item>
        </div>
        <div class="form-row">
          <el-form-item label="分类">
            <el-select v-model="dreamForm.category" filterable allow-create default-first-option style="width: 100%">
              <el-option label="动物" value="动物" />
              <el-option label="自然" value="自然" />
              <el-option label="身体" value="身体" />
              <el-option label="事件" value="事件" />
              <el-option label="人物" value="人物" />
              <el-option label="场所" value="场所" />
              <el-option label="物品" value="物品" />
              <el-option label="其他" value="其他" />
            </el-select>
          </el-form-item>
          <el-form-item label="吉凶">
            <el-select v-model="dreamForm.luck" style="width: 100%">
              <el-option label="吉" value="吉" />
              <el-option label="平" value="平" />
              <el-option label="凶" value="凶" />
            </el-select>
          </el-form-item>
        </div>
        <el-form-item label="别名">
          <el-input v-model="dreamForm.aliases" maxlength="500" placeholder="多个别名用逗号分隔，如：小蛇,蟒蛇,被蛇咬" />
        </el-form-item>
        <el-form-item label="传统解梦" required>
          <el-input v-model="dreamForm.traditional" type="textarea" :rows="3" maxlength="5000" />
        </el-form-item>
        <el-form-item label="心理视角" required>
          <el-input v-model="dreamForm.psychology" type="textarea" :rows="3" maxlength="5000" />
        </el-form-item>
        <el-form-item label="温馨提醒">
          <el-input v-model="dreamForm.advice" type="textarea" :rows="2" maxlength="5000" />
        </el-form-item>
        <div class="form-row">
          <el-form-item label="排序">
            <el-input-number v-model="dreamForm.sort" :min="0" :max="99999" controls-position="right" />
          </el-form-item>
          <el-form-item label="状态">
            <el-switch v-model="dreamForm.status" active-text="启用" inactive-text="下架" />
          </el-form-item>
        </div>
      </el-form>
      <template #footer>
        <el-button @click="dreamDialog = false">取消</el-button>
        <el-button type="primary" :loading="savingDream" @click="submitDream">保存</el-button>
      </template>
    </el-dialog>
  </div>
</template>

<style scoped>
.divination-page {
  margin: -20px -20px -20px;
  padding: 20px 20px 24px;
  min-height: calc(100vh - 60px);
  box-sizing: border-box;
  background: #f7f8fa;
}
.stats-row {
  display: flex;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 14px;
}
.filter {
  margin-bottom: 4px;
}
.pagination {
  margin-top: 16px;
  justify-content: flex-end;
}
.toolbar {
  margin-bottom: 12px;
}
.tip-line {
  margin-bottom: 12px;
  color: #909399;
  font-size: 13px;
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
.hex-symbol {
  font-size: 20px;
  margin-right: 6px;
  vertical-align: middle;
}
.detail-head {
  padding: 14px 16px;
  border-radius: 10px;
  background: #f7f8fa;
  margin-bottom: 14px;
}
.json-view {
  margin: 0;
  padding: 16px;
  border-radius: 10px;
  background: #1f2430;
  color: #e6e6e6;
  font-size: 12px;
  line-height: 1.6;
  white-space: pre-wrap;
  word-break: break-word;
}
.form-row {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 0 12px;
}

.stats-panel {
  min-height: 200px;
}
.stat-cards {
  display: grid;
  grid-template-columns: repeat(4, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 16px;
}
.stat-card {
  padding: 18px 20px;
  border-radius: 14px;
  color: #4a3b34;
}
.stat-card.total { background: linear-gradient(135deg, #f3edff, #e4d9fb); }
.stat-card.users { background: linear-gradient(135deg, #eaf4ff, #d7e9ff); }
.stat-card.today { background: linear-gradient(135deg, #fff1e6, #ffe0cc); }
.stat-card.content { background: linear-gradient(135deg, #eaf8f1, #d4f0e2); }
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
.stats-grid {
  display: grid;
  grid-template-columns: repeat(2, minmax(0, 1fr));
  gap: 14px;
  margin-bottom: 14px;
}
.stats-box {
  padding: 16px 18px;
  border-radius: 14px;
  background: #fafbfc;
  border: 1px solid #eef1f5;
}
.box-title {
  margin-bottom: 12px;
  font-size: 15px;
  font-weight: 600;
  color: #4a3b34;
}
.sub-title {
  margin-top: 18px;
}
.trend-list {
  display: flex;
  flex-direction: column;
  gap: 10px;
}
.trend-row {
  display: flex;
  align-items: center;
  gap: 10px;
  font-size: 12px;
  color: #7a6a60;
}
.trend-date {
  width: 48px;
}
.trend-track {
  flex: 1;
  height: 10px;
  border-radius: 999px;
  background: #eef1f5;
  overflow: hidden;
}
.trend-fill {
  height: 100%;
  border-radius: 999px;
  background: linear-gradient(90deg, #b49af0, #f0c66f);
}
.trend-count {
  width: 28px;
  text-align: right;
}
.rank-row {
  display: flex;
  align-items: center;
  gap: 10px;
  padding: 8px 0;
  border-bottom: 1px solid #f0f2f5;
  font-size: 13px;
  color: #5b4b40;
}
.rank-row:last-child {
  border-bottom: none;
}
.rank-index {
  width: 20px;
  color: #c58a3a;
  font-weight: 700;
}
.rank-name {
  flex: 1;
  min-width: 0;
  overflow: hidden;
  text-overflow: ellipsis;
  white-space: nowrap;
}
.rank-count {
  color: #909399;
  font-size: 12px;
}
.content-counts {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-top: 14px;
}
.content-counts span {
  padding: 4px 10px;
  border-radius: 999px;
  background: #f3f0fb;
  color: #6f5aa8;
  font-size: 12px;
}
.toolbar .tip-line {
  margin-left: 12px;
  display: inline;
}
</style>
