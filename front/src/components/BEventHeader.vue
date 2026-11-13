<script setup lang="ts">
import { getIcsUrl } from "@/composables/events";
import { booking_event_t, Resource } from "@/types";
import { computed } from "vue";
import { BButton, BHeader, BHeader1, BHeaderActions } from "@/dokos-ui";
import BSaveButton from "./BSaveButton.vue";
import BOpenInDeskButton from "./edit/BOpenInDeskButton.vue";
import BXEditBoundary from "./edit/BXEditBoundary.vue";
import BXEditModal from "./edit/BXEditModal.vue";
import BEventStatusBadge from "./BEventStatusBadge.vue";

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
          <BEventStatusBadge :status="event.status" />
          <BXEditModal
            :res="res"
            fieldname="subject"
            :value="event.subject"
            :title="__('Edit the event title')"
            :label="__('Title')"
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
        v-if="
          event?.allow_registrations &&
          !event.capacity_info?.is_full &&
          !event.capacity_info?.registration_closed
        "
      >
        {{ __('Register') }}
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
      <BSaveButton
        :res="res"
        no-title />
    </BHeaderActions>
  </BHeader>
</template>
