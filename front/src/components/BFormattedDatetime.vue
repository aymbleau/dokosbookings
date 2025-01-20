<script setup lang="ts">
import { formatDateTime, formatTime } from "@/composables/datetime";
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
  <span v-if="!date">le <i>date inconnue</i></span>
  <span :title="formatDateTime(date)" v-else-if="isToday">aujourd'hui à {{ formatTime(date) }}</span>
  <template v-else>le {{ formatDateTime(date) }}</template>
</template>
