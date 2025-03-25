<script setup lang="ts">
import { Popover, FeatherIcon } from "frappe-ui";

const props = defineProps({
  content: String,
})
</script>

<template>
  <Popover trigger="hover" :hoverDelay="0.5" placement="right">
    <template #target>
      <FeatherIcon name="help-circle" class="h-4 w-4" />
    </template>
    <template #body-main>
      <div class="p-5" v-html="content" />
  </template>
  </Popover>
</template>
