<script setup lang="ts">
import { toRef } from "vue";

const props = withDefaults(defineProps<{ childSize?: string }>(), {
  childSize: "250px",
});
const childSize = toRef(props, "childSize");
</script>

<template>
  <div class="gap-2 BLayoutBasicGrid">
    <slot></slot>
  </div>
</template>

<style>
.BLayoutBasicGrid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(v-bind("childSize"), 1fr));
}
</style>
