<script setup lang="ts">
import { Tooltip as FTooltip } from "frappe-ui";
import BEditButton from "./BEditButton.vue";
import BEditInput from "./BEditInput.vue";
import { injectEditHandle } from "@/composables/editBoundary";

const open = defineModel<boolean>("open");
defineProps<{
  fieldname: string;
  initialValue: string;
  label?: string;
  title?: string;
  direction?: "block" | "inline";
}>();

const handle = injectEditHandle()
</script>

<template>
  <template v-if="open && handle?.editable">
    <BEditInput
      v-model:open="open"
      :placeholder="label"
      :fieldname="fieldname"
      :initial-value="initialValue"
      :direction="direction"
    >
      <template #input="{ value, onChange }" v-if="$slots.input">
        <slot name="input" :value="value" @change="onChange" />
      </template>
    </BEditInput>
  </template>
  <template v-else>
    <div
      class="inline-flex items-start gap-2 max-md:flex-col"
      :class="direction == 'block' && 'flex-col !items-start'"
    >
      <slot name="value" :value="initialValue" f>
        <span>{{ initialValue }}</span>
      </slot>
      <FTooltip v-if="handle?.editable" :text="__('Edit - {0}', [label])" class="!gap-0">
        <BEditButton v-model="open" :title="title" />
      </FTooltip>
    </div>
  </template>
</template>
