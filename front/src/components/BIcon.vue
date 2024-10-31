<script setup lang="ts">
import { FeatherIcon } from "frappe-ui";
import { computed } from "vue";

const props = defineProps<{
  name: string;
  size: number | string;
}>();

const attributes = computed(() => {
  const sizeClass = typeof props.size == "number" ? `size-${props.size ?? 4}` : props.size;

  if (props.name?.endsWith(":fill")) {
    return {
      name: props.name.slice(0, -5),
      class: [sizeClass, "BIcon--filled"],
    }
  } else {
    return {
      name: props.name,
      class: sizeClass,
    }
  }
})
</script>

<template>
  <FeatherIcon v-bind="attributes" />
</template>

<style>
.BIcon--filled {
  fill: currentColor;
  stroke: transparent;
}
</style>
