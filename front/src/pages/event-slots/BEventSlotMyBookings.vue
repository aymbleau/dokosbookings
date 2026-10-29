<script setup lang="ts">
import { formatDateTimeRange } from "@/composables/datetime";
import { BHeader2 } from "@/dokos-ui";
import { createResource } from "frappe-ui";

const emits = defineEmits<{
  select: [start: Date];
}>();

const res = createResource({
  url: "bookings.bookings.doctype.event_slot_booking.event_slot_booking.get_my_slot_bookings",
  auto: true,
});

defineExpose({ reload: () => res.reload() });
</script>

<template>
  <section v-if="res.data" class="mb-6">
    <BHeader2>
      {{ __("My registrations") }}
    </BHeader2>

    <p v-if="!res.data.length" class="text-gray-600">
      {{ __("You are not registered for any upcoming event slot.") }}
    </p>

    <ul v-else class="flex flex-col gap-2">
      <li v-for="booking in res.data" :key="booking.name">
        <button
          type="button"
          class="w-full flex flex-wrap items-baseline justify-between gap-2 p-2 rounded-lg bg-gray-500/5 border text-left hover:bg-gray-500/10 focus-visible:outline focus-visible:outline-2"
          :title="__('Show this event slot in the calendar')"
          @click="emits('select', new Date(booking.starts_on))"
        >
          <span class="font-semibold">{{ booking.slot_title || booking.event_slot }}</span>
          <span class="text-sm text-gray-700">
            {{ formatDateTimeRange(new Date(booking.starts_on), new Date(booking.ends_on)) }}
          </span>
        </button>
      </li>
    </ul>
  </section>
</template>
