<script setup lang="ts">
import { makeUpdateCartRes } from "@/composables/useCart";
import { BButton, BChevron } from "@/dokos-ui";
import { booking_resource_contract_t } from "@/types";
import { Dialog as FDialog } from "frappe-ui";
import { ref } from "vue";

const props = defineProps<{
  contractType: booking_resource_contract_t;
}>();
const updateCart = makeUpdateCartRes();
const show = ref(false);
</script>

<template>
  <BButton
    theme="white"
    variant="outline"
    class="relative h-10"
    @click="show = true"
  >
    <template #body>
      <div class="h-full gap-2 flex items-center truncate">
        <BRichIcon name="calendar-range" class="size-6" />
        <div class="mr-auto font-semibold truncate">
          {{ contractType.label }}
        </div>
        <BChevron :title="__('Click to select this contract')" />
      </div>
    </template>
  </BButton>
  <FDialog
    v-model="show"
    :options="{ title: __('Add this subscription to the cart') }"
  >
    <template #body-content>
      <BButton
        :loading="updateCart.loading"
        @click="
          async () => {
            await updateCart.fetch({
              item_code: contractType.recurring_billing_item,
              recurrence_period: contractType.billing_recurrence,
              qty: 1,
            });
            show = false;
          }
        "
      >
        {{ __("Add to cart") }}
      </BButton>
    </template>
  </FDialog>
</template>
