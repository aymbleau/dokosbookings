<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { useRouter } from "vue-router";
import { BButton, BHeader2 } from "@/dokos-ui";
import BookingsCart from "@/components/cart/BookingsCart.vue";
import BCheckoutAddress from "@/components/cart/BCheckoutAddress.vue";
import BCartDroppedItemsNotice from "@/components/cart/BCartDroppedItemsNotice.vue";
import BCheckoutVoucher from "@/components/cart/BCheckoutVoucher.vue";
import BCheckoutPaymentMethod from "@/components/cart/BCheckoutPaymentMethod.vue";
import {
  closeCart,
  makePlaceOrderRes,
  refreshCart,
  useCart,
  useCartLoading,
} from "@/composables/useCart";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { useBookingsConfirmedOnOrder, useCouponCodeEnabled } from "@/composables/settings";
import { createToast } from "@/utils";

const router = useRouter();
const cart = useCart();
const loading = useCartLoading();
const placeOrderRes = makePlaceOrderRes();
const confirmedOnOrder = useBookingsConfirmedOnOrder();
const couponCodeEnabled = useCouponCodeEnabled();

const addressComplete = ref(false);
const isEmpty = computed(() => !cart.value?.items?.length);

// Empty when the cart takes no online payment or the order costs nothing: the order
// then goes through without a payment step.
const modesOfPayment = computed<{ name: string; title: string }[]>(() =>
  cart.value?.grand_total > 0 ? cart.value?.modes_of_payment ?? [] : []
);
const chosenModeOfPayment = ref<string>();
watch(
  modesOfPayment,
  (modes) => {
    if (!modes.some((mode) => mode.name === chosenModeOfPayment.value)) {
      chosenModeOfPayment.value = modes.length === 1 ? modes[0].name : undefined;
    }
  },
  { immediate: true }
);
// An order that needs a contract signed first still reads "Continue to payment":
// the cart cannot tell, and the payment does follow the signature.
const placeOrderLabel = computed(() => {
  if (modesOfPayment.value.length) return __("Continue to payment");
  return confirmedOnOrder.value ? __("Confirm booking") : __("Send booking request");
});
const canPlaceOrder = computed(
  () => addressComplete.value && (!modesOfPayment.value.length || !!chosenModeOfPayment.value)
);

const PORTAL_PREFIX = "/bookings-ui";

/**
 * place_order hands back one of three things: an external payment-gateway URL, a
 * portal route (contract signing, orders), or — when SalesOrder.get_redirect_url
 * resolves to nothing — a bare `/orders/<name>` that the portal has no route for.
 * Only a real gateway URL is worth leaving the SPA for; everything else resolves
 * to a route we own, so the customer never lands on a blank page.
 */
// The router ends in a catch-all 404, so `matched.length` is always truthy —
// a route is only real when it resolves to something other than that.
const isRealRoute = (path: string) => router.resolve(path).name !== "404";

function resolveDestination(redirectUrl: string) {
  if (!redirectUrl) return { name: "Orders" };
  if (/^https?:\/\//.test(redirectUrl)) return { external: redirectUrl };

  const path = redirectUrl.startsWith(PORTAL_PREFIX)
    ? redirectUrl.slice(PORTAL_PREFIX.length) || "/"
    : redirectUrl;
  return isRealRoute(path) ? path : { name: "Orders" };
}

async function placeOrder() {
  let redirectUrl: string;
  try {
    redirectUrl = await placeOrderRes.fetch({
      webshop_customer: useSelectedCustomer().value,
      mode_of_payment: modesOfPayment.value.length ? chosenModeOfPayment.value : undefined,
    });
  } catch {
    // place_order throws on a missing address, a slot that sold out under the customer
    // or a failed submission; the button renders placeOrderRes.error. The quotation may
    // have been submitted before the throw, so the cart is reloaded either way.
    await refreshCart();
    return;
  }
  await refreshCart();

  const destination = resolveDestination(redirectUrl);
  if (typeof destination === "object" && "external" in destination) {
    // No toast: the gateway takes over the page, and nothing is confirmed until it pays.
    return location.assign(destination.external);
  }

  createToast({
    title: confirmedOnOrder.value ? __("Booking confirmed") : __("Booking recorded"),
    text: confirmedOnOrder.value ? undefined : __("It is awaiting confirmation."),
    icon: "check",
    iconClasses: "text-green-600",
  });
  closeCart();
  return router.push(destination as any);
}
</script>

<template>
  <div class="flex flex-col min-h-0 h-full bg-white">
    <header class="flex items-center gap-2 border-b border-gray-200 px-4 py-3">
      <BHeader2 class="flex-1">{{ __("Your booking") }}</BHeader2>
      <slot name="header-actions" />
    </header>

    <div class="flex-1 min-h-0 overflow-y-auto px-4 py-4 space-y-6">
      <div v-if="loading && !cart" class="opacity-70">{{ __("Loading…") }}</div>

      <template v-else>
        <BCartDroppedItemsNotice />
        <BookingsCart />
        <template v-if="!isEmpty">
          <BCheckoutVoucher v-if="couponCodeEnabled" />
          <BCheckoutAddress @complete="addressComplete = $event" />
          <BCheckoutPaymentMethod
            v-if="modesOfPayment.length"
            v-model="chosenModeOfPayment"
            :modes="modesOfPayment"
          />
        </template>
      </template>
    </div>

    <!-- No "fill in your address" notice here: BCheckoutAddress's empty-state card
         says it, directly above, and the button is visibly disabled until it is set. -->
    <footer v-if="!isEmpty" class="border-t border-gray-200 px-4 py-3">
      <BButton
        class="w-full"
        size="lg"
        theme="green"
        align="center"
        leading-icon="shopping-bag"
        trailing-icon="arrow-right"
        :disabled="!canPlaceOrder"
        :loading="placeOrderRes.loading"
        :error="placeOrderRes.error"
        @click="placeOrder"
      >
        {{ placeOrderLabel }}
      </BButton>
    </footer>
  </div>
</template>
