<script setup lang="ts">
import { booking_resource_price_t } from "@/types";

withDefaults(defineProps<{
  price: booking_resource_price_t;
  selected?: boolean;
}>(), {
  selected: false,
});
</script>

<template>
  <BButton
    :theme="selected ? 'black' : 'white'"
    :variant="selected ? 'solid' : 'outline'"
    class="relative h-10"
  >
    <template #body>
      <BResourcePriceDisplay :price="price" chevron />
    </template>
  </BButton>
</template>
