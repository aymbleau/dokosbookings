<script setup lang="ts">
import { getColor } from "@/composables/colors";
import { computed } from "vue";

const props = defineProps<{
  theme: string;
}>();

const backgroundColor = computed(() => getColor(props.theme, 100));
const color = computed(() => getColor(props.theme, 900));
</script>

<template>
  <div class="flex items-center gap-2 rounded px-3 p-2" :style="{ backgroundColor, color }">
    <FeatherIcon name="alert-triangle" class="size-6" />
    <div>
      <slot></slot>
    </div>
  </div>
</template>
