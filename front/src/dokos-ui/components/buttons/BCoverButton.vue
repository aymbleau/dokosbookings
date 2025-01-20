<script setup lang="ts">
import BButton from "@/dokos-ui/components/buttons/BButton.vue";

// https://vuejs.org/guide/components/attrs.html
defineOptions({ inheritAttrs: false });

const emits = defineEmits<{ click: [MouseEvent]; }>();
</script>

<template>
  <div
    class="absolute inset-0 rounded-[inherit] overflow-hidden opacity-0 grid"
  >
    <BButton @click="emits('click', $event)" v-bind="$attrs">
      <slot></slot>
    </BButton>
  </div>
</template>
