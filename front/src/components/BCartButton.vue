<script setup lang="ts">
import { refreshCart, useCart } from "@/composables/useCart";
import { Card as FCard, Popover as FPopover, createResource } from "frappe-ui";

const cart = useCart();

const res = createResource({
  url: "bookings.ui.api.remove_booked_slot",
})
async function removeBookedSlot(item_booking_name: string) {
  await res.fetch({ name: item_booking_name });
  refreshCart();
}
</script>

<template>
  <FPopover>
    <template #target="{togglePopover}">
      <div class="relative">
        <FButton icon="shopping-cart" @click="togglePopover" />
        <BMicroChipGroup v-if="cart?.items?.length" class="pointer-events-none">
          <BMicroChip class="bg-red-700 text-white font-extrabold rounded-full tabular-nums">
            {{ cart.items.length }}
            <!-- <span v-if="loading" class="block animate-spin">&#x21bb;</span> -->
          </BMicroChip>
        </BMicroChipGroup>
      </div>
    </template>
    <template #body>
      <FCard v-if="cart" title="Panier">
        <ul>
          <li v-for="it in cart.items">
            {{ it.item_name }}
            <BButton :disabled="res.loading" @click="removeBookedSlot(it.item_booking)">x</BButton>
          </li>
        </ul>
        <BButton :to="{ name: 'Cart' }" theme="green" leading-icon="shopping-bag" trailing-icon="arrow-right">
          Commander
        </BButton>
      </FCard>
    </template>
  </FPopover>
</template>
