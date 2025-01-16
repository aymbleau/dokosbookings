<script setup lang="ts">
import { getColor } from "@/composables/colors";
import { computed } from "vue";
import BIcon from "./BIcon.vue";

const props = withDefaults(
  defineProps<{
    theme?: string;
    icon?: string;
  }>(),
  {
    theme: "yellow",
    icon: "alert-triangle",
  },
);

const backgroundColor = computed(() => getColor(props.theme, 100));
const color = computed(() => getColor(props.theme, 900));
</script>

<template>
  <div
    class="flex items-center gap-2 rounded px-3 p-2"
    :style="{ backgroundColor, color }"
  >
    <BIcon :name="icon" class="size-6" />
    <div>
      <slot></slot>
    </div>
  </div>
</template>
