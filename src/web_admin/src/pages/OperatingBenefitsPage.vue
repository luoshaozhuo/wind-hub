<script setup lang="ts">
import WorkspacePlaceholderPage from './WorkspacePlaceholderPage.vue'
defineProps<{ title: string; description: string }>()
defineEmits<{ explore: [] }>()
</script>
<template>
  <WorkspacePlaceholderPage
    :title="title"
    :description="description"
    empty-message="尚未接入运营效益数据"
    action="查看历史与实时数据"
    @open="$emit('explore')"
  />
</template>
