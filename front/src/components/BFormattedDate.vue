<script setup lang="ts">
import { formatDate } from "@/composables/datetime";
import { computed } from "vue";

const props = defineProps<{ date: Date | null }>();

const isToday = computed(() => {
  const today = new Date();
  const date = props.date;
  return (
    date.getDate() === today.getDate() &&
    date.getMonth() === today.getMonth() &&
    date.getFullYear() === today.getFullYear()
  );
});
</script>

<template>
  <span v-if="!date" v-html="__('on <i>unknown date</i>')" />
  <span :title="formatDate(date)" v-else-if="isToday">{{ __('today') }}</span>
  <template v-else>{{ __('on {0}', [formatDate(date)]) }}</template>
</template>
