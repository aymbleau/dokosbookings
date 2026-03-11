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
const filteredEvents = ref<booking_event_t[]>([]);

function handleCategoryFiltered(items: booking_event_t[]) {
  categoryFiltered.value = items;
}

function handleVenueFiltered(items: booking_event_t[]) {
  filteredEvents.value = items;
}
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Évènements" :back-to="{ name: 'Home' }">
        <BHeaderActions>
          <BButton
            theme="primary"
            leading-icon="calendar"
            :to="{ name: 'My Event Registrations' }"
          >
            Voir mes inscriptions
          </BButton>
          <BInput v-model="search.q" placeholder="Rechercher un évènement…" />
        </BHeaderActions>
      </BHeader>

      <template v-if="res.loading"> Chargement… </template>
      <template v-else-if="!data?.length"> Aucun évènement </template>
      <template v-else>
        <BBadgeFilters
          :items="data"
          filter-key="category_label"
          @filtered="handleCategoryFiltered"
        />
        <BBadgeFilters
          :items="categoryFiltered"
          filter-key="venue_label"
          @filtered="handleVenueFiltered"
        />

        <template v-for="group in groupEvents(filteredEvents)">
          <div v-if="group.events.length">
            <BHeader2>
              <template v-if="group.groupKey == 'registered'"> Mes Inscriptions </template>
              <template v-if="group.groupKey == 'liked'"> Mes Favoris </template>
              <template v-if="group.groupKey == 'today'"> Aujourd'hui </template>
              <template v-if="group.groupKey == 'thisWeek'">
                Plus tard cette semaine
              </template>
              <template v-if="group.groupKey == 'thisMonth'">
                Plus tard ce mois-ci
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
