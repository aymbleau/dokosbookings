<script setup lang="ts">
import { BButton } from "@/dokos-ui";

defineProps<{ title?: string }>();
const vModel = defineModel<boolean>();
</script>

<template>
  <BButton
    @click="vModel = true"
    theme="blue"
    variant="ghost"
    leading-icon="edit"
  >
    {{ title }}
  </BButton>
</template>
