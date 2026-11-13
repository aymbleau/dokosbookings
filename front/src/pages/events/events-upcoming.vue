<script setup lang="ts">
import BBadgeFilters from "@/components/BBadgeFilters.vue";
import BEventStatusBadge from "@/components/BEventStatusBadge.vue";
import { formatDateTimeRange } from "@/composables/datetime";
import { groupEvents } from "@/composables/events";
import { useCachedResource } from "@/composables/resource";
import { strip } from "@/composables/strip";
import { BHeader, BHeader2, BHeaderActions, BInput, BLayout, BLayoutGrid, BLayoutPage, BRichCard } from "@/dokos-ui";
import { booking_event_t } from "@/types";
import { useUrlSearchParams } from "@vueuse/core";
import { FeatherIcon } from "frappe-ui";
import { computed, ref } from "vue";

const search = useUrlSearchParams<{ q: string }>();

const { res, data } = useCachedResource<booking_event_t[]>(
  "bookings.ui.api.list_events",
  computed(() => ({
    q: search.q,
    start: null,
    end: null,
  })),
);

const categoryFiltered = ref<booking_event_t[]>([]);
const selectedVenue = ref("");

const hasCategories = computed(() => data.value?.some((e) => e.category_label));

function handleCategoryFiltered(items: booking_event_t[]) {
  categoryFiltered.value = items;
}

const afterCategoryFilter = computed(() =>
  hasCategories.value ? categoryFiltered.value : (data.value || []),
);

const venueOptions = computed(() => {
  if (!data.value?.length) return [];
  const venues = new Set<string>();
  for (const item of data.value) {
    if (item.venue_label) venues.add(item.venue_label);
  }
  return Array.from(venues).sort().map((v) => ({ label: v, value: v }));
});

const selectedVenueLabel = computed(() =>
  venueOptions.value.find((o) => o.value === selectedVenue.value)?.label || __("All venues"),
);

const filteredEvents = computed(() => {
  if (!selectedVenue.value) return afterCategoryFilter.value;
  return afterCategoryFilter.value.filter((e) => e.venue_label === selectedVenue.value);
});
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('Events')" :back-to="{ name: 'Home' }">
        <BHeaderActions>
          <BButton
            theme="primary"
            leading-icon="calendar"
            :to="{ name: 'My Event Registrations' }"
          >
            {{ __("View my registrations") }}
          </BButton>
          <BInput v-model="search.q" :placeholder="__('Search for an event…')" />
          <label v-if="venueOptions.length > 1" class="venue-select relative flex items-center text-[16px] leading-normal shadow-input rounded-sm px-2 py-1 cursor-pointer">
            <FeatherIcon name="map-pin" class="h-4 w-4 mr-1.5 text-[#999] shrink-0" />
            <span :class="selectedVenue ? 'text-current' : 'text-[#999]'">{{ selectedVenueLabel }}</span>
            <FeatherIcon name="chevron-down" class="h-4 w-4 ml-1.5 text-[#999] shrink-0" />
            <select
              v-model="selectedVenue"
              class="absolute inset-0 opacity-0 cursor-pointer"
            >
              <option value="">{{ __("All venues") }}</option>
              <option v-for="opt in venueOptions" :key="opt.value" :value="opt.value">
                {{ opt.label }}
              </option>
            </select>
          </label>
        </BHeaderActions>
      </BHeader>

      <template v-if="res.loading"> {{ __("Loading…") }} </template>
      <template v-else-if="!data?.length"> {{ __("No events") }} </template>
      <template v-else>
        <div v-if="hasCategories" class="flex flex-wrap items-center gap-2 mb-4">
          <BBadgeFilters
            class="!mb-0"
            :items="data"
            filter-key="category_label"
            @filtered="handleCategoryFiltered"
          />
        </div>

        <template v-for="group in groupEvents(filteredEvents)">
          <div v-if="group.events.length">
            <BHeader2>
              <template v-if="group.groupKey == 'registered'"> {{ __("My registrations") }} </template>
              <template v-if="group.groupKey == 'liked'"> {{ __("My favourites") }} </template>
              <template v-if="group.groupKey == 'today'"> {{ __("Today") }} </template>
              <template v-if="group.groupKey == 'thisWeek'">
                {{ __("Later this week") }}
              </template>
              <template v-if="group.groupKey == 'thisMonth'">
                {{ __("Later this month") }}
              </template>
              <template v-if="group.groupKey == 'future'">
                <hr />
              </template>
            </BHeader2>
            <BLayoutGrid>
              <BRichCard
                v-for="event in group.events"
                :title="event.subject"
                :image="event.image"
                :to="{ name: 'Event', params: { id: event.id } }"
              >
                <template #badges>
                  <BEventStatusBadge :status="event.status" />
                </template>
                <template #subtitle>
                  {{
                    formatDateTimeRange(
                      new Date(event.starts_on),
                      new Date(event.ends_on),
                    )
                  }}
                </template>
                <div
                  class="m-2 mt-0 text-sm max-h-16 overflow-hidden overflow-ellipsis line-clamp-4"
                >
                  {{ strip(event.description || "") }}
                </div>
              </BRichCard>
            </BLayoutGrid>
          </div>
        </template>
      </template>
    </BLayoutPage>
  </BLayout>
</template>

