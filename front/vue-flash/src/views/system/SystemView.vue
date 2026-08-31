<script setup lang="ts">
import ModulePlaceholder from '@/components/common/ModulePlaceholder.vue'

withDefaults(defineProps<{ title?: string }>(), { title: '系统设置' })
</script>
<template><ModulePlaceholder :title="title" description="个人信息、偏好设置和关于页面将在此模块实现。" /></template>
