<script setup lang="ts">
const saved = defineModel<boolean>("saved");
</script>

<template>
  <BButton
    @click="saved = !saved"
    :variant="saved ? 'ghost' : 'soft'"
    :leading-icon="saved ? 'heart:fill' : 'heart'"
    theme="pink"
  >
    <template v-if="saved">Enregistré</template>
    <template v-else>Enregistrer</template>
  </BButton>
</template>
