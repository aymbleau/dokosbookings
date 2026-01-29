<script setup lang="ts">
import { formatDuration } from "@/composables/datetime";
import { makeUpdateCartRes, useCart } from "@/composables/useCart";
import { credit_type_t } from "@/types";
import { Badge as FBadge } from "frappe-ui";
import { computed } from "vue";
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
      Valide pendant {{ formatDuration(creditType.validity * 1000) }}
    </p>
    <div class="px-2 pb-2 mt-auto flex items-center justify-end gap-2">
      <template v-if="currentQty">
        <BButton
          v-bind="shared"
          @click="setQty(currentQty - 1)"
          trailing-icon="minus"
        />
        <FBadge size="lg" class="font-bold text-lg tabular-nums" theme="green" v-if="currentQty">
          {{ currentQty }}
        </FBadge>
        <BButton
          v-bind="shared"
          @click="setQty(currentQty + 1)"
          trailing-icon="plus"
        />
      </template>
      <BButton
        v-else
        v-bind="shared"
        @click="setQty(1)"
        trailing-icon="shopping-cart"
      >
        Ajouter au panier
      </BButton>
    </div>
  </BRichCard>
</template>
