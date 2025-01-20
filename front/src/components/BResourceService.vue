<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
  label?: string;
  icon?: string;
  description?: string;
}>();

const isRich = computed(() => Boolean(props.description?.trim()));
</script>

<template>
  <div class="relative p-2 text-black font-medium flex gap-2 self-start">
    <div class="flex items-start">
      <BRichIcon v-if="icon" :name="icon" class="size-6" />
    </div>
    <div class="flex flex-col">
      <div>{{ label }}</div>
      <div class="text-sm" v-if="isRich" v-html="description" />
    </div>
  </div>
</template>
