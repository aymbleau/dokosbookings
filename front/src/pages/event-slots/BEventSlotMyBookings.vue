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

    <h3 class="font-semibold mb-2">{{ __("Upcoming") }}</h3>

    <p v-if="!res.data.upcoming.length" class="text-gray-600">
      {{ __("You are not registered for any upcoming event slot.") }}
    </p>

    <ul v-else class="flex flex-col gap-2">
      <li v-for="booking in res.data.upcoming" :key="booking.name">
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

    <details v-if="res.data.past.length" class="mt-4">
      <summary class="font-semibold cursor-pointer focus-visible:outline focus-visible:outline-2">
        {{ __("Past ({0})", [res.data.past.length]) }}
      </summary>

      <ul class="flex flex-col gap-2 mt-2">
        <li v-for="booking in res.data.past" :key="booking.name">
          <button
            type="button"
            class="w-full flex flex-wrap items-baseline justify-between gap-2 p-2 rounded-lg border text-left text-gray-700 hover:bg-gray-500/5 focus-visible:outline focus-visible:outline-2"
            :title="__('Show this event slot in the calendar')"
            @click="emits('select', new Date(booking.starts_on))"
          >
            <span class="font-semibold">{{ booking.slot_title || booking.event_slot }}</span>
            <span class="text-sm">
              {{ formatDateTimeRange(new Date(booking.starts_on), new Date(booking.ends_on)) }}
            </span>
          </button>
        </li>
      </ul>
    </details>
  </section>
</template>
