<script setup lang="ts">
import { syncRef, useUrlSearchParams, watchImmediate } from "@vueuse/core";
import { ref, toRef } from "vue";

const props = defineProps<{
  r?: string;
  u?: string;
}>();

const selectedResource = ref("");
const selectedUom = ref("");
const params = useUrlSearchParams<typeof props>("history");

const SETTER = (reference) => (value) => {
  return (reference.value = value);
};

watchImmediate(toRef(props, "r"), SETTER(selectedResource));
watchImmediate(toRef(props, "u"), SETTER(selectedUom));
syncRef(selectedResource, toRef(params, "r"));
syncRef(selectedUom, toRef(params, "u"));
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BResourceBookingWidget
        v-model:resource="selectedResource"
        v-model:uom="selectedUom"
      />
    </BLayoutPage>
  </BLayout>
</template>
