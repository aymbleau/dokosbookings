<script setup lang="ts">
import { getIcsUrl } from "@/composables/events";
import { booking_event_t, Resource } from "@/types";
import { computed } from "vue";
import BButton from "./BButton.vue";
import BHeader from "./BHeader.vue";
import BHeader1 from "./BHeader1.vue";
import BHeaderActions from "./BHeaderActions.vue";
import BSaveButton from "./BSaveButton.vue";
import BOpenInDeskButton from "./edit/BOpenInDeskButton.vue";
import BXEditBoundary from "./edit/BXEditBoundary.vue";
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
