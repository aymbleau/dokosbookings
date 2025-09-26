<script setup lang="ts">
import BAutocomplete from "@/dokos-ui/components/inputs/BAutocomplete.vue";
import BTextEditor from "@/dokos-ui/components/inputs/BTextEditor.vue";

const props = defineProps<{
  label?: string;
  placeholder?: string;
  type?:
    | "text"
    | "date"
    | "textarea"
    | "select"
    | "email"
    | "hidden"
    | "texteditor"
    | "number";
  options?: unknown;
  required?: boolean;
  readonly?: boolean;
}>();
const vModel = defineModel<string>();
const id = "input-" + Math.random().toString(36).slice(2, 10);
</script>

<template>
  <div class="flex flex-col gap-1" v-show="type != 'hidden'">
    <label :for="id" class="font-semibold text-sm" :class="!label && 'sr-only'">
      <span v-if="label">{{ label }}</span>
      <span v-else class="sr-only">{{ placeholder }}</span>
      <span
        v-if="required"
        aria-label="(Requis)"
        class="text-red-600 select-none"
      >
        &lowast;
      </span>
    </label>
    <textarea
      v-if="type == 'textarea'"
      class="!border-0 shadow-input leading-normal rounded-sm px-2 py-1 font-medium"
      :id="id"
      :placeholder="placeholder"
      v-bind="$attrs"
      v-model="vModel"
      :readonly="readonly"
    />
    <BAutocomplete
      v-else-if="type == 'select'"
      class="!border-0 shadow-input leading-normal rounded-sm px-2 py-1 font-medium"
      :id="id"
      :placeholder="placeholder"
      :options="options as any[]"
      v-model="vModel"
    />
    <BTextEditor
      v-else-if="type == 'texteditor'"
      class="!border-0 shadow-input leading-normal rounded-sm px-2 py-1 font-medium"
      :id="id"
      :placeholder="placeholder"
      :options="options as any[]"
      v-model="vModel"
      :readonly="readonly"
    />
    <input
      v-else
      class="!border-0 shadow-input leading-normal rounded-sm px-2 py-1 font-medium"
      :id="id"
      :placeholder="placeholder"
      :type="type ?? 'text'"
      v-model="vModel"
      v-bind="$attrs"
      :readonly="readonly"
    />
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
