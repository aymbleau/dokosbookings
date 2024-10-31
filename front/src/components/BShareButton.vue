<script setup>
import { computed } from 'vue';

const hasClipApi = computed(() => typeof navigator != 'undefined' && (navigator?.share || navigator?.clipboard))
async function click() {
  if (navigator.share) {
    await navigator.share({
      title: document.title,
      url: document.location.href,
      text: "Lorem ipsum",
    });
  } else {
    await navigator.clipboard?.writeText(document.location.href);
    $toast("Copié dans le presse-papiers");
  }
}
</script>

<template>
  <BButton v-if="hasClipApi" @click="click" theme="orange" variant="soft" leading-icon="share">Partager</BButton>
</template>
