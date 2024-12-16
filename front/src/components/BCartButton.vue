<script setup lang="ts">
import { makeUpdateCartRes, refreshCart, useCart } from "@/composables/useCart";
import { Card as FCard, Popover as FPopover, createResource } from "frappe-ui";
import BButton from "./BButton.vue";

const cart = useCart();

const res = makeUpdateCartRes();
async function removeItem(it: any) {
  await res.fetch({
    item_code: it.item_code,
    qty: 0,
    event_registration: it.event_registration,
    item_booking: it.item_booking,
    uom: it.uom,
  });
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
        <ul class="mb-2">
          <li class="flex" v-for="it in cart.items">
            {{ it.item_name }}
            <BButton size="sm" class="ml-auto" theme="red" variant="soft" :disabled="res.loading" @click="removeItem(it)" leading-icon="x" />
          </li>
        </ul>
        <BButton :to="{ name: 'Cart' }" theme="green" leading-icon="shopping-bag" trailing-icon="arrow-right">
          Commander
        </BButton>
      </FCard>
    </template>
  </FPopover>
</template>
