<script setup lang="ts">
import BHeader from "@/components/BHeader.vue";
import BHeaderActions from "@/components/BHeaderActions.vue";
import BInput from "@/components/BInput.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BRichCard from "@/components/BRichCard.vue";
import { formatDateTimeRange } from "@/composables/datetime";
import { groupEvents } from "@/composables/events";
import { useCachedResource } from "@/composables/resource";
import { strip } from "@/composables/strip";
import { booking_event_t } from "@/types";
import { useUrlSearchParams } from "@vueuse/core";
import { computed } from "vue";

const search = useUrlSearchParams<{ q: string }>();

const { res, data } = useCachedResource<booking_event_t[]>(
  "bookings.ui.api.list_events",
  computed(() => ({
    q: search.q,
    start: null,
    end: null,
  })),
);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Évènements">
        <BHeaderActions>
          <BInput v-model="search.q" placeholder="Rechercher un évènement…" />
        </BHeaderActions>
      </BHeader>

      <template v-if="res.loading"> Chargement… </template>
      <template v-else-if="!data?.length"> Aucun évènement </template>

      <template v-for="group in groupEvents(data)">
        <BHeader2>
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
        <BLayoutBasicGrid>
          <BRichCard
            v-for="event in group.events"
            :title="event.subject"
            :image="event.image"
            :to="{ name: 'Event', params: { id: event.id } }"
          >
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
        </BLayoutBasicGrid>
      </template>
    </BLayoutPage>
  </BLayout>
</template>
