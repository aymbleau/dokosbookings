<script setup lang="ts">
import { computed } from "vue";
import { formatCurrency } from "@/composables/format";
import { makePlaceOrderRes, makeUpdateCartRes, useCart, useCartLoading } from "@/composables/useCart";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { BHeader, BLayout, BLayoutPage, BButton } from "@/dokos-ui";
import BCartDroppedItemsNotice from "@/components/cart/BCartDroppedItemsNotice.vue";

const cart = useCart();
const loading = useCartLoading();

const updateRes = makeUpdateCartRes();
const placeOrderRes = makePlaceOrderRes();

const isEmpty = computed(() => !cart.value?.items?.length);

async function removeItem(it: any) {
  if (!confirm(`Retirer cet article (${it.qty} ${it.item_name}) ?`)) return;
  await updateRes.fetch({
    item_code: it.item_code,
    qty: 0,
    event_registration: it.event_registration,
    booking: it.resource_booking, // NOTE: backend parameter is called `booking`
    uom: it.uom,
  });
}

async function placeOrder() {
  const redirectUrl: string = await placeOrderRes.fetch({
    webshop_customer: useSelectedCustomer().value,
  });
  if (redirectUrl) {
    location.assign(redirectUrl);
  }
}
</script>

<template>
  <BLayout>
    <BHeader title="Panier" />
    <BLayoutPage>
      <BCartDroppedItemsNotice class="mb-4" />
      <div v-if="loading && !cart" class="opacity-70">Chargement…</div>

      <div v-else-if="isEmpty" class="opacity-70">
        Votre panier est vide.
        <BButton :to="{ name: 'Resources' }" variant="subtle" class="ml-2">
          Parcourir les ressources
        </BButton>
      </div>

      <template v-else>
        <ul class="divide-y">
          <li
            v-for="it in cart.items"
            :key="it.name"
            class="flex items-center gap-2 py-3"
          >
            <span>
              {{ it.item_name }}
              <span class="opacity-70">&times; {{ it.qty }} {{ it.uom }}</span>
            </span>

            <span class="ml-auto text-sm tabular-nums">
              {{ formatCurrency(it.amount, cart.currency) }}
            </span>

            <BButton
              size="xs"
              class="!rounded-full"
              theme="red"
              variant="ghost"
              :disabled="updateRes.loading"
              @click="removeItem(it)"
              leading-icon="x#thick"
            />
          </li>
        </ul>

        <table class="w-full my-4 BCartTotalsTable">
          <tbody>
            <tr class="text-sm">
              <th class="text-left">Total HT</th>
              <td class="text-right">{{ formatCurrency(cart.net_total, cart.currency) }}</td>
            </tr>
            <tr class="text-sm">
              <th class="text-left">Montant des taxes</th>
              <td class="text-right">
                {{ formatCurrency(cart.total_taxes_and_charges, cart.currency) }}
              </td>
            </tr>
            <tr class="text-lg">
              <th class="text-left">TOTAL TTC</th>
              <td class="text-right pt-1 border-t">
                {{ formatCurrency(cart.grand_total, cart.currency) }}
              </td>
            </tr>
          </tbody>
        </table>

        <div class="flex">
          <BButton
            class="ml-auto"
            size="lg"
            theme="green"
            leading-icon="shopping-bag"
            trailing-icon="arrow-right"
            :loading="placeOrderRes.loading"
            @click="placeOrder"
          >
            Valider la commande
          </BButton>
        </div>
      </template>
    </BLayoutPage>
  </BLayout>
</template>

<style>
.BCartTotalsTable td {
  width: 0.1%;
  white-space: nowrap;
}
</style>
