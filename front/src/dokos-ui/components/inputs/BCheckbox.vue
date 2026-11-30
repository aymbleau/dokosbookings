<script setup lang="ts">
const props = defineProps<{
  label?: string;
  required?: boolean;
  readonly?: boolean;
}>();
const vModel = defineModel<boolean>();
const id = "input-" + Math.random().toString(36).slice(2, 10);
</script>

<template>
  <div class="flex gap-1">
    <input
      type="checkbox"
      class="rounded-sm !text-[inherit]"
      :id="id"
      v-model="vModel"
      v-bind="$attrs"
      :required="required"
      :disabled="readonly"
    />
    <label :for="id" class="font-semibold text-sm" :class="!label && 'sr-only'">
      <span v-if="label">{{ label }}</span>
      <span
        v-if="required"
        aria-label="(Requis)"
        class="text-red-600 select-none"
      >
        &lowast;
      </span>
    </label>
  </div>
</template>

<style>
.shadow-input {
  --input-base-shadow: inset 0 0 0 1px hsl(0, 0%, 70%),
    inset 0 0 36px -32px currentColor;
  box-shadow: var(--input-base-shadow) !important;
}
.shadow-input:is(input, button, select, textarea):read-only {
  cursor: not-allowed;
  --input-base-shadow: inset 0 0 8px -6px currentColor;
}
.shadow-input:focus-visible:not(:read-only) {
  box-shadow:
    inset 0 0 0 1px var(--theme-primary, currentColor),
    0 0 0 1px var(--theme-primary, currentColor) !important;
}
</style>
