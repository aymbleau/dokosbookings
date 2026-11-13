<script setup lang="ts">
import { computed } from "vue";

const props = defineProps<{
  doc: any;
}>();

const href = computed(() => {
  if (
    !props.doc?._perms?.write ||
    !props.doc?.doctype ||
    !props.doc?.name
  ) {
    return;
  }
  return `/app/${slug(props.doc.doctype)}/${props.doc.name}`;
});

function slug(name) {
  return name.toLowerCase().replace(/ /g, "-");
}
</script>

<template>
  <BButton
    v-if="href"
    :href="href"
    theme="yellow"
    variant="soft"
    leading-icon="edit"
  >
    {{ __('Edit') }}
  </BButton>
</template>
