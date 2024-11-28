<script setup>
import BIcon from "@/components/BIcon.vue"

defineProps(["href"])
</script>

<template>
  <a :href="href" class="flex gap-2 items-center tabular-nums hover:underline" target="_blank">
    <BIcon name="download" :size="4" class="text-gray-600" />
    <slot />
  </a>
</template>
