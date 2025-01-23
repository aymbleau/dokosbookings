<script setup lang="ts">
import { toRef } from "vue";

const props = withDefaults(defineProps<{ childSize?: string }>(), {
  childSize: "250px",
});
const childSize = toRef(props, "childSize");
</script>

<template>
  <div class="gap-4 BLayoutGrid">
    <slot></slot>
  </div>
</template>

<style>
.BLayoutGrid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(v-bind("childSize"), 1fr));
}
</style>
