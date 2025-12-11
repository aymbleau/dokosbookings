<script setup lang="ts">
import BBookingCard from "@/components/BBookingCard.vue";
import { useCachedResource } from "@/composables/resource";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { BHeader, BLayout, BLayoutGrid, BLayoutPage } from "@/dokos-ui";
import { item_booking_t } from "@/types";
import { computed } from "vue";

const { data: bookings } = useCachedResource<item_booking_t[]>(
  "bookings.ui.api.list_bookings",
  computed(() => ({ party: useSelectedCustomer().value })),
);
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="bookings">
      <BHeader title="Mes réservations" :back-to="{ name: 'Resources' }" />
      <BLayoutGrid>
        <BBookingCard v-for="bkg in bookings" :booking="bkg" />
      </BLayoutGrid>
    </BLayoutPage>
  </BLayout>
</template>
