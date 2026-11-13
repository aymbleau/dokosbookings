<script setup lang="ts">
import { computed } from "vue";
import BFormattedDatetime from "@/components/BFormattedDatetime.vue";
import BResourceCard from "@/components/BResourceCard.vue";
import BSeeAllRichCard from "@/components/BSeeAllRichCard.vue";
import BBookingCard from "@/components/BBookingCard.vue";
import BResourcePlanningCalendar from "@/components/BResourcePlanningCalendar.vue";
import { useCachedResource } from "@/composables/resource";
import { hasFeature, usePortalSettings } from "@/composables/settings";
import { isGuest } from "@/composables/session";
import {
  BButtonCard,
  BHeader,
  BHeader2,
  BLayoutGrid,
  BLayoutPage,
  BRichCard
} from "@/dokos-ui";
import BLayout from "@/dokos-ui/components/layout/BLayout.vue";
import { booking_event_t, website_item_t, item_booking_t } from "@/types";
import { useScreenSize } from "@/composables/screen"
import { useSelectedCustomer } from "@/composables/useCustomer";

const { data: resources } = useCachedResource<website_item_t[]>(
  "bookings.ui.api.list_resources",
  computed(() => ({ party: useSelectedCustomer().value, limit: 3 })),
);

const { data: events } = useCachedResource<booking_event_t[]>(
  "bookings.ui.api.list_events",
  computed(() => ({ party: useSelectedCustomer().value })),
);

const { data: bookings } = useCachedResource<item_booking_t[]>(
  "bookings.ui.api.list_bookings",
  computed(() => ({ party: useSelectedCustomer().value })),
);

const registered_events = computed(() => {
  return events.value?.filter(e => {
    return e.registered_by_me;
  }) ?? [];
});

const screen = useScreenSize()
const portalSettings = usePortalSettings();

// The planning calendar can be restricted to logged-in users via Booking Settings.
const showPlanningCalendar = computed(
  () => !portalSettings.value.planning_login_required || !isGuest(),
);
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('Home')" />

      <section>
        <BHeader2> {{ __("Quick links") }} </BHeader2>
        <BLayoutGrid child-size="280px">
          <BButtonCard
            v-if="hasFeature('bookings')"
            :to="{ name: 'Resources' }"
            theme="white"
            icon="clock#shade.text-primary"
            :title="__('Reservations')"
          >
            {{ __("Book rooms and equipment") }}
          </BButtonCard>
          <BButtonCard
            v-if="hasFeature('events')"
            :to="{ name: 'Events' }"
            theme="white"
            icon="calendar#shade.text-primary"
            :title="__('Events')"
          >
            {{ __("Take part in events") }}
          </BButtonCard>
          <BButtonCard
            v-if="hasFeature('contracts')"
            :to="{ name: 'Contracts' }"
            theme="white"
            icon="pen-tool#shade.text-primary"
            :title="__('Contracts')"
          >
            {{ __("Sign or terminate contracts") }}
          </BButtonCard>
        </BLayoutGrid>
      </section>

      <section>
        <template v-if="!screen.isMobileView.value && showPlanningCalendar">
          <BHeader2> {{ __("Calendar") }} </BHeader2>
          <BResourcePlanningCalendar/>
        </template>
      </section>

      <section>
        <template v-if="bookings?.length">
          <BHeader2> {{ __("My bookings") }} </BHeader2>
          <BLayoutGrid>
            <BBookingCard
              v-for="bkg in bookings"
              :booking="bkg"
            />
            <BSeeAllRichCard :to="{ name: 'My Bookings' }" />
          </BLayoutGrid>
        </template>
        <template v-else-if="resources?.length">
          <BHeader2> {{ __("Reservations") }} </BHeader2>
          <BLayoutGrid>
            <BResourceCard
              compact
              v-for="itm in resources?.slice(0, 3)"
              :itm="itm"
            />
            <BSeeAllRichCard :to="{ name: 'Resources' }" />
          </BLayoutGrid>
        </template>
      </section>

      <section>
        <template v-if="registered_events?.length">
          <BHeader2> {{ __("My events") }} </BHeader2>
          <BLayoutGrid>
            <BRichCard
              compact
              v-for="evt in registered_events?.slice(0, 3)"
              :title="evt.subject"
              :image="evt.image"
              :to="{ name: 'Event', params: { id: evt.id } }"
            >
              <template #subtitle>
                <BFormattedDatetime :date="new Date(evt.starts_on)" />
              </template>
            </BRichCard>
            <BSeeAllRichCard :to="{ name: 'Events' }" />
          </BLayoutGrid>
        </template>
        <template v-else-if="events?.length">
          <BHeader2> {{ __("Events") }} </BHeader2>
          <BLayoutGrid>
            <BRichCard
              compact
              v-for="evt in events?.slice(0, 3)"
              :title="evt.subject"
              :image="evt.image"
              :to="{ name: 'Event', params: { id: evt.id } }"
            >
              <template #subtitle>
                <BFormattedDatetime :date="new Date(evt.starts_on)" />
              </template>
            </BRichCard>
            <BSeeAllRichCard :to="{ name: 'Events' }" />
          </BLayoutGrid>
        </template>
      </section>
    </BLayoutPage>
  </BLayout>
</template>
