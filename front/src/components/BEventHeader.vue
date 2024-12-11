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

const shortAddress = computed(() =>
  strip(event.value?.published_address_html || "")
    .trim()
    .replace(/(\n+)/g, ", "),
);

const addressLink = computed(() => {
  if (!shortAddress.value) return;
  const url = new URL("https://www.openstreetmap.org/search");
  url.searchParams.set("query", shortAddress.value);
  return url.href;
});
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

  <div v-if="event" class="grid grid-cols-8 gap-5">
    <div class="col-span-5 text-balance">
      <div class="mb-6 font-semibold">
        <span class="pb-1 border-b-2">
          <span class="opacity-75">Organisé par</span>
          <RouterLink :to="{ name: 'Events', params: { category: 'test' } }">
            mon superbe lieu
          </RouterLink>
        </span>
      </div>

      <div class="flex flex-col items-start gap-2">
        <BEventHeaderMeta
          icon="calendar"
          label="Date"
          :href="getIcsUrl(event?.id)"
        >
          {{
            formatDateTimeRange(
              new Date(event.starts_on),
              event.ends_on && new Date(event.ends_on),
            )
          }}
        </BEventHeaderMeta>
        <BEventHeaderMeta
          icon="folder"
          label="Catégorie"
          :to="{ name: 'Events', params: { category: 'test' } }"
        >
          Concerts
        </BEventHeaderMeta>
        <BEventHeaderMeta
          v-if="shortAddress"
          icon="map-pin"
          label="Adresse"
          :href="addressLink"
        >
          {{ shortAddress }}
        </BEventHeaderMeta>
      </div>
    </div>

    <div
      v-if="event.image"
      class="flex flex-col justify-center items-center flex-1 col-span-3 max-md:hidden"
      style="
        height: 0;
        min-height: 100%; /* remove intrinsic height to stretch based on height of sibling */
      "
    >
      <div class="h-full w-full flex justify-center items-start flex-1">
        <img
          :src="event.image"
          class="shadow-xl rounded-sm object-contain min-h-[200px] min-w-[200px] max-h-full max-w-full"
        />
      </div>
    </div>
  </div>
</template>
