<script setup lang="ts">
import BButton from "@/components/BButton.vue";
import BEventHeader from "@/components/BEventHeader.vue";
import BHeader from "@/components/BHeader.vue";
import BHeader1 from "@/components/BHeader1.vue";
import BHeaderActions from "@/components/BHeaderActions.vue";
import BInput from "@/components/BInput.vue";
import BLayout from "@/components/BLayout.vue";
import BLayoutPage from "@/components/BLayoutPage.vue";
import BMapIframe from "@/components/BMapIframe.vue";
import BRichCard from "@/components/BRichCard.vue";
import { booking_event_t, Resource } from "@/types";
import { watchImmediate } from "@vueuse/core";
import { createResource } from "frappe-ui";
import { computed } from "vue";

const props = defineProps<{
  id: string;
}>();

const res: Resource<booking_event_t> = createResource({
  url: "bookings.ui.api.get_event",
});

const event = computed(() => res.data);

watchImmediate(
  () => props.id,
  (id) => res.fetch({ id }),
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
