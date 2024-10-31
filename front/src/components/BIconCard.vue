<script setup lang="ts">
defineProps<{ icon: string }>();
</script>

<template>
  <div class="flex items-start gap-2">
    <BIcon size="size-6" :name="icon" />
    <div>
      <slot></slot>
    </div>
  </div>
</template>
