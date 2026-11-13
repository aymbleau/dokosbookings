<script setup lang="ts">
import BEventAttachments from "@/components/BEventAttachments.vue";
import BEventHeader from "@/components/BEventHeader.vue";
import BEventMetaItems from "@/components/BEventMetaItems.vue";
import BFormattedRate from "@/components/BFormattedRate.vue";
import BXButtons from "@/components/edit/BXButtons.vue";
import BXEditBoundary from "@/components/edit/BXEditBoundary.vue";
import { provideEditHandle } from "@/composables/editBoundary";
import { formatCurrency } from "@/composables/format";
import { useCachedResource } from "@/composables/resource";
import { strip } from "@/composables/strip";
import { BBadge, BButton, BButtonCard, BHeader2, BIcon, BLayout, BLayoutPage, BMapIframe, BTextEditor } from "@/dokos-ui";
import { booking_event_t } from "@/types";
import { computed } from "vue";

const props = defineProps<{
  id: string;
}>();

const { res, data: event } = useCachedResource<booking_event_t>(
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
      <BEventMyRegistrations :res="res" />

      <main>
        <div class="grid grid-cols-12 max-md:flex flex-col gap-5">
          <div class="col-span-7">
            <div class="flex flex-col items-start gap-2">
              <BEventMetaItems :event="event" />
            </div>

            <br />

            <BXEditBoundary
              :res="res"
              doctype="Event"
              :initialValues="{ description: event.description }"
            >
              <template #default="{ handle }">
                <div class="flex items-center gap-2">
                  <BHeader2 class="!p-0" v-if="strip(event.description) || handle.editable"> {{ __("Description") }} </BHeader2>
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

            <BEventAttachments class="mt-6" :attachments="event.attachments ?? []" />
          </div>
          <div class="col-span-5 flex flex-col">
            <img v-if="event.image" class="mb-16 rounded" :src="event.image" />

            <BButtonCard
              class="sticky top-0 ml-auto"
              icon="check-square#shade.text-blue-700"
              :title="__('Register')"
              :to="{ name: 'EventRegister', params: { eventId: event.id } }"
              v-if="
                event?.allow_registrations &&
                !event.capacity_info?.is_full &&
                !event.capacity_info?.registration_closed
              "
            >
              <div class="flex flex-col gap-2">
                <BBadge
                  class="self-start font-semibold"
                  v-if="event.registration_item"
                >
                  <BIcon name="tag" size="size-[1em] mr-1" />
                  <BFormattedRate
                    :formattedRate="
                      formatCurrency(
                        event.registration_item.rate,
                        event.registration_item.currency,
                      )
                    "
                  />
                </BBadge>

                <BBadge class="self-start" size="sm" v-if="event.capacity_info?.has_limit">
                  {{ __("{0} places left", [event.capacity_info?.free]) }}
                </BBadge>

                <BBadge class="self-start" size="sm" v-if="event.registrations?.length">
                  {{ __("You have already booked {0} places", [event.registrations?.length]) }}
                </BBadge>

                <BButton
                  as="div"
                  theme="blue"
                  variant="soft"
                  class="self-start mb-2"
                >
                  {{ __("Register for this event") }}
                </BButton>
              </div>
            </BButtonCard>
          </div>
        </div>

        <br />

        <div v-if="event.published_address_geolocation" class="aspect-[3] relative">
          <BMapIframe
            class="absolute w-full h-full"
            inert
            :lat="event.published_address_geolocation.lat"
            :lon="event.published_address_geolocation.lon"
          />
        </div>

        <!--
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
          <BSaveButton class="flex-1" size="xl" variant="soft">
            Enregistrer pour plus tard
          </BSaveButton>
        </div>
        -->
      </main>
    </BLayoutPage>
  </BLayout>
</template>
