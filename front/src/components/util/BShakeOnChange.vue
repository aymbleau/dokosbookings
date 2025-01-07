<script setup lang="ts">
import BMicroChipGroup from '../BMicroChipGroup.vue';
</script>

<template>
  <div class="flex items-center justify-center relative">
    <slot />
    <BMicroChipGroup :key="Math.random()" class="!items-center !justify-end -mr-4">
      <div class="bg-primary size-2 rounded-full motion-safe:animate-ping" style="animation-iteration-count: 2; animation-fill-mode: forwards;" />
    </BMicroChipGroup>
  </div>
</template>
