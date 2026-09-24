<script setup lang="ts">
import { BIcon } from "@/dokos-ui";
import feather from "feather-icons";
import { computed } from "vue";

const props = defineProps<{
  icon?: string;
  placeholderIcon: string;
  title: string;
  amount?: string;
  period?: string;
  description?: string;
  notice?: { label: string; tone: "gray" | "orange" | "red" };
}>();

// Desk icon names are not all Feather icons, the only set the portal renders
const iconName = computed(() =>
  props.icon && props.icon in feather.icons ? props.icon : props.placeholderIcon,
);

const NOTICE_TONES = {
  gray: "bg-gray-50 text-gray-600 ring-gray-200",
  orange: "bg-orange-50 text-orange-700 ring-orange-200",
  red: "bg-red-50 text-red-700 ring-red-200",
};
</script>

<template>
  <article
    class="flex flex-wrap items-center gap-x-4 gap-y-3 rounded-lg bg-white p-4 shadow-sm ring-1 ring-gray-200 sm:gap-x-5 sm:p-5"
  >
    <div
      class="flex size-12 shrink-0 items-center justify-center rounded-xl bg-gray-100 text-gray-700 sm:size-14"
    >
      <BIcon :name="iconName" :size="7" />
    </div>

    <div class="min-w-0 flex-1">
      <div class="flex flex-wrap items-center gap-2">
        <h3 class="truncate text-lg font-semibold text-gray-900" :title="title">{{ title }}</h3>
        <span
          v-if="notice"
          class="rounded-full px-2 py-0.5 text-xs font-medium ring-1 ring-inset"
          :class="NOTICE_TONES[notice.tone]"
        >
          {{ notice.label }}
        </span>
      </div>
      <p v-if="amount" class="mt-0.5 text-base text-gray-900 tabular-nums">
        {{ amount }} <span class="text-gray-500">{{ __("incl. tax") }}<template v-if="period"> · {{ period }}</template></span>
      </p>
      <p v-if="description" class="mt-0.5 text-sm text-gray-500">{{ description }}</p>
    </div>

    <div v-if="$slots.default" class="ml-auto flex shrink-0 items-center gap-3">
      <slot />
    </div>
  </article>
</template>
