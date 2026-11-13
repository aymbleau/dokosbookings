<script setup>
import { computed } from 'vue';

const hasClipApi = computed(() => typeof navigator != 'undefined' && (navigator?.share || navigator?.clipboard))
async function click() {
  if (navigator.share) {
    await navigator.share({
      title: document.title,
      url: document.location.href,
      text: "",
    });
  } else {
    await navigator.clipboard?.writeText(document.location.href);
    $toast(__("Copied to clipboard"));
  }
}
</script>

<template>
  <BButton v-if="hasClipApi" @click="click" theme="orange" variant="soft" leading-icon="share">{{ __("Share") }}</BButton>
</template>
