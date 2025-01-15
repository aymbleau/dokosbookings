<script setup lang="ts">
import BButton from "@/components/BButton.vue";
import BButtonCard from "@/components/BButtonCard.vue";
import BFormattedDatetime from "@/components/BFormattedDatetime.vue";
import BHeader from "@/components/BHeader.vue";
import BHeader2 from "@/components/BHeader2.vue";
import BIcon from "@/components/BIcon.vue";
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";
import BResourceCard from "@/components/BResourceCard.vue";
import BRichCard from "@/components/BRichCard.vue";
import BSeeAllRichCard from "@/components/BSeeAllRichCard.vue";
import { useCachedResource } from "@/composables/resource";
import { booking_event_t, website_item_t } from "@/types";

const { data: resources } = useCachedResource<website_item_t[]>(
  "bookings.ui.api.list_resources",
  { limit: 3 },
);
const { data: events } = useCachedResource<booking_event_t[]>(
  "bookings.ui.api.list_events",
  { limit: 3 },
);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Accueil" />

      <section>
        <BHeader2> Liens rapides </BHeader2>
        <BLayoutBasicGrid child-size="280px">
          <BButtonCard
            :to="{ name: 'Resources' }"
            theme="white"
            icon="clock:shade.text-primary"
            title="Réservations"
          >
            Réserver des salles, du matériel
          </BButtonCard>
          <BButtonCard
            :to="{ name: 'Events' }"
            theme="white"
            icon="calendar:shade.text-primary"
            title="Évènements"
          >
            Participer à des évènements
          </BButtonCard>
          <BButtonCard
            :to="{ name: 'Contracts' }"
            theme="white"
            icon="pen-tool:shade.text-primary"
            title="Contrats"
          >
            Signer ou résilier des contrats
          </BButtonCard>
        </BLayoutBasicGrid>
      </section>

      <section>
        <BHeader2> Réservations </BHeader2>
        <BLayoutBasicGrid v-if="resources?.length">
          <BResourceCard
            compact
            v-for="itm in resources?.slice(0, 3)"
            :itm="itm"
          />
          <BSeeAllRichCard :to="{ name: 'Resources' }" />
        </BLayoutBasicGrid>
      </section>

      <section>
        <BHeader2> Évènements </BHeader2>
        <BLayoutBasicGrid v-if="events?.length">
          <BRichCard
            compact
            v-for="evt in events?.slice(0, 3)"
            :title="evt.subject"
            :image="evt.image"
            :to="{ name: 'Event', params: { id: evt.id }}"
          >
            <template #subtitle>
              <BFormattedDatetime :date="new Date(evt.starts_on)" />
            </template>
          </BRichCard>
          <BSeeAllRichCard :to="{ name: 'Events' }" />
        </BLayoutBasicGrid>
      </section>
    </BLayoutPage>
  </BLayout>
</template>
