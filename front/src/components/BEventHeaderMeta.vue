<script setup lang="ts">
import { Badge as FBadge } from "frappe-ui";
import BButton from "./BButton.vue";

defineProps<{
  label: string;
  icon: string;
}>();
</script>

<template>
  <div class="relative group">
    <BButton
      variant="ghost"
      size="lg"
      :leading-icon="icon"
      :title="label"
      v-bind="$attrs"
    >
      <span class="sr-only"> {{ label }} : </span>
      <span class="flex-1 font-semibold">
        <slot />
      </span>
    </BButton>
    <div
      aria-hidden="true"
      class="absolute flex items-center justify-start -top-1 h-0 -left-1 w-0 transition-opacity opacity-0 group-hover:opacity-100 pointer-events-none max-lg:hidden"
    >
      <FBadge variant="solid" class="shadow-lg">{{ label }}</FBadge>
    </div>
  </div>
</template>
