<script setup lang="ts">
import InputAutosize from "@/components/InputAutosize.vue";
import { useSetValueResource } from "@/composables/editBoundary";
import { watchImmediate } from "@vueuse/core";
import { toRef } from "vue";
import BIcon from "../BIcon.vue";
import BButton from "../BButton.vue";

const props = defineProps<{
  fieldname: string;
  value: string;
  placeholder?: string;
}>();
const vModel = defineModel<string>();
const open = defineModel<boolean>("open");

const { handle, set, loading } = useSetValueResource({ open });

watchImmediate(toRef(props, "value"), (x) => (vModel.value = x));

function blur() {
  set({ [props.fieldname]: vModel.value });
}
</script>

<template>
  <template v-if="!handle?.editable">
    {{ value }}
  </template>
  <template v-else-if="open">
    <InputAutosize
      v-model="vModel"
      :placeholder="placeholder"
      autofocus
      :input-attrs="{ onBlur: blur }"
    />
    &nbsp;
    <BIcon
      v-if="loading"
      name="loader"
      size="size-[0.5em]"
      class="mt-[0.33em] motion-safe:animate-spin"
    />
  </template>
  <template v-else>
    {{ value }}
    <BButton
      theme="blue"
      variant="ghost"
      leading-icon="edit"
      @click="open = true"
    />
  </template>
</template>
