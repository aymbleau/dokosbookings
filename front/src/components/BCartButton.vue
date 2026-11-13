<script setup lang="ts">
import { toggleCart, useCart, useCartOpen } from "@/composables/useCart";
import { BMicroChipGroup, BMicroChip, BButton } from "@/dokos-ui";

// Toggles the checkout rather than navigating: the customer confirms and pays from
// wherever they are, so they never leave the page they were booking on.
const cart = useCart();
const cartOpen = useCartOpen();
</script>

<template>
  <div class="relative">
    <BButton
      variant="soft"
      leading-icon="shopping-cart"
      :aria-label="__('Cart')"
      :aria-expanded="cartOpen"
      @click="toggleCart"
    />
    <BMicroChipGroup v-if="cart?.total_qty" class="pointer-events-none">
      <BMicroChip
        class="bg-red-700 text-white font-extrabold rounded-full tabular-nums"
      >
        {{ cart.total_qty }}
      </BMicroChip>
    </BMicroChipGroup>
  </div>
</template>
