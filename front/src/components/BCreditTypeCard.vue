<script setup lang="ts">
import { formatDuration } from "@/composables/datetime";
import { makeUpdateCartRes, useCart } from "@/composables/useCart";
import { credit_type_t } from "@/types";
import { parseQuantity } from "@/composables/quantity";
import { computed, ref, watch } from "vue";
import { BButton, BRichCard, BRichCardBadge } from "@/dokos-ui";

const props = defineProps<{
  creditType: credit_type_t;
}>();

const updateCart = makeUpdateCartRes();

const cart = useCart();
const currentQty = computed(() => {
  if (props.creditType?.item && cart.value?.items?.length) {
    return cart.value.items?.reduce((sum, x) => {
      if (x.item_code == props.creditType.item) {
        return sum + x.qty;
      }
      return sum;
    }, 0);
  }
  return 0;
});

const setQty = (qty) => {
  updateCart.fetch({ item_code: props.creditType.item, qty });
};

// The quantity field can be typed in: the cart updates when the field loses focus or on Enter.
const typedQty = ref(String(currentQty.value));
watch(currentQty, (qty) => {
  typedQty.value = String(qty);
});

const applyTypedQty = () => {
  const qty = parseQuantity(typedQty.value);
  if (qty === null) {
    typedQty.value = String(currentQty.value);
    return;
  }
  if (qty !== currentQty.value) {
    setQty(qty);
  }
};

const qtyInputId = "credit-qty-" + Math.random().toString(36).slice(2, 10);

const shared = computed(() => ({
  loading: updateCart.loading,
  theme: "green",
}));
</script>

<template>
  <BRichCard :title="creditType.label" :image="creditType.image" static class="flex flex-col">
    <template #badges>
      <BRichCardBadge v-if="creditType.formatted_price">
        {{ creditType.formatted_price }}
      </BRichCardBadge>
    </template>
    <p class="px-2 pb-2 text-sm" v-if="creditType.validity">
      {{ __('Valid for {0}', [formatDuration(creditType.validity * 1000)]) }}
    </p>
    <div class="px-2 pb-2 mt-auto flex items-center justify-end gap-2">
      <template v-if="currentQty">
        <BButton
          v-bind="shared"
          @click="setQty(currentQty - 1)"
          trailing-icon="minus"
          :aria-label="__('Remove one')"
        />
        <label :for="qtyInputId" class="sr-only">
          {{ __("Quantity of {0} in the cart", [creditType.label]) }}
        </label>
        <input
          :id="qtyInputId"
          v-model="typedQty"
          type="number"
          inputmode="numeric"
          min="0"
          step="1"
          :disabled="updateCart.loading"
          class="w-16 h-8 px-1 text-center font-bold text-lg tabular-nums rounded-md border border-green-600 bg-green-50 text-green-900 focus:outline-none focus-visible:ring-2 focus-visible:ring-green-600 [appearance:textfield] [&::-webkit-inner-spin-button]:appearance-none [&::-webkit-outer-spin-button]:appearance-none"
          @change="applyTypedQty"
          @keydown.enter.prevent="applyTypedQty"
        />
        <BButton
          v-bind="shared"
          @click="setQty(currentQty + 1)"
          trailing-icon="plus"
          :aria-label="__('Add one')"
        />
      </template>
      <BButton
        v-else
        v-bind="shared"
        @click="setQty(1)"
        trailing-icon="shopping-cart"
      >
        {{ __('Add to cart') }}
      </BButton>
    </div>
  </BRichCard>
</template>
