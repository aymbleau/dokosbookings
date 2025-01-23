<script setup lang="ts">
import { injectEditHandle } from "@/composables/editBoundary";

const handle = injectEditHandle();
</script>

<template>
  <BButton
    v-if="handle.editable && handle.inEditMode"
    :disabled="handle.loading"
    leading-icon="delete"
    theme="red"
    variant="soft"
    @click="handle.reset()"
  >
    <slot>
      Annuler les modifications
    </slot>
  </BButton>
</template>
