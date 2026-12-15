<script setup lang="ts">
import { Search } from '@element-plus/icons-vue'
import { ElMessage } from 'element-plus'
import { computed, nextTick, ref, watch } from 'vue'

interface PickedLocation {
  name: string
  address: string
  latitude: number
  longitude: number
}

const props = withDefaults(
  defineProps<{
    modelValue: boolean
    title?: string
    initialName?: string | null
    initialAddress?: string | null
    initialLatitude?: number | null
    initialLongitude?: number | null
  }>(),
  {
    title: '地图选点',
    initialName: '',
    initialAddress: '',
    initialLatitude: null,
    initialLongitude: null,
  },
)

const emit = defineEmits<{
  'update:modelValue': [value: boolean]
  confirm: [value: PickedLocation]
}>()

const visible = computed({
  get: () => props.modelValue,
  set: (value: boolean) => emit('update:modelValue', value),
})

const mapElement = ref<HTMLDivElement | null>(null)
const keyword = ref('')
const selectedName = ref('')
const selectedAddress = ref('')
const selectedLatitude = ref<number | null>(null)
const selectedLongitude = ref<number | null>(null)
const mapLoading = ref(false)
const searching = ref(false)
const error = ref('')
const mapKey = import.meta.env.VITE_TENCENT_MAP_KEY

let mapApi: any = null
let map: any = null
let marker: any = null
let serviceGeocoder: any = null
let scriptPromise: Promise<any> | null = null
let reverseGeocodeDisabled = false

function resetFromProps() {
  keyword.value = ''
  selectedName.value = props.initialName || ''
  selectedAddress.value = props.initialAddress || ''
  selectedLatitude.value = props.initialLatitude ?? null
  selectedLongitude.value = props.initialLongitude ?? null
  error.value = ''
  reverseGeocodeDisabled = false
}

function sleep(milliseconds: number) {
  return new Promise((resolve) => window.setTimeout(resolve, milliseconds))
}

async function waitForMapApi(timeout = 15000): Promise<any> {
  const startedAt = Date.now()
  while (Date.now() - startedAt < timeout) {
    const current = (window as any).TMap
    if (current?.Map && current?.LatLng && current?.MultiMarker) return current
    await sleep(100)
  }
  throw new Error('腾讯地图 API 初始化超时，请检查 Key 权限和域名白名单')
}

function loadMapScript(): Promise<any> {
  // 使用 GL API：v2 的 bootstrap 使用 document.write，页面加载后动态插入会初始化失败。
  const current = (window as any).TMap
  if (current?.Map && current?.LatLng && current?.MultiMarker) {
    return Promise.resolve(current)
  }
  if (!mapKey) return Promise.reject(new Error('未配置 VITE_TENCENT_MAP_KEY'))
  if (!scriptPromise) {
    scriptPromise = new Promise((resolve, reject) => {
      const script = document.createElement('script')
      script.src = `https://map.qq.com/api/gljs?v=1.exp&libraries=service&key=${encodeURIComponent(mapKey)}`
      script.async = true
      script.onload = () => {
        waitForMapApi().then(resolve).catch(reject)
      }
      script.onerror = () => {
        scriptPromise = null
        reject(new Error('腾讯地图脚本加载失败，请检查网络或 Key 域名白名单'))
      }
      document.head.appendChild(script)
    })
  }
  return scriptPromise
}

function setSelected(
  latitude: number,
  longitude: number,
  name?: string,
  address?: string,
) {
  selectedLatitude.value = latitude
  selectedLongitude.value = longitude
  if (name !== undefined) selectedName.value = name
  if (address !== undefined) selectedAddress.value = address
  if (mapApi && marker && map) {
    const position = new mapApi.LatLng(latitude, longitude)
    marker.setGeometries([{ id: 'picked', position }])
    map.setCenter(position)
  }
}

function jsonpRequest(url: string, params: Record<string, string>): Promise<any> {
  return new Promise((resolve, reject) => {
    if (!mapKey) {
      reject(new Error('未配置腾讯地图 Key'))
      return
    }
    const callbackName = `__tencent_map_${Date.now()}_${Math.floor(Math.random() * 10000)}`
    const script = document.createElement('script')
    const query = new URLSearchParams({
      ...params,
      key: mapKey,
      output: 'jsonp',
      callback: callbackName,
    })
    const cleanup = (timer: number) => {
      window.clearTimeout(timer)
      delete (window as any)[callbackName]
      script.remove()
    }
    const timer = window.setTimeout(() => {
      cleanup(timer)
      reject(new Error('腾讯地图服务请求超时'))
    }, 10000)
    ;(window as any)[callbackName] = (data: any) => {
      cleanup(timer)
      resolve(data)
    }
    script.onerror = () => {
      cleanup(timer)
      reject(new Error('腾讯地图服务请求失败'))
    }
    script.src = `${url}?${query.toString()}`
    document.body.appendChild(script)
  })
}

function applyReverseResult(result: any) {
  const detail = result?.result || result?.detail || result || {}
  const pois = detail.pois || detail.nearPois || []
  const poi = pois[0]
  if (!selectedName.value) {
    selectedName.value =
      poi?.title || poi?.name || detail.formatted_addresses?.recommend || ''
  }
  if (detail.address) {
    selectedAddress.value = detail.address
  } else if (!selectedAddress.value && selectedName.value) {
    selectedAddress.value = selectedName.value
  }
}

async function reverseGeocode(latitude: number, longitude: number) {
  if (reverseGeocodeDisabled) return
  let serviceError: unknown = null
  if (serviceGeocoder && mapApi) {
    try {
      const response = await serviceGeocoder.getAddress({
        location: new mapApi.LatLng(latitude, longitude),
        getPoi: true,
      })
      applyReverseResult(response)
      return
    } catch (err) {
      serviceError = err
    }
  }
  try {
    const data = await jsonpRequest(
      'https://apis.map.qq.com/ws/geocoder/v1/',
      { location: `${latitude},${longitude}`, get_poi: '1' },
    )
    if (data.status !== 0) throw new Error(data.message || '地址解析失败')
    applyReverseResult({ result: data.result || {} })
  } catch (err) {
    reverseGeocodeDisabled = true
    const message =
      err instanceof Error
        ? err.message
        : serviceError instanceof Error
          ? serviceError.message
          : '地址解析失败'
    ElMessage.warning(`无法自动解析地址：${message}，请手动补充`)
  }
}

async function initMap() {
  if (!mapKey) {
    error.value = '未配置腾讯地图 Key，暂时无法地图选点。可以手动填写经纬度。'
    return
  }
  mapLoading.value = true
  error.value = ''
  try {
    mapApi = await loadMapScript()
    await nextTick()
    if (!mapElement.value) return
    const hasPoint =
      selectedLatitude.value !== null && selectedLongitude.value !== null
    const center = new mapApi.LatLng(
      selectedLatitude.value ?? 23.1291,
      selectedLongitude.value ?? 113.2644,
    )
    map = new mapApi.Map(mapElement.value, {
      center,
      zoom: hasPoint ? 16 : 11,
      viewMode: '2D',
    })
    marker = new mapApi.MultiMarker({
      map,
      geometries: hasPoint ? [{ id: 'picked', position: center }] : [],
    })
    serviceGeocoder = mapApi.service?.Geocoder
      ? new mapApi.service.Geocoder()
      : null
    map.on('click', (event: any) => {
      if (!visible.value) return
      const originalTarget = event.originalEvent?.target
      if (
        originalTarget &&
        mapElement.value &&
        !mapElement.value.contains(originalTarget)
      ) {
        return
      }
      const latLng = event.latLng
      const latitude = Number(
        typeof latLng?.getLat === 'function' ? latLng.getLat() : latLng?.lat,
      )
      const longitude = Number(
        typeof latLng?.getLng === 'function' ? latLng.getLng() : latLng?.lng,
      )
      if (!Number.isFinite(latitude) || !Number.isFinite(longitude)) return
      const poi = event.poi || {}
      selectedName.value = poi.name || ''
      selectedAddress.value = poi.address || poi.name || ''
      setSelected(latitude, longitude)
      reverseGeocode(latitude, longitude)
    })
  } catch (err) {
    error.value = err instanceof Error ? err.message : '地图加载失败'
  } finally {
    mapLoading.value = false
  }
}

async function searchPlace() {
  const query = keyword.value.trim()
  if (!query) {
    ElMessage.warning('请输入地点或地址')
    return
  }
  if (!mapApi) {
    ElMessage.warning('地图尚未加载完成')
    return
  }
  searching.value = true
  let serviceError: unknown = null
  try {
    if (serviceGeocoder) {
      try {
        const response = await serviceGeocoder.getLocation({ address: query })
        const location = response?.result?.location
        if (!location) throw new Error('没有找到匹配地点')
        setSelected(
          Number(location.lat),
          Number(location.lng),
          query,
          response?.result?.address || '',
        )
        return
      } catch (err) {
        serviceError = err
      }
    }
    const data = await jsonpRequest(
      'https://apis.map.qq.com/ws/geocoder/v1/',
      { address: query },
    )
    if (data.status !== 0) throw new Error(data.message || '没有找到匹配地点')
    const location = data.result?.location
    if (!location) throw new Error('没有找到匹配地点')
    setSelected(
      Number(location.lat),
      Number(location.lng),
      query,
      data.result?.address || '',
    )
  } catch (err) {
    const message =
      err instanceof Error
        ? err.message
        : serviceError instanceof Error
          ? serviceError.message
          : '没有找到匹配地点'
    ElMessage.warning(`地点搜索失败：${message}，请直接在地图上点击选点`)
  } finally {
    searching.value = false
  }
}

function confirm() {
  if (selectedLatitude.value === null || selectedLongitude.value === null) {
    ElMessage.warning('请在地图上点击选择位置')
    return
  }
  const name = selectedName.value.trim() || selectedAddress.value.trim() || '活动地点'
  emit('confirm', {
    name,
    address: selectedAddress.value.trim(),
    latitude: selectedLatitude.value,
    longitude: selectedLongitude.value,
  })
  visible.value = false
}

watch(
  () => props.modelValue,
  (open) => {
    if (open) {
      resetFromProps()
    } else {
      map = null
      marker = null
      serviceGeocoder = null
    }
  },
)
</script>

<template>
  <el-dialog
    v-model="visible"
    :title="title"
    width="760px"
    append-to-body
    destroy-on-close
    @opened="initMap"
  >
    <div class="picker-toolbar">
      <el-input
        v-model="keyword"
        clearable
        placeholder="输入地点或地址搜索"
        @keyup.enter="searchPlace"
      />
      <el-button type="primary" :loading="searching" @click="searchPlace">
        <el-icon><Search /></el-icon>
        <span>搜索</span>
      </el-button>
    </div>

    <el-alert
      v-if="error"
      :title="error"
      type="warning"
      :closable="false"
      show-icon
    />

    <div v-show="!error" v-loading="mapLoading" ref="mapElement" class="map-canvas"></div>
    <div class="map-tip">点击地图选择位置；搜索不到时可直接点击地图，坐标按 GCJ-02 保存。</div>

    <el-form label-width="82px" class="picked-form">
      <el-form-item label="地点名称">
        <el-input v-model="selectedName" placeholder="点击地图后自动填充，可修改" />
      </el-form-item>
      <el-form-item label="详细地址">
        <el-input v-model="selectedAddress" placeholder="可手动补充详细地址" />
      </el-form-item>
      <el-form-item label="经纬度">
        <span class="coordinate-text">
          {{ selectedLatitude ?? '-' }}, {{ selectedLongitude ?? '-' }}
        </span>
      </el-form-item>
    </el-form>

    <template #footer>
      <div class="picker-footer" @click.stop @mousedown.stop @mouseup.stop>
        <el-button @click.stop="visible = false">取消</el-button>
        <el-button type="primary" @click.stop="confirm">使用该位置</el-button>
      </div>
    </template>
  </el-dialog>
</template>

<style scoped>
.picker-toolbar {
  display: flex;
  gap: 10px;
  margin-bottom: 12px;
}

.map-canvas {
  position: relative;
  width: 100%;
  height: 340px;
  overflow: hidden;
  border: 1px solid #e4e9f0;
  border-radius: 8px;
  background: #f5f8fc;
  isolation: isolate;
}

.map-tip {
  margin: 8px 0 14px;
  color: #8b9098;
  font-size: 12px;
}

.picked-form :deep(.el-form-item) {
  margin-bottom: 12px;
}

.picker-footer {
  position: relative;
  z-index: 2;
  display: flex;
  justify-content: flex-end;
  gap: 8px;
}

.coordinate-text {
  color: #5f646b;
  font-family: ui-monospace, SFMono-Regular, Menlo, Consolas, monospace;
  font-size: 13px;
}
</style>
