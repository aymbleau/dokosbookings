<script setup lang="ts">
import { injectEditHandle } from "@/composables/editBoundary";

const handle = injectEditHandle();
</script>

<template>
  <BButton
    v-if="handle.editable && handle.inEditMode"
    :loading="handle.loading"
    trailing-icon="check"
    theme="green"
    variant="soft"
    @click="handle.save()"
  >
    <slot>
      Enregistrer
    </slot>
  </BButton>
</template>
