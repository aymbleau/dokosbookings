<script setup lang="ts">
import { computed, ref, watch } from "vue";
import { BBadge, BButton, BHeader2, BIconCard, BInput } from "@/dokos-ui";
import { makeApplyCouponRes, makeRemoveCouponRes, useCart } from "@/composables/useCart";

/**
 * apply_coupon_code stores the code on the cart quotation and re-runs its pricing
 * rules on save, so the discount lands in the totals BookingsCart already renders —
 * nothing to compute here.
 */
const cart = useCart();
const applyRes = makeApplyCouponRes();
const removeRes = makeRemoveCouponRes();

const code = ref("");
const appliedCode = computed(() => cart.value?.applied_coupon_code);

// frappeRequest puts the server messages — "Please enter a valid coupon code" and the
// expiry and usage-limit throws — on the error as a clean array. The button's Error
// badge only carries them in its title, which is no use on a touch screen.
const errorMessages = computed(() => applyRes.error?.messages ?? []);

// The message is about the code as typed; once the customer edits it, it no longer is.
watch(code, () => {
  applyRes.error = null;
});

async function apply() {
  try {
    // A Sales Partner referral code is the other half of apply_coupon_code; the portal
    // has nowhere to enter one, and the argument is not optional.
    await applyRes.fetch({ applied_code: code.value, applied_referral_sales_partner: "" });
  } catch {
    // An unknown or expired code throws; the message shows under the field and the
    // button turns red. The code stays in the field so a typo can be fixed.
  }
}
</script>

<template>
  <section class="space-y-3">
    <BHeader2>{{ __("Promo code") }}</BHeader2>

    <div v-if="appliedCode" class="rounded border border-gray-200 p-3">
      <BIconCard icon="tag">
        <div class="flex flex-wrap items-center gap-2">
          <span class="font-bold">{{ appliedCode }}</span>
          <BBadge theme="green" size="sm">{{ __("Applied") }}</BBadge>
        </div>
      </BIconCard>

      <BButton
        class="mt-3"
        variant="soft"
        size="sm"
        leading-icon="x"
        :loading="removeRes.loading"
        :error="removeRes.error"
        @click="removeRes.fetch()"
      >
        {{ __("Remove", null, "Cart") }}
      </BButton>
    </div>

    <!-- A form so Enter submits, as customers expect of a code field. -->
    <form v-else @submit.prevent="apply">
      <div class="flex items-end gap-2">
        <BInput
          v-model="code"
          class="flex-1"
          :placeholder="__('Your code')"
          autocapitalize="characters"
        />
        <BButton
          type="submit"
          variant="soft"
          :disabled="!code"
          :loading="applyRes.loading"
          :error="applyRes.error"
        >
          {{ __("Apply") }}
        </BButton>
      </div>

      <p v-for="message in errorMessages" :key="message" class="mt-2 text-sm text-red-600">
        {{ message }}
      </p>
    </form>
  </section>
</template>
