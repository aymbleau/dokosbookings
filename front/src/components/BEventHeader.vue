<script setup lang="ts">
import { formatDateTimeRange } from "@/composables/datetime";
import { strip } from "@/composables/strip";
import { booking_event_t, Resource } from "@/types";
import { computed, ref } from "vue";
import BButton from "./BButton.vue";
import BEventHeaderMeta from "./BEventHeaderMeta.vue";
import BHeader1 from "./BHeader1.vue";
import BLayoutBasicGrid from "./BLayoutBasicGrid.vue";
import { getIcsUrl } from "@/composables/events";
import BHeader from "./BHeader.vue";
import BHeaderActions from "./BHeaderActions.vue";
import BSaveButton from "./BSaveButton.vue";
import BInput from "./BInput.vue";
import BEditGroup from "./BEditGroup.vue";
import BXEditBoundary from "./edit/BXEditBoundary.vue";
import BXButtons from "./edit/BXButtons.vue";
import BXEditButton from "./edit/BXEditButton.vue";
import BXEditModal from "./edit/BXEditModal.vue";

const props = defineProps<{
  res: Resource<booking_event_t>;
}>();

const event = computed(() => props.res.data);
</script>

<template>
  <BHeader class="mb-1" :title="event.subject">
    <template #title>
      <BXEditBoundary
        :res="res"
        doctype="Event"
        :initialValues="{ title: event.subject }"
      >
        <template #default="{ handle }">
          <div class="flex-col max-w-3xl">
            <BHeader1 class="text-balance">
              {{ event.subject }}
            </BHeader1>
            <BXEditModal
              :res="res"
              fieldname="subject"
              :value="event.subject"
              title="Modifier le titre de l'évènement"
              label="Titre"
            />
          </div>
        </template>
      </BXEditBoundary>
    </template>
    <BHeaderActions>
      <BOpenInDeskButton :doc="res.data" />
      <BButton
        theme="blue"
        variant="soft"
        leading-icon="check-square"
        :to="{ name: 'EventRegister', params: { eventId: event.id } }"
        v-if="event?.allow_registrations"
      >
        M'inscrire
      </BButton>
      <BButton
        theme="orange"
        variant="soft"
        leading-icon="calendar"
        v-if="event?.id"
        :href="getIcsUrl(event?.id)"
      >
        <!-- Ajouter à mon calendrier -->
      </BButton>
      <BSaveButton no-title />
    </BHeaderActions>
  </BHeader>
</template>
