<script setup>
import { FeatherIcon } from "frappe-ui"
defineProps(["title"])
</script>

<template>
  <div class="absolute flex items-center inset-0 left-auto" :title="title">
    <span class="sr-only">{{ title }}</span>
    <FeatherIcon name="chevron-right" class="size-6" />
  </div>
</template>
