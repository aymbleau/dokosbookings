<script setup lang="ts">
import { BHeader2 } from "@/dokos-ui";

defineProps<{ modes: { name: string; title: string }[] }>();
const selected = defineModel<string>();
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
            <span class="font-semibold">{{ mode.title }}</span>
          </label>
        </li>
      </ul>
    </fieldset>
  </section>
</template>
