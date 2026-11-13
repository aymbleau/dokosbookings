<script setup lang="ts">
import { injectEditHandle } from "@/composables/editBoundary";

const handle = injectEditHandle();
</script>

<template>
  <BButton
    v-if="handle.editable && !handle.inEditMode"
    leading-icon="edit"
    theme="blue"
    variant="ghost"
    @click="handle.setEditMode(true)"
  >
    <slot>
      {{ __('Edit') }}
    </slot>
  </BButton>
</template>
