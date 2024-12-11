<script setup lang="ts">
import BButton from "@/components/BButton.vue";
import BButtonCard from "@/components/BButtonCard.vue";
import BEventHeader from "@/components/BEventHeader.vue";
import BHeader2 from "@/components/BHeader2.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutBasicGrid from "@/components/BLayoutBasicGrid.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BMapIframe from "@/components/BMapIframe.vue";
import BXButtons from "@/components/edit/BXButtons.vue";
import BXEditBoundary from "@/components/edit/BXEditBoundary.vue";
import { provideEditHandle } from "@/composables/editBoundary";
import { getIcsUrl } from "@/composables/events";
import { useResource } from "@/composables/resource";
import { booking_event_t } from "@/types";
import { computed } from "vue";

const props = defineProps<{
  id: string;
}>();

const { res, data: event } = useResource<booking_event_t>(
  "bookings.ui.api.get_event",
  computed(() => ({ id: props.id })),
);

const handle = provideEditHandle({ res, doctype: "Event" });
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="event">
      <template v-if="event.image" #intro>
        <img
          class="object-cover md:hidden h-[30vh] w-full hover:object-contain"
          :src="event.image"
        />
      </template>

      <BEventHeader :res="res" />

      <main>
        <BXEditBoundary
          :res="res"
          doctype="Event"
          :initialValues="{ description: event.description }"
        >
          <template #default="{ handle }">
            <div class="flex items-center gap-2">
              <BHeader2 class="!p-0"> Description </BHeader2>
              <BXButtons />
            </div>

            <BTextEditor
              v-if="handle.inEditMode"
              v-model="handle.updates.description"
            />
            <p
              v-else-if="event.description"
              class="BTextEditor"
              v-html="event.description"
            />
          </template>
        </BXEditBoundary>

        <br />

        <BMapIframe
          inert
          class="aspect-[3]"
          :lat="48.89142335374138"
          :lon="2.3192954063415527"
        />

        <br />

        <BHeader2> Plus d'actions </BHeader2>
        <div class="flex flex-wrap gap-2">
          <BButton
            class="flex-1"
            size="xl"
            theme="blue"
            variant="soft"
            leading-icon="check-square"
            :to="{ name: 'EventRegister', params: { eventId: event.id } }"
            v-if="event?.allow_registrations"
          >
            M'inscrire à l'évènement
          </BButton>
          <BButton
            class="flex-1"
            size="xl"
            theme="orange"
            variant="soft"
            leading-icon="calendar"
            v-if="event?.id"
            :href="getIcsUrl(event?.id)"
          >
            Ajouter à mon calendrier
          </BButton>
          <BButton
            class="flex-1"
            size="xl"
            theme="pink"
            variant="soft"
            leading-icon="heart"
          >
            Enregistrer pour plus tard
          </BButton>
        </div>
      </main>
    </BLayoutPage>
  </BLayout>
</template>
