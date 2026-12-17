<script setup lang="ts">
import { ElMessage } from 'element-plus'
import { ref } from 'vue'

import { uploadScriptClueImage } from '@/api/admin'

const MAX_IMAGES = 3

const props = defineProps<{
  modelValue: string[]
}>()

const emit = defineEmits<{
  (e: 'update:modelValue', value: string[]): void
}>()

const uploading = ref(false)
const urlInput = ref('')

function currentList(): string[] {
  return Array.isArray(props.modelValue) ? props.modelValue : []
}

function beforeUpload(file: File) {
  const allowed = ['image/jpeg', 'image/png', 'image/webp']
  if (!allowed.includes(file.type)) {
    ElMessage.error('线索图片仅支持 JPG/PNG/WebP')
    return false
  }
  if (file.size > 5 * 1024 * 1024) {
    ElMessage.error('线索图片不能超过 5MB')
    return false
  }
  if (currentList().length >= MAX_IMAGES) {
    ElMessage.warning(`每条线索最多 ${MAX_IMAGES} 张图片`)
    return false
  }
  return true
}

async function handleUpload(options: any) {
  const file = options.file as File
  if (currentList().length >= MAX_IMAGES) {
    ElMessage.warning(`每条线索最多 ${MAX_IMAGES} 张图片`)
    options.onError?.(new Error('最多 3 张图片'))
    return
  }
  uploading.value = true
  try {
    const result = await uploadScriptClueImage(file)
    const list = currentList()
    if (list.length < MAX_IMAGES && !list.includes(result.url)) {
      emit('update:modelValue', [...list, result.url])
      ElMessage.success('线索图片已上传')
    }
    options.onSuccess?.(result)
  } catch (error) {
    options.onError?.(error)
  } finally {
    uploading.value = false
  }
}

function removeImage(index: number) {
  const next = [...currentList()]
  next.splice(index, 1)
  emit('update:modelValue', next)
}

function addUrl() {
  const value = urlInput.value.trim()
  if (!value) return
  if (value.length > 500) {
    ElMessage.warning('图片地址不能超过 500 个字符')
    return
  }
  const list = currentList()
  if (list.length >= MAX_IMAGES) {
    ElMessage.warning(`每条线索最多 ${MAX_IMAGES} 张图片`)
    return
  }
  if (list.includes(value)) {
    ElMessage.warning('该图片地址已添加')
    return
  }
  emit('update:modelValue', [...list, value])
  urlInput.value = ''
}
</script>

<template>
  <div class="clue-image-editor">
    <div v-if="currentList().length" class="clue-image-list">
      <div v-for="(url, index) in currentList()" :key="url + index" class="clue-image-item">
        <el-image
          :src="url"
          fit="cover"
          class="clue-image-thumb"
          :preview-src-list="currentList()"
          :initial-index="index"
          preview-teleported
        />
        <el-button class="clue-image-remove" type="danger" size="small" circle @click.stop="removeImage(index)">
          ×
        </el-button>
      </div>
    </div>
    <div v-if="currentList().length < MAX_IMAGES" class="clue-image-actions">
      <el-upload
        :show-file-list="false"
        :before-upload="beforeUpload"
        :http-request="handleUpload"
        accept="image/jpeg,image/png,image/webp"
      >
        <el-button size="small" :loading="uploading">上传图片</el-button>
      </el-upload>
      <div class="clue-image-url-row">
        <el-input
          v-model="urlInput"
          size="small"
          maxlength="500"
          placeholder="或填写图片 URL"
          @keyup.enter="addUrl"
        />
        <el-button size="small" @click="addUrl">添加</el-button>
      </div>
    </div>
    <div class="clue-image-hint">
      最多 {{ MAX_IMAGES }} 张（已配置 {{ currentList().length }}/{{ MAX_IMAGES }}），支持 JPG/PNG/WebP，不超过 5MB
    </div>
  </div>
</template>

<style scoped>
.clue-image-editor {
  width: 100%;
}
.clue-image-list {
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  margin-bottom: 8px;
}
.clue-image-item {
  position: relative;
  width: 64px;
  height: 64px;
}
.clue-image-thumb {
  width: 64px;
  height: 64px;
  border-radius: 6px;
  display: block;
  background: #f5f7fa;
}
.clue-image-remove {
  position: absolute;
  top: -6px;
  right: -6px;
  width: 20px;
  height: 20px;
  min-height: 20px;
  padding: 0;
  line-height: 1;
  font-size: 12px;
}
.clue-image-actions {
  display: flex;
  flex-direction: column;
  gap: 6px;
  align-items: flex-start;
}
.clue-image-url-row {
  width: 100%;
  display: flex;
  gap: 6px;
  align-items: center;
}
.clue-image-hint {
  margin-top: 4px;
  font-size: 12px;
  color: #909399;
  line-height: 1.4;
}
</style>
