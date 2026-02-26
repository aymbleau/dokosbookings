<script setup lang="ts">
import { syncRef, useUrlSearchParams, watchImmediate } from "@vueuse/core";
import { ref, toRef } from "vue";

const props = defineProps<{
  r?: string;
  u?: string;
  d?: string;
}>();

const selectedResource = ref("");
const selectedUom = ref("");
const selectedDate = ref(new Date());
const params = useUrlSearchParams<typeof props>("history");

const SETTER = (reference) => (value) => {
  return (reference.value = value);
};

watchImmediate(toRef(props, "r"), SETTER(selectedResource));
watchImmediate(toRef(props, "u"), SETTER(selectedUom));
watchImmediate(toRef(props, "d"), (val) => {
  selectedDate.value = val ? new Date(val + "T00:00:00") : new Date();
});
syncRef(selectedResource, toRef(params, "r"));
syncRef(selectedUom, toRef(params, "u"));
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BResourceBookingWidget
        v-model:resource="selectedResource"
        v-model:uom="selectedUom"
        v-model:filterStartDate="selectedDate"
      />
    </BLayoutPage>
  </BLayout>
</template>
