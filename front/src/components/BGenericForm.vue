<script setup lang="ts">
import { Resource } from "@/types";
import { watchImmediate } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { ref, toRaw } from "vue";
import BHeaderActions from "./BHeaderActions.vue";

const props = defineProps<{
  url: string;
  params?: any;
  includeParams?: boolean;
}>();
const emits = defineEmits<{
  saved: [any];
}>()
const state = ref({});
const getter = ref<Resource<{ form: any; data: any }> | null>(null);
const setter = ref<Resource<unknown> | null>(null);

watchImmediate(
  () => [props.url, props.params],
  ([url, params]) => {
    getter.value = createResource({
      auto: true,
      cache: [url, params],
      url: url,
      makeParams() {
        return params;
      },
    });
  },
);

watchImmediate(
  () => getter.value?.data?.data,
  (updates) => {
    if (updates) {
      state.value = structuredClone(toRaw(updates));
    }
  },
);

watchImmediate(
  () => getter.value?.data?.form?.endpoints?.save,
  (endpoint) => {
    if (endpoint) {
      setter.value = createResource({
        url: endpoint,
        headers: {
          "Content-Type": "application/json; charset=utf-8",
        },
        makeParams() {
          if (props.includeParams) {
            return {
              ...props.params,
              "data": toRaw(state.value),
            };
          } else {
            return structuredClone(toRaw(state.value));
          }
        },
      });
    }
  },
);

async function reset() {
  getter.value?.reload();
}

async function submit() {
  await setter.value?.fetch(undefined);
  getter.value?.reload();
  emits("saved", state.value)
}

const FIELD_TYPES_MAPPING = {
  Data: "text",
  Date: "date",
};

// https://tobiasahlin.com/blog/flexbox-break-to-new-row/
</script>

<template>
  <form @submit.prevent="submit()" v-if="getter?.data?.form?.fields">
    <slot name="header"></slot>

    <div class="flex flex-wrap gap-x-8 gap-y-2">
      <template v-for="df in getter?.data.form.fields">
        <div class="grow-1 basis-full" v-if="df.fieldtype == 'Section Break'">
          {{ df.label }}
        </div>
        <BInput
          v-else
          class="flex-1"
          :type="FIELD_TYPES_MAPPING[df.fieldtype] ?? 'text'"
          :label="df.label"
          :name="df.fieldname"
          :required="df.required"
          v-model="state[df.fieldname]"
        />
      </template>
    </div>

    <div class="flex gap-2 justify-between flex-row-reverse flex-wrap pt-4">
      <div class="flex justify-end gap-2 flex-wrap">
        <BButton type="reset" variant="soft" @click.prevent="reset">
          {{ getter.data.form.buttons.reset }}
        </BButton>
        <BButton
          v-if="setter"
          type="submit"
          :error="setter.error"
          :loading="setter.loading"
          theme="primary"
          trailing-icon="check"
        >
          {{ getter.data.form.buttons.save }}
        </BButton>
      </div>
      <BHeaderActions class="justify-end" v-if="$slots.actions">
        <slot name="actions"></slot>
      </BHeaderActions>
    </div>

    <slot name="footer"></slot>
  </form>
</template>
