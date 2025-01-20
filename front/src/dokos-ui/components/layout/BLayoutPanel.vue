<script setup lang="ts">
defineProps<{ width?: string }>();
</script>

<template>
  <div
    :style="{ '--width': width }"
    class="BLayoutPanel relative"
    :class="width ? 'hidden lg:flex flex-shrink-0 lg:w-[--width]' : 'grow-1 w-full'"
  >
    <slot />
  </div>
</template>

<style>
/* border-b lg:border-b-0 lg:border-r border-gray-200 dark:border-gray-800 */
</style>
