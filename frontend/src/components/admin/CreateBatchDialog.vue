<template>
  <el-dialog
    v-model="visible"
    title="新建批次"
    width="480px"
    :close-on-click-modal="false"
    @closed="onClosed"
  >
    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="84px"
      @submit.prevent
    >
      <el-form-item label="批次类型" prop="batch_type">
        <el-radio-group v-model="form.batch_type" @change="syncAutoName">
          <el-radio value="full_zone">集中盘点</el-radio>
          <el-radio value="daily">日常自查</el-radio>
        </el-radio-group>
      </el-form-item>
      <el-form-item label="批次日期" prop="batch_date">
        <el-date-picker
          v-model="form.batch_date"
          type="date"
          value-format="YYYY-MM-DD"
          :clearable="false"
          :disabled-date="disabledFuture"
          style="width: 100%"
          @change="syncAutoName"
        />
      </el-form-item>
      <el-form-item label="批次名称" prop="batch_name">
        <el-input
          v-model="form.batch_name"
          placeholder="按类型 + 日期自动生成，可修改"
          maxlength="50"
          @input="onNameInput"
        />
      </el-form-item>
    </el-form>
    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSubmit">创建</el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
/**
 * F-02 新建批次弹窗（api-contract 4.5）：
 * 选类型、选日期（默认当天、允许任意日期）、名称按“类型 + 日期”自动生成可改；
 * 同日期同类型已存在时后端返回 4096，由 http.ts 全局处理（可跳转该批次）。
 */
import { computed, ref, watch } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { createBatch } from '@/api/adminBatches'
import type { BatchType } from '@/api/types'

const props = defineProps<{ modelValue: boolean }>()
const emit = defineEmits<{
  'update:modelValue': [v: boolean]
  created: []
}>()

const visible = ref(props.modelValue)
const saving = ref(false)
const formRef = ref<FormInstance>()
const nameTouched = ref(false)

/** 今天（YYYY-MM-DD），用于默认日期 */
function todayDate(): string {
  const d = new Date()
  const mm = String(d.getMonth() + 1).padStart(2, '0')
  const dd = String(d.getDate()).padStart(2, '0')
  return `${d.getFullYear()}-${mm}-${dd}`
}

const form = ref<{
  batch_type: BatchType
  batch_date: string
  batch_name: string
}>({
  batch_type: 'full_zone',
  batch_date: todayDate(),
  batch_name: '',
})

/** 按类型 + 日期生成默认名称（与后端缺省口径一致） */
const autoName = computed(() =>
  form.value.batch_type === 'full_zone'
    ? `${form.value.batch_date} 集中盘点`
    : `${form.value.batch_date} 店长自查`,
)

/** 类型/日期变化且名称未被手动编辑时，同步自动名称 */
function syncAutoName() {
  if (!nameTouched.value) form.value.batch_name = autoName.value
}

function onNameInput() {
  nameTouched.value = true
}

/** 允许选择任意日期（含未来），这里不做限制；保留函数以便统一口径 */
function disabledFuture(_date: Date): boolean {
  return false
}

const rules: FormRules = {
  batch_type: [{ required: true, message: '请选择批次类型', trigger: 'change' }],
  batch_date: [{ required: true, message: '请选择批次日期', trigger: 'change' }],
}

watch(
  () => props.modelValue,
  (v) => {
    visible.value = v
    if (v) {
      // 每次打开重置为默认值
      form.value = {
        batch_type: 'full_zone',
        batch_date: todayDate(),
        batch_name: '',
      }
      nameTouched.value = false
      form.value.batch_name = autoName.value
    }
  },
)

watch(visible, (v) => emit('update:modelValue', v))

async function onSubmit() {
  if (!formRef.value) return
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    saving.value = true
    try {
      const name = form.value.batch_name.trim()
      await createBatch({
        batch_type: form.value.batch_type,
        batch_date: form.value.batch_date,
        batch_name: name && name !== autoName.value ? name : undefined,
        created_by_name: '队长',
      })
      ElMessage.success('批次已创建')
      visible.value = false
      emit('created')
    } catch {
      // 4096 已由全局处理器处理；其余错误由解包层提示
    } finally {
      saving.value = false
    }
  })
}

function onClosed() {
  formRef.value?.resetFields()
  nameTouched.value = false
}
</script>
