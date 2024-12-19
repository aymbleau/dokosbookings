<script setup lang="ts">
import BGenericForm from "@/components/BGenericForm.vue";
import BHeader from "@/components/BHeader.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import { useCachedResource } from "@/composables/resource";
import { strip } from "@/composables/strip";
import { refreshCart } from "@/composables/useCart";
import { useAuthStore } from "@/stores/auth";
import { booking_event_t } from "@/types";
import { computed } from "vue";

const user = useAuthStore();

const props = defineProps<{
  eventId?: string;
}>();

const { res, data: event } = useCachedResource<booking_event_t>(
  "bookings.ui.api.get_event",
  computed(() => ({ id: props.eventId })),
);
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="event">
      <BHeader
        :back-to="{ name: 'Event', params: { id: eventId } }"
        title="S'inscrire"
      />

      <section>
        <BHeader2 class="mb-1"> Évènement </BHeader2>

        <div>
          <div class="font-semibold">{{ event.subject }}</div>
          <div
            class="mt-2 p-2 rounded bg-gray-100"
            v-if="strip(event.description)"
          >
            <div
              class="max-h-32 overflow-hidden text-sm line-clamp-4 ForceSmallText"
              v-html="event.description"
            />
          </div>
        </div>
      </section>

      <section>
        <BHeader2 class="mb-1"> Mes coordonnées </BHeader2>
        <BGenericForm
          url="bookings.ui.api.get_event_registration_form"
          :params="{ event: event.id }"
          @saved="refreshCart()"
        >
          <template #after="{ res }">
            <div v-if="res?.error?.exc_type">
              <div
                class="p-4 rounded border border-orange-400 bg-orange-100 text-orange-900"
              >
                Impossible de s'inscrire à cet événement
              </div>
            </div>
          </template>
        </BGenericForm>
      </section>
    </BLayoutPage>
  </BLayout>
</template>

<style>
.ForceSmallText * {
  font-size: inherit !important;
  line-height: inherit !important;
  font-weight: inherit !important;
}
</style>
