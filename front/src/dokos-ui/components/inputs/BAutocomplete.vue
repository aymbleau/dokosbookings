<template>
  <Combobox v-model="vModel" nullable v-bind="$attrs">
    <Popover v-model:show="showOptions" class="w-full">
      <template #target="{ open: openPopover, togglePopover }">
        <slot name="target" v-bind="{ open: openPopover, togglePopover }">
          <div class="w-full">
            <button
              type="button"
              class="flex w-full items-center justify-between focus:outline-none"
              @click="() => togglePopover()"
            >
              <div class="flex items-center">
                <slot name="prefix" />
                <span
                  v-if="vModel"
                  class="overflow-hidden text-ellipsis whitespace-nowrap"
                >
                  {{ displayValue(vModel) }}
                </span>
                <span v-else class="opacity-60">
                  {{ placeholder || "" }}&nbsp;
                </span>
              </div>
              <FeatherIcon
                name="chevron-down"
                class="h-4 w-4 opacity-60"
                aria-hidden="true"
              />
            </button>
          </div>
        </slot>
      </template>
      <template #body="{ isOpen }">
        <div v-show="isOpen">
          <div class="mt-1 rounded-lg bg-white py-1 text-base shadow-2xl">
            <div class="relative px-1.5 pt-0.5">
              <ComboboxInput
                ref="search"
                class="form-input w-full"
                type="text"
                :value="query"
                @change="query = $event.target.value"
                autocomplete="off"
                placeholder="Rechercher…"
              />
              <button
                type="button"
                class="absolute right-1.5 inline-flex h-7 w-7 items-center justify-center"
                @click="vModel = null"
              >
                <FeatherIcon name="x" class="w-4" />
              </button>
            </div>
            <ComboboxOptions
              class="my-1 max-h-[12rem] overflow-y-auto px-1.5"
              static
            >
              <div
                v-for="group in groups"
                v-show="group.items.length > 0"
                :key="group.key"
                class="mt-1.5"
              >
                <div
                  v-if="group.group && !group.hideLabel"
                  class="px-2.5 py-1.5 text-sm font-medium opacity-80"
                >
                  {{ group.group }}
                </div>
                <ComboboxOption
                  v-for="option in group.items"
                  :key="option.value"
                  v-slot="{ active, selected }"
                  as="template"
                  :value="option.value"
                >
                  <li
                    :class="[
                      'flex items-center rounded px-2.5 py-1.5 text-base',
                      { 'bg-gray-100': active },
                    ]"
                  >
                    <slot
                      name="item-prefix"
                      v-bind="{ active, selected, option }"
                    />
                    <slot
                      name="item-label"
                      v-bind="{ active, selected, option }"
                    >
                      {{ option.label }}
                    </slot>
                  </li>
                </ComboboxOption>
              </div>
              <li
                v-if="groups.length == 0"
                class="mt-1.5 rounded-md px-2.5 py-1.5 text-base text-gray-600"
              >
                {{ __("No results") }}
              </li>
            </ComboboxOptions>
          </div>
        </div>
      </template>
    </Popover>
  </Combobox>
</template>

<script setup>
import {
  Combobox,
  ComboboxInput,
  ComboboxOptions,
  ComboboxOption,
} from "@headlessui/vue";
import { Popover, Button, FeatherIcon } from "frappe-ui";
import { ref, computed, useAttrs, useSlots, watch, nextTick } from "vue";

const props = defineProps({
  options: {
    type: Array,
    default: () => [],
  },
  placeholder: {
    type: String,
    default: "",
  },
  disabled: {
    type: Boolean,
    default: false,
  },
  filterable: {
    type: Boolean,
    default: true,
  },
});

const query = ref("");
const showOptions = ref(false);
const search = ref(null);

const vModel = defineModel();

function close() {
  showOptions.value = false;
  query.value = "";
}

watch(vModel, close);

const groups = computed(() => {
  if (!props.options || props.options.length == 0) return [];

  // Handle case where props.options is a string
  let options = props.options;
  if (typeof props.options === 'string') {
    options = props.options
      .split('\n')
      .map(item => item.trim())
      .filter(item => item !== '')
      .map(item => ({ label: item, value: item }));
  }

  let groups = options[0]?.group
    ? options
    : [{ group: "", items: options }];

  return groups
    .map((group, i) => {
      return {
        key: i,
        group: group.group,
        hideLabel: group.hideLabel || false,
        items: props.filterable ? filterOptions(group.items) : group.items,
      };
    })
    .filter((group) => group.items.length > 0);
});

function filterOptions(options) {
  if (!query.value) {
    return options;
  }
  return options.filter((option) => {
    let searchTexts = [option.label, option.value];
    return searchTexts.some((text) =>
      (text || "").toString().toLowerCase().includes(query.value.toLowerCase()),
    );
  });
}

function displayValue(option) {
  if (typeof option === "string") {
    let allOptions = groups.value.flatMap((group) => group.items);
    let selectedOption = allOptions.find((o) => o.value === option);
    return selectedOption?.label || option;
  }
  return option?.label;
}

watch(showOptions, (val) => {
  if (val) {
    nextTick(() => {
      search.value.el.focus();
    });
  }
});
</script>
