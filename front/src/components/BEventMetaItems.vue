<script setup lang="ts">
import { formatDateTimeRange } from "@/composables/datetime";
import { getIcsUrl } from "@/composables/events";
import { strip } from "@/composables/strip";
import { booking_event_t } from "@/types";
import { computed } from "vue";
import { BKeyValuePair, BBadge } from "@/dokos-ui";
import { FeatherIcon } from "frappe-ui";

const props = defineProps<{
  event?: booking_event_t;
}>();

const shortAddress = computed(() =>
  strip(props.event?.published_address_html || "")
    .trim()
    .replace(/(\n+)/g, ", "),
);

const addressLink = computed(() => {
  if (!shortAddress.value) return;
  const url = new URL("https://www.openstreetmap.org/search");
  url.searchParams.set("query", shortAddress.value);
  return url.href;
});
</script>

<template>
  <template v-if="event">
    <BBadge class="self-start" size="md" theme="red" v-if="event?.allow_registrations && event.capacity_info?.is_full">
        {{ __('This event is full') }}
      </BBadge>
    <BBadge class="self-start" size="md" theme="red" v-if="event?.allow_registrations && event.capacity_info?.registration_closed">
        {{ __('Registrations are closed') }}
      </BBadge>
    <div class="mb-2 font-semibold" v-if="event.venue">
      <span class="pb-1 border-b-2">
        <span class="opacity-75"> {{ __('Organized by') }} </span>
        <RouterLink :to="{ name: 'Events', params: { venue: event.venue.id } }">
          {{ event.venue.label }}
        </RouterLink>
      </span>
    </div>
    <BKeyValuePair icon="calendar" :label="__('Date')" :href="getIcsUrl(event?.id)">
      {{
        formatDateTimeRange(
          new Date(event.starts_on),
          event.ends_on && new Date(event.ends_on),
        )
      }}
    </BKeyValuePair>
    <BKeyValuePair
      v-if="event.category"
      icon="folder"
      :label="__('Category')"
      :to="{ name: 'Events', params: { category: event.category.id } }"
    >
      {{ event.category.label }}
    </BKeyValuePair>
    <BKeyValuePair
      v-if="shortAddress"
      icon="map-pin"
      :label="__('Address')"
      :href="addressLink"
    >
      {{ shortAddress }}
    </BKeyValuePair>
    <div
      v-if="event.grants_badge"
      class="mt-2 inline-flex items-center gap-2 rounded-full px-3 py-1.5 border border-green-500/40 bg-green-50 text-green-900 text-sm"
    >
      <FeatherIcon name="award" class="!size-4" />
      <span>
        <span class="opacity-75">{{ __('Badge awarded:') }} </span>
        <span class="font-medium">{{ event.grants_badge.name }}</span>
      </span>
    </div>
  </template>
</template>
