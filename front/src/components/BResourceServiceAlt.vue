<script setup lang="ts">
import { strip } from "@/composables/strip";
import { Dialog as FDialog } from "frappe-ui";
import { BChevron } from "@/dokos-ui";
import { computed, ref } from "vue";

const props = defineProps<{
  label?: string;
  icon?: string;
  description?: string;
}>();

const isRich = computed(() => Boolean(props.description?.trim()));
const title = computed(() => {
  return [props.label, strip(props.description)]
    .map((x) => x?.trim())
    .filter(Boolean)
    .join(" - ");
});

const popup = ref(false);
</script>

<template>
  <component
    :is="isRich ? 'button' : 'div'"
    @click="popup = true"
    class="transition relative border-2 rounded p-2 gap-2 text-black font-medium flex items-center BServiceRow"
    :title="title"
  >
    <div class="flex items-center">
      <BRichIcon v-if="icon" :name="icon" class="size-6" />
    </div>
    <span>{{ label }}</span>
    <BChevron v-if="isRich" :title="__('Click to read more information')" />
  </component>
  <FDialog v-if="isRich" :options="{ title: label }" v-model="popup">
    <template #body-content>
      <div v-html="description" />
    </template>
  </FDialog>
</template>

<style>
.BServiceRow:is(a, button):is(:hover, :focus) {
  @apply shadow-lg;
}
</style>
