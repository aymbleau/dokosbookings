<script setup lang="ts">
import BGenericForm from "@/components/BGenericForm.vue";
import { BBadge, BHeader, BHeader2, BLayout, BLayoutPage } from "@/dokos-ui";
import BFeatureWall from "@/components/util/BFeatureWall.vue";
import BShakeOnChange from "@/components/util/BShakeOnChange.vue";
import { useCachedResource } from "@/composables/resource";
import { isGuest } from "@/composables/session";
import { strip } from "@/composables/strip";
import { refreshCart, useCart } from "@/composables/useCart";
import { booking_event_t } from "@/types";
import { computed, watch } from "vue";

const props = defineProps<{
  eventId?: string;
}>();

const { res, data: event } = useCachedResource<booking_event_t>(
  "bookings.ui.api.get_event",
  computed(() => ({ id: props.eventId })),
);

watch(useCart(), () => res.value?.reload());

const registrationCount = computed(() => ({
  inCart: event.value.registrations?.filter((x) => x.docstatus == 0).length,
  confirmed: event.value.registrations?.filter((x) => x.docstatus == 1).length,
}));
</script>

<template>
  <BLayout>
    <BLayoutPage v-if="event">
      <BHeader
        :back-to="{ name: 'Event', params: { id: eventId } }"
        title="S'inscrire"
      />

      <section class="flex flex-wrap gap-2">
        <BBadge
          size="lg"
          theme="green"
          variant="solid"
          v-if="event.capacity_info?.has_limit"
        >
          Il reste {{ event.capacity_info?.free }} places
        </BBadge>

        <BBadge
          size="lg"
          theme="green"
          variant="soft"
          v-if="registrationCount?.confirmed"
        >
          Vous avez déjà réservé {{ registrationCount?.confirmed }} places
        </BBadge>

        <BBadge
          size="lg"
          theme="orange"
          variant="soft"
          v-if="registrationCount?.inCart"
        >
          Vous avez {{ registrationCount?.inCart }} places dans votre panier
        </BBadge>
      </section>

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

      <section v-if="event.capacity_info?.registration_closed">
        <div class="p-4 rounded border border-orange-400 bg-orange-100 text-orange-900">
          Les inscriptions pour cet événement sont closes.
        </div>
      </section>

      <BFeatureWall
        v-else
        as="section"
        :enabled="isGuest() && (event.registration_item_code || event.registration_item)"
      >
        <template #warning>
          <span><u>Connectez-vous</u> pour vous inscrire</span>
        </template>
        <BHeader2 class="mb-1"> Mes coordonnées </BHeader2>
        <BGenericForm
          url="bookings.ui.api.get_event_registration_form"
          :params="{ event: event.id }"
          @saved="refreshCart(); res?.reload();"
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
          <template #actions>
            <BShakeOnChange v-if="registrationCount?.inCart">
              <BBadge
                class="text-base"
                size="sm"
                theme="orange"
                variant="solid"
                v-if="registrationCount?.inCart"
              >
                Vous avez {{ registrationCount?.inCart }} places dans votre
                panier
              </BBadge>
            </BShakeOnChange>
          </template>
        </BGenericForm>
      </BFeatureWall>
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
