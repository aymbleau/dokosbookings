<script setup lang="ts">
import { item_booking_t } from "../types";
import { BRichCard, BRichCardBadge } from "@/dokos-ui";
import { formatDateTimeRange } from "@/composables/datetime";
import { isPeriodOnDay } from "@/composables/day";

const props = defineProps<{
  booking: item_booking_t;
}>();

function getTimeText(bkg?: item_booking_t) {
  const start = new Date(bkg?.starts_on);
  const end = new Date(bkg?.ends_on);
  const period = formatDateTimeRange(start, end);
  // The date is left out for a booking of the day: say it is today.
  return isPeriodOnDay(start, end) ? __("Today, {0}", [period]) : period;
}

function getTitleText(bkg?: item_booking_t) {
  return bkg.label || bkg.booking_resource;
}

const getStatusStyles = (): Record<string, { label: string; color: string }> => ({
  "Not confirmed": { label: __("Not confirmed"), color: "bg-orange-600" },
  Confirmed: { label: __("Confirmed"), color: "bg-green-600" },
  "In cart": { label: __("In cart"), color: "bg-red-600" },
  Cancelled: { label: __("Cancelled"), color: "bg-red-600" },
});

function getStatus(status: string) {
  return getStatusStyles()[status] ?? { label: status, color: "bg-gray-600" };
}
</script>

<template>
  <BRichCard
    :compact="false"
    :title="getTitleText(booking)"
    :image="booking.image"
    :to="{ name: 'Booking', params: { bookingId: booking.id } }"
  >
    <template #title>
      {{ getTitleText(booking) }}
    </template>

    <template #subtitle>
      {{ getTimeText(booking) }}
    </template>

    <template #badges>
      <BRichCardBadge
        :class="getStatus(booking.status).color"
      >
        {{ getStatus(booking.status).label }}
      </BRichCardBadge>
    </template>

    <template #chips>
      <BRichCardBadge
        class="invert opacity-90"
        v-if="booking.group ?? booking.item_group"
      >
        {{ booking.group ?? booking.item_group }}
      </BRichCardBadge>
    </template>
  </BRichCard>
</template>
