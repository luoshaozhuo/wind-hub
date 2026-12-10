<script setup lang="ts">
defineProps<{ siteId: string; siteName: string }>()
const model = defineModel<string>({ required: true })
defineEmits<{ configure: [] }>()
</script>

<template>
  <el-card v-if="!model" shadow="never" class="site-empty">
    <el-empty description="请选择一个电场">
      <p class="app-body">
        {{
          siteId
            ? '选定后才会加载系统信息和诊断数据。'
            : '尚未配置电场，请先在系统配置中保存电场信息。'
        }}
      </p>
      <el-select v-if="siteId" v-model="model" placeholder="选择电场" aria-label="选择电场">
        <el-option :label="siteName || siteId" :value="siteId" />
      </el-select>
      <el-button v-else type="primary" class="app-primary-action" @click="$emit('configure')"
        >配置电场</el-button
      >
    </el-empty>
  </el-card>
  <div v-else class="site-context app-actions">
    <span class="app-caption">当前电场</span>
    <strong class="app-panel-title">{{ siteName || siteId }}</strong>
    <el-button text size="small" @click="model = ''">取消选择</el-button>
  </div>
</template>

<style scoped>
.site-empty {
  min-width: 0;
}
.site-context {
  flex-wrap: wrap;
  margin-bottom: var(--app-space-3);
}
.site-empty .el-select {
  width: min(100%, var(--app-field-width-lg));
}
</style>
