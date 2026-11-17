<script setup lang="ts">
import { computed } from "vue";
import { BCart, BBadge, BButton } from "@/dokos-ui";
import { formatCurrency } from "@/composables/format";
import { formatDateTimeRange } from "@/composables/datetime";
import { closeCart, makeUpdateCartRes, useCart } from "@/composables/useCart";

const cart = useCart();
const updateRes = makeUpdateCartRes();

type CartTotal = { label: string; value?: number; variant?: "muted" | "strong" };

// One row per tax rather than a single tax total, so the recap shows what the customer
// is charged. `tax_amount` is the amount before the cart's discount, which is not what
// the order books; only `tax_amount_after_discount_amount` adds up to the total below.
const taxTotals = computed<CartTotal[]>(() =>
  (cart.value?.taxes ?? [])
    .filter((tax: any) => tax.tax_amount_after_discount_amount)
    .map((tax: any) => ({
      label: tax.description,
      value: tax.tax_amount_after_discount_amount,
      variant: "muted",
    })),
);

const totals = computed<CartTotal[]>(() => {
  const rows: CartTotal[] = [
    { label: __("Total excl. tax"), value: cart.value?.net_total, variant: "muted" },
    ...taxTotals.value,
  ];

  // The lines above are already net of the discount, so the reduction is shown for the
  // customer to recognise and labelled so nobody subtracts it a second time.
  if (cart.value?.discount_amount) {
    rows.push({
      label:
        cart.value.apply_discount_on === "Grand Total" && cart.value.total_taxes_and_charges
          ? __("Discount incl. tax (already deducted)")
          : __("Discount excl. tax (already deducted)"),
      value: cart.value.discount_amount,
      variant: "muted",
    });
  }

  rows.push({ label: __("Total incl. tax"), value: cart.value?.grand_total, variant: "strong" });
  return rows;
});

// booking_starts_on / booking_ends_on are fetched onto the Quotation Item from the
// Resource Booking (see bookings/install.py). Lines without a booking — an event
// registration, a contract fee — fall back to the resource description.
function lineMeta(item: any) {
  if (!item.booking_starts_on) return item.description ?? "";
  return formatDateTimeRange(
    new Date(item.booking_starts_on),
    item.booking_ends_on ? new Date(item.booking_ends_on) : undefined,
  );
}

async function removeItem(item: any) {
  // A second removal while the first is in flight sends two `qty: 0` mutations against
  // the same Quotation Item; the button stays clickable through the confirm dialog.
  if (updateRes.loading) return;
  if (!confirm(__("Remove this item ({0} {1})?", [item.qty, item.item_name]))) return;
  await updateRes.fetch({
    item_code: item.item_code,
    qty: 0,
    event_registration: item.event_registration,
    booking: item.resource_booking, // NOTE: backend parameter is called `booking`
    uom: item.uom,
  });
}
</script>

<template>
  <BCart
    :items="cart?.items ?? []"
    :totals="totals"
    :currency="cart?.currency"
    :remove-label="__('Remove', null, 'Cart')"
    :empty-title="__('Your cart is empty')"
    :empty-description="__('Book a resource to find it here.')"
    @remove="removeItem"
  >
    <template #line-meta="{ item }">{{ lineMeta(item) }}</template>

    <template #line-amount="{ item }">
      <BBadge v-if="item.is_free_item" theme="green">{{ __("Credits") }}</BBadge>
      <template v-else>{{ formatCurrency(item.amount, cart.currency) }}</template>
    </template>

    <template #empty>
      <!-- In drawer mode the panel is a modal over the page it navigates to, so it has
           to be dismissed here; the rail closes itself on an empty cart. -->
      <BButton :to="{ name: 'Resources' }" variant="soft" @click="closeCart">
        {{ __("Browse resources") }}
      </BButton>
    </template>

    <template #actions><slot name="actions" /></template>
  </BCart>
</template>
