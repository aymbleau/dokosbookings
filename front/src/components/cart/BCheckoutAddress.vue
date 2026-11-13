<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { createResource } from "frappe-ui";
import { BBadge, BButton, BHeader2, BIconCard } from "@/dokos-ui";
import BGenericForm from "@/components/BGenericForm.vue";
import { reloadAvailableCustomers } from "@/composables/useCustomer";
import { useNativeDialog } from "@/composables/useNativeDialog";

/**
 * place_order() throws "Set Shipping Address or Billing Address" — but only after
 * the quotation has been submitted, which leaves the customer half-committed.
 * Surfacing the address here keeps them out of that state.
 *
 * A customer has exactly one billing address: Customer.customer_primary_address, which
 * set_customer_details edits in place. Hence one card. Several would need an endpoint
 * listing the linked Addresses and a way to say which is primary — neither exists.
 */
const emit = defineEmits<{ complete: [value: boolean] }>();

const editing = ref(false);

// No customer parameter: get_customer_details() takes none and ui_get_party() resolves
// the party from the session — its X-Webshop-Customer branch is commented out — so the
// team picked in BTeamSwitcher does not narrow it. Passing one would read as scoping
// that the backend does not do.
const CUSTOMER_DETAILS = "bookings.ui.api.get_customer_details";

// A native <dialog> rather than frappe-ui's: in drawer mode this sits inside another
// modal dialog, and a teleported HeadlessUI panel would render behind its backdrop.
// Top-layer dialogs stack, so the form always lands above whatever opened it.
const formDialog = ref<HTMLDialogElement>();
useNativeDialog(formDialog, editing);

// Share BGenericForm's cache key so the two components resolve to one resource — it
// builds its own as `[url, props.params]`, hence the undefined second element. With
// separate resources both refetch after a save, and the concurrent identical queries
// deadlock: the second one 508s and wipes the address we just stored.
const detailsRes = createResource({
  url: CUSTOMER_DETAILS,
  cache: [CUSTOMER_DETAILS, undefined],
  auto: true,
});

const customerName = computed(() => detailsRes.data?.data?.customer_name);

const address = computed(() => {
  const data = detailsRes.data?.data ?? {};
  return {
    line1: data["customer_primary_address.address_line1"],
    line2: data["customer_primary_address.address_line2"],
    pincode: data["customer_primary_address.pincode"],
    city: data["customer_primary_address.city"],
    country: data["customer_primary_address.country"],
  };
});

const isComplete = computed(() =>
  Boolean(
    address.value.line1 && address.value.pincode && address.value.city && address.value.country,
  ),
);

// Watch rather than emit from the resource's onSuccess: that fires before the
// computed has seen the new data, so the parent would latch onto a stale value.
watch(isComplete, (complete) => emit("complete", complete), { immediate: true });

function onSaved() {
  // customer_name is a field of this form, and the team switcher renders it.
  reloadAvailableCustomers();
  editing.value = false;
  // BGenericForm reloads the shared resource itself; reloading again here would
  // fire a second identical query against the row it has just written.
}
</script>

<template>
  <section class="space-y-3">
    <BHeader2>{{ __("Billing address") }}</BHeader2>

    <dialog
      ref="formDialog"
      class="BAddressDialog"
      :aria-label="__('Billing address')"
      @close="editing = false"
      @click.self="editing = false"
    >
      <header class="flex items-center gap-2 border-b border-gray-200 px-4 py-3">
        <BHeader2 class="flex-1">{{ __("Billing address") }}</BHeader2>
        <BButton variant="ghost" leading-icon="x" :aria-label="__('Close')" @click="editing = false" />
      </header>

      <div class="flex-1 min-h-0 overflow-y-auto px-4 py-4">
        <BGenericForm v-if="editing" :url="CUSTOMER_DETAILS" @saved="onSaved" />
      </div>
    </dialog>

    <div v-if="isComplete" class="rounded border border-gray-200 p-3">
      <BIconCard icon="map-pin">
        <div class="flex flex-wrap items-center gap-2">
          <span class="font-bold">{{ customerName }}</span>
          <BBadge theme="blue" size="sm">{{ __("Billing") }}</BBadge>
        </div>
        <address class="not-italic text-gray-700">
          <div>{{ address.line1 }}</div>
          <div v-if="address.line2">{{ address.line2 }}</div>
          <div>{{ address.pincode }} {{ address.city }}</div>
          <div>{{ address.country }}</div>
        </address>
      </BIconCard>

      <BButton
        class="mt-3"
        variant="soft"
        size="sm"
        leading-icon="edit-2"
        @click="editing = true"
      >
        {{ __("Edit") }}
      </BButton>
    </div>

    <!-- Same container and icon as the saved card above: the address block should read
         as a peer of the cart lines, not shout over them. -->
    <div v-else-if="detailsRes.fetched" class="rounded border border-gray-200 p-3">
      <BIconCard icon="map-pin">
        <p class="text-gray-700">
          {{ __("It will appear on your invoice, and we need it to confirm the order.") }}
        </p>
      </BIconCard>

      <BButton
        class="mt-3"
        variant="soft"
        size="sm"
        leading-icon="plus"
        @click="editing = true"
      >
        {{ __("Add an address") }}
      </BButton>
    </div>
  </section>
</template>

<style>
.BAddressDialog {
  margin: auto;
  width: min(560px, calc(100vw - 2rem));
  max-height: calc(100dvh - 4rem);
  padding: 0;
  border: 0;
  @apply rounded bg-white shadow-2xl;
}
/* Only when open: a bare `display: flex` would override the UA's `display: none`
   and leave the dialog on screen permanently. */
.BAddressDialog[open] {
  @apply flex flex-col;
}
.BAddressDialog::backdrop {
  background: rgb(0 0 0 / 0.3);
}
</style>
