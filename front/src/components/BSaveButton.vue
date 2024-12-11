<script setup lang="ts">
const saved = defineModel<boolean>("saved");
defineProps<{ noTitle: boolean }>();
</script>

<template>
  <BButton
    @click="saved = !saved"
    :variant="saved ? 'ghost' : 'soft'"
    :leading-icon="saved ? 'heart:fill' : 'heart'"
    theme="pink"
  >
    <span :class="noTitle && 'sr-only'">
      <template v-if="saved">Enregistré</template>
      <template v-else>Enregistrer</template>
    </span>
  </BButton>
</template>
