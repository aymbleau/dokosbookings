<script setup lang="ts">
import { BHeader2, BIcon } from "@/dokos-ui";

defineProps<{ modes: { name: string; title: string; icon?: string }[] }>();
const selected = defineModel<string>();

// Mode of Payment's "Portal Icon" options, in the portal's Feather set.
const ICONS: Record<string, string> = {
  "Credit Card": "credit-card",
  "Wire Transfer": "send",
  "Bank Draft": "file-text",
  Cash: "dollar-sign",
  Cheque: "edit-3",
  Phone: "smartphone",
  Other: "circle",
};
</script>

<template>
  <section class="space-y-3">
    <fieldset>
      <legend class="contents">
        <BHeader2>{{ __("Payment method") }}</BHeader2>
      </legend>
      <ul class="mt-3 grid gap-2">
        <li v-for="mode in modes" :key="mode.name">
          <label
            class="flex cursor-pointer items-center gap-3 rounded-md border p-3 focus-within:outline focus-within:outline-2 focus-within:outline-offset-2 focus-within:outline-blue-500"
            :class="selected === mode.name ? 'border-[var(--theme-primary,#37f)] border-2' : 'border-gray-300'"
          >
            <input v-model="selected" type="radio" name="mode-of-payment" :value="mode.name" />
            <BIcon v-if="mode.icon && ICONS[mode.icon]" :name="ICONS[mode.icon]" :size="5" class="text-gray-700" />
            <span class="font-semibold">{{ mode.title }}</span>
          </label>
        </li>
      </ul>
    </fieldset>
  </section>
</template>
