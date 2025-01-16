<script setup lang="ts">
import { useLocalStorage } from "@vueuse/core";

// const saved = defineModel<boolean>("saved");
const saved = useLocalStorage("favorite:" + window.location.pathname, false, {
  writeDefaults: false,
});
defineProps<{ noTitle?: boolean }>();
</script>

<template>
  <BButton
    @click="saved = !saved"
    variant="soft"
    :leading-icon="saved ? 'heart#fill' : 'heart'"
    theme="pink"
  >
    <span :class="noTitle && 'sr-only'">
      <template v-if="saved">Enregistré</template>
      <template v-else>
        <slot> Enregistrer </slot>
      </template>
    </span>
  </BButton>
</template>
