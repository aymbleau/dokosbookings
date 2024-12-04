<script setup lang="ts">
import { booking_event_t, Resource } from "@/types";
import { computed } from "vue";
import BIcon from "./BIcon.vue";
import { formatDateTimeRange } from "@/composables/datetime";
import { strip } from "@/composables/strip";
import BEventHeaderMeta from "./BEventHeaderMeta.vue";
import BButton from "./BButton.vue";
import BHeader1 from "./BHeader1.vue";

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

const icalUrl = computed(() => {
  if (!event.value) return;
  const url = new URL(
    "/api/method/bookings.ui.api.download_ical",
    window.location.origin,
  );
  url.searchParams.append("id", event.value?.id);
  return url.href;
});
</script>

<template>
  <header v-if="event" class="grid grid-cols-12 gap-5">
    <div class="col-span-6 max-md:col-span-12 text-balance">
      <BHeader1 class="mb-1">
        {{ event.subject }}
      </BHeader1>

      <div class="mb-6 font-semibold">
        <span class="pb-1 border-b-2">
          <span class="opacity-75">Organisé par</span>
          <RouterLink :to="{ name: 'Events', params: { category: 'test' } }">
            mon superbe lieu
          </RouterLink>
        </span>
      </div>

      <div class="flex flex-col items-start gap-2">
        <BEventHeaderMeta icon="calendar" label="Date" as="div">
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

      <div class="flex flex-col items-start gap-2 -ml-0.5 mt-6">
        <BButton
          size="lg"
          theme="blue"
          variant="soft"
          leading-icon="check-square"
          :to="{ name: 'EventRegister', params: { eventId: event.id } }"
          v-if="event.allow_registrations"
        >
          M'inscrire à l'évènement
        </BButton>
        <BButton
          size="lg"
          theme="orange"
          variant="soft"
          leading-icon="calendar"
          v-if="icalUrl"
          :href="icalUrl"
        >
          Ajouter à mon calendrier
        </BButton>
        <BButton size="lg" theme="pink" variant="soft" leading-icon="heart">
          Enregistrer pour plus tard
        </BButton>
      </div>
    </div>

    <div
      v-if="event.image"
      class="flex justify-center items-center flex-1 col-span-6 max-md:hidden"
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
  </header>
</template>
