<template>
  <el-dialog
    v-model="visible"
    title="重复编码处理"
    width="480px"
    :close-on-click-modal="false"
    @closed="onClosed"
  >
    <el-alert
      v-if="record"
      type="warning"
      :closable="false"
      show-icon
      class="dup__alert"
      :title="`编号 ${record.asset_no} 与「${record.duplicate_ref_room ?? '—'}」重复`"
    />

    <el-form
      ref="formRef"
      :model="form"
      :rules="rules"
      label-width="84px"
      @submit.prevent
    >
      <el-form-item label="处理状态" prop="dup_handle_status">
        <el-select v-model="form.dup_handle_status" style="width: 100%">
          <el-option label="待处理" value="pending" />
          <el-option label="已改码" value="relabeled" />
          <el-option label="已解决" value="resolved" />
        </el-select>
      </el-form-item>
      <el-form-item label="处理备注">
        <el-input
          v-model="form.dup_handle_remark"
          type="textarea"
          :rows="3"
          placeholder="请填写处理说明（如改码后的新编号）"
        />
      </el-form-item>
      <el-form-item v-if="record?.dup_handle_by_name" label="上次处理">
        <span class="dup__meta">
          {{ record.dup_handle_by_name }} ·
          {{ formatTime(record.dup_handle_at) }}
        </span>
      </el-form-item>
    </el-form>

    <template #footer>
      <el-button @click="visible = false">取消</el-button>
      <el-button type="primary" :loading="saving" @click="onSubmit">
        保存处理
      </el-button>
    </template>
  </el-dialog>
</template>

<script setup lang="ts">
/**
 * F-23 重复编码处理（api-contract 18.3）：
 * 选择 pending/relabeled/resolved、填备注，显示处理人/时间；
 * 仅 status=duplicate_code 记录可处理（入口在非重复记录上隐藏/置灰）。
 */
import { ref, watch } from 'vue'
import { ElMessage, type FormInstance, type FormRules } from 'element-plus'
import { dupHandleRecord } from '@/api/adminRecords'
import { ApiError } from '@/api/http'
import { ErrorCode, type DeviceRecord, type DupHandleStatus } from '@/api/types'
import { formatTime } from '@/utils/format'

const props = defineProps<{
  modelValue: boolean
  record: DeviceRecord | null
}>()
const emit = defineEmits<{
  'update:modelValue': [v: boolean]
  saved: []
}>()

const visible = ref(props.modelValue)
const saving = ref(false)
const formRef = ref<FormInstance>()

const form = ref<{
  dup_handle_status: DupHandleStatus
  dup_handle_remark: string
}>({
  dup_handle_status: 'pending',
  dup_handle_remark: '',
})

const rules: FormRules = {
  dup_handle_status: [
    { required: true, message: '请选择处理状态', trigger: 'change' },
  ],
}

watch(
  () => props.modelValue,
  (v) => {
    visible.value = v
    if (v && props.record) {
      form.value = {
        dup_handle_status: props.record.dup_handle_status ?? 'pending',
        dup_handle_remark: props.record.dup_handle_remark ?? '',
      }
    }
  },
)

watch(visible, (v) => emit('update:modelValue', v))

async function onSubmit() {
  if (!formRef.value || !props.record) return
  const record = props.record
  await formRef.value.validate(async (valid) => {
    if (!valid) return
    saving.value = true
    try {
      await dupHandleRecord(record.record_id, {
        operator_name: '队长',
        dup_handle_status: form.value.dup_handle_status,
        dup_handle_remark: form.value.dup_handle_remark.trim() || undefined,
      })
      ElMessage.success('处理已保存')
      visible.value = false
      emit('saved')
    } catch (e) {
      if (e instanceof ApiError) {
        if (e.code === ErrorCode.STATE_NOT_ALLOWED) {
          ElMessage.error('仅重复编码记录可处理')
        } else {
          ElMessage.error(e.message)
        }
      }
    } finally {
      saving.value = false
    }
  })
}

function onClosed() {
  formRef.value?.resetFields()
}
</script>

<style scoped lang="scss">
.dup__alert {
  margin-bottom: 14px;
}
.dup__meta {
  font-size: 13px;
  color: var(--el-text-color-secondary);
}
</style>
