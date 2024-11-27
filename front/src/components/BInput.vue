<script setup lang="ts">
defineProps<{
  label?: string;
  placeholder?: string;
  type?: "text" | "date";
}>();
const vModel = defineModel();
const id = "input-" + Math.random().toString(36).slice(2, 10);
</script>

<template>
  <div class="flex flex-col gap-2">
    <label :for="id" class="font-semibold text-sm">
      <span v-if="label">{{ label }}</span>
      <span v-else class="sr-only">{{ placeholder }}</span>
    </label>
    <input
      class="!border-0 shadow-input leading-normal rounded-sm px-2 py-1 font-medium"
      :id="id"
      v-model="vModel"
      :placeholder="placeholder"
      :type="type ?? 'text'"
    />
  </div>
</template>

<style>
.shadow-input {
  --input-base-shadow: inset 0 0 0 1px hsl(0, 0%, 70%),
    inset 0 0 36px -32px currentColor;
  box-shadow: var(--input-base-shadow) !important;
}
.shadow-input:focus-visible {
  box-shadow:
    inset 0 0 0 1px var(--theme-primary, currentColor),
    0 0 0 1px var(--theme-primary, currentColor) !important;
}
</style>
