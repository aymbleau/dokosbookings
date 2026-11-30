<script setup lang="ts">
import { BButton, BHeaderActions, BInput, BLayoutGrid } from "@/dokos-ui";
import BCheckbox from "@/dokos-ui/components/inputs/BCheckbox.vue";
import { Resource } from "@/types";
import { watchImmediate } from "@vueuse/core";
import { createResource, FormControl } from "frappe-ui";
import { computed, ref, toRaw } from "vue";

const props = defineProps<{
  url: string;
  params?: any;
  includeParams?: boolean;
  childSize?: string;
}>();
const emits = defineEmits<{
  saved: [any];
}>();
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
      onError(err) {
        /* prevent default error handling (createToast) */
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
              data: toRaw(state.value),
            };
          } else {
            return structuredClone(toRaw(state.value));
          }
        },
        onSuccess(value) {
          if (value) {
            state.value = value;
          }
        }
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
  emits("saved", state.value);
}

const FIELD_TYPES_MAPPING = {
  Data: "text",
  Text: "textarea",
  Date: "date",
  Select: "select",
  Hidden: "hidden",
  Email: "email",
  "Text Editor": "texteditor"
} as const;

const fields = computed(() => getter.value?.data?.form?.fields);
const buttonLabels = computed(() => getter.value?.data?.form?.buttons);
const docIsReadonly = computed(() => !!getter.value?.data?.form?.read_only);

watchImmediate(
  () => state.value && fields.value,
  () => {
    if (!state.value || !fields.value) return;
    for (const df of fields.value) {
      if (
        df.default &&
        df.fieldname &&
        (state.value[df.fieldname] == null || state.value[df.fieldname] === "")
      ) {
        state.value[df.fieldname] = df.default;
      }
    }
  },
);

const sections = computed(() => {
  const sections: { df: any; fields: any[] }[] = [];
  const push = () => {
    const o = { df: null, fields: [] };
    sections.push(o);
    return o;
  };
  const last = () => {
    return sections[sections.length - 1] ?? push();
  };
  for (const df of fields.value) {
    if (df.fieldtype == "Section Break") {
      push();
      last().df = df;
    } else if (!df.hidden) {
      last().fields.push(df);
    }
  }
  return sections;
});

// https://tobiasahlin.com/blog/flexbox-break-to-new-row/
</script>

<template>
  <form @submit.prevent="submit()" v-if="fields">
    <slot name="header"></slot>

    <div class="space-y-4">
      <div class="space-y-2" v-for="section in sections">
        <div v-if="section.df">
          <div class="font-bold" v-if="section.df.label">
            {{ section.df.label }}
          </div>
        </div>
        <BLayoutGrid class="gap-x-8 gap-y-4 items-start" :child-size="childSize || '300px'">
          <template v-for="df in section.fields">
            <!-- Same height as a BInput box, so the checkbox lines up with neighbouring inputs rather than their labels -->
            <div
              v-if="df.fieldtype == 'Check'"
              class="self-end flex items-center min-h-[calc(1.5em+0.5rem)]"
            >
              <BCheckbox
                :label="df.label"
                :name="df.fieldname"
                :required="Boolean(df.required)"
                :model-value="Boolean(Number(state[df.fieldname]))"
                @update:model-value="state[df.fieldname] = Number($event)"
                :readonly="Boolean(df.read_only || docIsReadonly)"
              />
            </div>
            <BInput
              v-else
              class="flex-1"
              :type="FIELD_TYPES_MAPPING[df.fieldtype] ?? 'text'"
              :label="df.label"
              :name="df.fieldname"
              :required="Boolean(df.required)"
              :autocomplete="df.autocomplete"
              :options="df.options"
              v-model="state[df.fieldname]"
              :readonly="df.read_only || docIsReadonly"
            />
          </template>
        </BLayoutGrid>
      </div>
    </div>

    <div class="flex gap-2 justify-between items-start flex-row flex-wrap pt-4">
      <div class="flex justify-end items-center gap-2 flex-wrap">
        <BButton
          v-if="setter && !docIsReadonly"
          size="lg"
          type="submit"
          :error="setter.error"
          :loading="setter.loading"
          theme="primary"
          trailing-icon="check"
        >
          {{ buttonLabels.save }}
        </BButton>
        <BButton
          v-if="buttonLabels.reset && !docIsReadonly"
          type="reset"
          variant="soft"
          @click.prevent="reset"
        >
          {{ buttonLabels.reset }}
        </BButton>
      </div>
      <BHeaderActions class="justify-end" v-if="$slots.actions">
        <slot name="actions"></slot>
      </BHeaderActions>
    </div>

    <slot name="footer"></slot>
  </form>
  <slot name="after" :res="getter"></slot>
</template>
