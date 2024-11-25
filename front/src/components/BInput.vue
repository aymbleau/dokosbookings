<script setup>
defineProps(["label", "placeholder"]);
const vModel = defineModel();
const id = "input-" + Math.random().toString(36).slice(2, 10);
</script>

<template>
  <div class="space-y-2">
    <label :for="id" class="font-semibold text-sm">
      <span v-if="label">{{ label }}</span>
      <span v-else class="sr-only">{{ placeholder }}</span>
    </label>
    <input :id="id" type="text" v-model="vModel" :placeholder="placeholder" />
  </div>
</template>
