<script setup lang="ts">
import BEventHeader from "@/components/BEventHeader.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BMapIframe from "@/components/BMapIframe.vue";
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

      <main class="space-y-2">
        <p v-html="event.description" />

        <BMapIframe
          inert
          class="aspect-[3]"
          :lat="48.89142335374138"
          :lon="2.3192954063415527"
        />
      </main>
    </BLayoutPage>
  </BLayout>
</template>
