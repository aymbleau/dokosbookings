<script setup lang="ts">
import { useDroppedCartItems } from "@/composables/useCart";
import { BButton } from "@/dokos-ui";

const droppedItems = useDroppedCartItems();
</script>

<template>
  <div role="status" aria-live="polite">
    <div
      v-if="droppedItems.length"
      class="flex items-start gap-2 rounded-md border border-orange-300 bg-orange-50 p-3 text-sm text-orange-900"
    >
      <div>
        <p class="font-semibold">
          {{ __('Items removed from the cart: not available for the selected venue.') }}
        </p>
        <ul class="list-disc pl-5">
          <li v-for="name in droppedItems" :key="name">{{ name }}</li>
        </ul>
      </div>
      <BButton
        class="ml-auto shrink-0"
        size="xs"
        variant="ghost"
        leading-icon="x"
        :aria-label="__('Close the message')"
        @click="droppedItems = []"
      />
    </div>
  </div>
</template>
