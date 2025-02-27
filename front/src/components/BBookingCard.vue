<script setup lang="ts">
import { item_booking_t } from "../types";
import { BRichCard, BRichCardBadge } from "@/dokos-ui";
import { formatDateTimeRange } from "@/composables/datetime";

const props = defineProps<{
  booking: item_booking_t;
}>();

function getTimeText(bkg?: item_booking_t) {
  return formatDateTimeRange(new Date(bkg?.starts_on), new Date(bkg?.ends_on));
}

function getTitleText(bkg?: item_booking_t) {
  return bkg.label || bkg.booking_resource;
}

function getStatusColor(status: string) {
  switch (status) {
    case "Non confirmé":
      return "bg-orange-600"
    case "Confirmé":
      return "bg-green-600"
    case "Dans le panier":
      return "bg-red-600"
    default:
      return "bg-gray-600"
  }
}
</script>

<template>
  <BRichCard
    :compact="false"
    :title="getTitleText(booking)"
    :image="booking.image"
    :to="{ name: 'Resource', params: { resourceId: booking.route } }"
  >
    <template #title>
      {{ getTitleText(booking) }}
    </template>

    <template #subtitle>
      {{ getTimeText(booking) }}
    </template>

    <template #badges>
      <BRichCardBadge
        :class="getStatusColor(booking.status)"
      >
        {{ booking.status }}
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
