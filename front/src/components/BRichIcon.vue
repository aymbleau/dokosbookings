<script setup lang="ts">
import { Icon } from "@iconify/vue";
defineProps<{ name: string }>();
</script>

<template>
  <Icon :icon="`lucide:${name}`" class="size-4" />
</template>
