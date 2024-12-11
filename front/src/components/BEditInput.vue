<script setup lang="ts">
import {
  injectEditHandle,
  useSetValueResource,
} from "@/composables/editBoundary";
import { Resource } from "@/types";
import { watchImmediate } from "@vueuse/core";
import { createResource, Tooltip as FTooltip } from "frappe-ui";
import { computed, toRef } from "vue";
import BButton from "./BButton.vue";
import InputAutosize from "./InputAutosize.vue";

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
    class="inline-flex items-center gap-2"
    :class="direction == 'block' && 'flex-col !items-start'"
    @submit.prevent="set({ [fieldname]: vModel })"
  >
    <slot name="input" :value="vModel" @change="vModel = $event">
      <InputAutosize v-model="vModel" :placeholder="placeholder" autofocus />
    </slot>
    <div class="inline-flex items-center gap-2">
      <FTooltip text="Annuler la modification" class="!gap-0">
        <BButton
          type="button"
          variant="soft"
          theme="red"
          title="Annuler la modification"
          trailing-icon="x"
          @click="
            vModel = initialValue;
            open = false;
          "
          :loading="loading"
        >
          <template v-if="direction == 'block'"> Annuler </template>
        </BButton>
      </FTooltip>
      <FTooltip text="Enregistrer cette modification" class="!gap-0">
        <BButton
          type="submit"
          variant="soft"
          theme="green"
          title="Enregistrer cette modification"
          trailing-icon="check"
          :loading="loading"
        >
          <template v-if="direction == 'block'"> Enregistrer </template>
        </BButton>
      </FTooltip>
    </div>
  </form>
</template>
