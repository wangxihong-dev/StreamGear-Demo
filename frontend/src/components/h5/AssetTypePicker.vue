<template>
  <van-popup
    :show="show"
    position="bottom"
    round
    teleport="body"
    :style="{ maxHeight: '70%' }"
    @update:show="(v: boolean) => emit('update:show', v)"
  >
    <div class="type-picker">
      <div class="type-picker__title">选择资产类型</div>
      <van-search v-model="keyword" placeholder="搜索类型，如：补光灯" shape="round" @update:model-value="onSearch" />
      <div class="type-picker__list">
        <van-cell
          v-for="t in types"
          :key="t.dict_id"
          :title="t.type_name"
          clickable
          :class="{ 'type-picker__on': t.type_name === modelValue }"
          @click="pick(t.type_name)"
        >
          <template #right-icon>
            <van-icon v-if="t.type_name === modelValue" name="success" color="#07c160" />
          </template>
        </van-cell>
        <van-cell v-if="!loading && keyword && !types.some((t) => t.type_name === keyword.trim())" clickable @click="useCustom">
          <template #title>
            <span class="type-picker__custom">＋ 新增类型「{{ keyword.trim() }}」</span>
          </template>
        </van-cell>
        <van-cell v-if="!loading && !keyword && !customMode" clickable @click="customMode = true">
          <template #title>
            <span class="type-picker__custom">其他 / 手动输入类型</span>
          </template>
        </van-cell>
        <van-cell v-if="customMode">
          <van-field
            v-model="customName"
            placeholder="输入新类型名称"
            label="新类型"
            class="type-picker__field"
          >
            <template #button>
              <van-button size="small" type="primary" round @click="saveCustom(customName.trim())">确定</van-button>
            </template>
          </van-field>
        </van-cell>
        <div v-if="loading" class="type-picker__loading">加载中…</div>
        <div v-else-if="!types.length && !keyword" class="type-picker__loading">暂无类型</div>
      </div>
      <div class="type-picker__bar">
        <van-button block round @click="emit('update:show', false)">取消</van-button>
      </div>
    </div>
  </van-popup>
</template>

<script setup lang="ts">
import { ref, watch } from 'vue'
import { showToast } from 'vant'
import { searchAssetTypes, createAssetType } from '../../api/assetTypes'
import type { AssetTypeItem } from '../../api/types'
import { useIdentityStore } from '../../stores/identity'
import { debounce } from '../../utils/format'

const props = defineProps<{ show: boolean; modelValue: string }>()
const emit = defineEmits<{
  (e: 'update:show', v: boolean): void
  (e: 'confirm', typeName: string): void
}>()

const identity = useIdentityStore()
const keyword = ref('')
const types = ref<AssetTypeItem[]>([])
const loading = ref(false)
const customMode = ref(false)
const customName = ref('')

async function load(kw = '') {
  loading.value = true
  try {
    const res = await searchAssetTypes({ keyword: kw, enabled_only: 1 })
    types.value = res.items
  } finally {
    loading.value = false
  }
}

const onSearch = debounce((v: string) => load(v.trim()), 250)

watch(
  () => props.show,
  (v) => {
    if (v) {
      keyword.value = ''
      customMode.value = false
      customName.value = ''
      load('')
    }
  },
)

function pick(name: string) {
  emit('confirm', name)
  emit('update:show', false)
}

/** 手填新类型：先沉淀字典（11.2），再回填 */
async function useCustom() {
  const name = keyword.value.trim()
  if (!name) return
  await saveCustom(name)
}

async function saveCustom(name: string) {
  const trimmed = name.trim()
  if (!trimmed) {
    showToast('请输入类型名称')
    return
  }
  try {
    await createAssetType({
      type_name: trimmed,
      created_by_name: identity.name || '现场',
    })
    showToast('已新增类型')
  } catch {
    // 即使沉淀失败也允许回填，保存记录时后端会再兜底沉淀
  }
  pick(trimmed)
}
</script>

<style scoped lang="scss">
.type-picker {
  display: flex;
  flex-direction: column;

  &__title {
    text-align: center;
    font-size: 16px;
    font-weight: 600;
    padding: 14px 0 4px;
  }

  &__list {
    flex: 1;
    overflow-y: auto;
    min-height: 120px;
  }

  &__on {
    color: #07c160;
    font-weight: 600;
  }

  &__custom {
    color: #1989fa;
  }

  &__loading {
    text-align: center;
    color: #969799;
    padding: 20px 0;
  }

  &__bar {
    padding: 10px 16px calc(10px + env(safe-area-inset-bottom));
  }
}
</style>
