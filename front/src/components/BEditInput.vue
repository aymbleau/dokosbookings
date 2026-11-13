<script setup lang="ts">
import {
  useSetValueResource
} from "@/composables/editBoundary";
import { watchImmediate } from "@vueuse/core";
import { Tooltip as FTooltip } from "frappe-ui";
import { toRef } from "vue";
import { BButton, BInputAutosize } from "@/dokos-ui";

const props = defineProps<{
  fieldname: string;
  initialValue: string;
  placeholder?: string;
  direction?: "block" | "inline";
}>();
const vModel = defineModel<string>();
const open = defineModel<boolean>("open");

const { set, loading } = useSetValueResource({ open });

watchImmediate(toRef(props, "initialValue"), (x) => (vModel.value = x));
</script>

<template>
  <form
    class="inline-flex items-center gap-2 max-md:flex-col max-md:items-start"
    :class="direction == 'block' && 'flex-col !items-start'"
    @submit.prevent="set({ [fieldname]: vModel })"
  >
    <slot name="input" :value="vModel" @change="vModel = $event">
      <BInputAutosize
        v-model="vModel"
        :placeholder="placeholder"
        autofocus
      />
    </slot>
    <div class="inline-flex items-center gap-2">
      <FTooltip :text="__('Cancel the edit')" class="!gap-0">
        <BButton
          type="button"
          variant="soft"
          theme="red"
          :title="__('Cancel the edit')"
          trailing-icon="x"
          @click="
            vModel = initialValue;
            open = false;
          "
          :loading="loading"
        >
          <template v-if="direction == 'block'"> {{ __('Cancel') }} </template>
        </BButton>
      </FTooltip>
      <FTooltip :text="__('Save this edit')" class="!gap-0">
        <BButton
          type="submit"
          variant="soft"
          theme="green"
          :title="__('Save this edit')"
          trailing-icon="check"
          :loading="loading"
        >
          <template v-if="direction == 'block'"> {{ __('Save') }} </template>
        </BButton>
      </FTooltip>
    </div>
  </form>
</template>
