<script setup lang="ts">
import BookingStatusAlert from "@/components/list/BookingStatusAlert.vue";
import { formatDateTimeRange } from "@/composables/datetime";
import { useCachedResource } from "@/composables/resource";
import { cancelBooking } from "@/composables/bookings";
import { createToast } from "@/utils";
import {
  BHeader,
  BKeyValuePair,
  BLayout,
  BLayoutPage,
} from "@/dokos-ui";
import { Dialog } from "frappe-ui";
import { computed, ref } from "vue";

const props = defineProps<{
  bookingId?: string;
}>();

const { res: bookingRessource, data: booking } = useCachedResource<any>(
  "bookings.ui.api.get_booking",
  computed(() => ({ name: props.bookingId })),
);

const { data: allSettings } = useCachedResource<any>(
  "bookings.ui.api.get_all_settings",
  computed(() => ({})),
);

const showCancelDialog = ref(false);

const isLargeCustomField = (fieldname: string) => {
  if (String(booking.value?.data?.[fieldname]).length > 20) {
    return true;
  }
  return false;
};

function cancel() {
  showCancelDialog.value = true;
}

async function confirmCancel() {
  await cancelBooking.fetch({ id: props.bookingId });

  const shouldRefundCredits = allSettings.value?.booking_settings?.refund_credit;
  const toastTitle = shouldRefundCredits
    ? "Réservation annulée, vos crédits ont été remboursés"
    : "Réservation annulée";

  createToast({
      title: toastTitle,
      icon: "x-circle",
      iconClasses: "stroke-green-600",
    });

  bookingRessource.value.reload();
  showCancelDialog.value = false;
}

const cancelDialogOptions = computed(() => {
  const shouldRefundCredits = allSettings.value?.booking_settings?.refund_credit;
  const creditMessage = shouldRefundCredits
    ? "Vos crédits seront remboursés automatiquement."
    : "Vos crédits ne seront pas remboursés automatiquement.";
  const message = `Êtes vous sur de vouloir annuler cette réservation ? ${creditMessage}`;

  return {
    title: "Confirmation d'Annulation",
    message,
    size: 'lg',
    icon: {
      name: 'alert-triangle',
      appearance: 'warning',
    },
    actions: [
      {
        label: 'Annuler la Réservation',
        variant: 'solid',
        theme: 'red',
        onClick: () => confirmCancel(),
      },
      {
        label: 'Garder la Réservation',
        variant: 'ghost',
        onClick: () => showCancelDialog.value = false,
      },
    ],
  };
});

</script>

<template>
  <BLayout>
    <BLayoutPage v-if="booking?.data?.starts_on">
      <div>
        <BHeader :title="booking.data.title" />
        <div class="w-full font-mono text-2xs opacity-50 pt-2">
          #{{ props.bookingId }}
        </div>
      </div>

      <div class="flex flex-col items-start gap-2">
        <div class="px-3 pb-2">
          <BookingStatusAlert size="lg" :status="booking.data.status" />
        </div>

        <dl class="pl-3 py-1" v-if="booking.custom_fields?.length">
          <div class="booking__custom-field" :class="isLargeCustomField(customField.fieldname) ? '--large' : '--small'
            " v-for="customField in booking.custom_fields">
            <dt>
              {{ customField.label }}
            </dt>
            <dd>
              {{ booking.data[customField.fieldname] }}
            </dd>
          </div>
        </dl>

        <BKeyValuePair icon="calendar" label="Date">
          {{
            formatDateTimeRange(
              new Date(booking.data.starts_on),
              booking.data.ends_on && new Date(booking.data.ends_on),
            )
          }}
        </BKeyValuePair>

        <BKeyValuePair icon="map-pin" label="Ressource">
          {{ booking.data.booking_resource }}
        </BKeyValuePair>

        <BButton v-if="booking.can_cancel" @click="cancel" theme="red" leading-icon="x-octagon"
          size="lg">
          Annuler ma réservation
        </BButton>
      </div>
    </BLayoutPage>

    <Dialog
      :options="cancelDialogOptions"
      v-model="showCancelDialog"
    />
  </BLayout>
</template>

<style>
.booking__custom-field {
  @apply flex items-center gap-2 rounded border-2 px-3 py-1;
}

.booking__custom-field.--small>dd {
  @apply font-bold rounded-full px-3 py-1;
  background: var(--theme-primary-light);
}

.booking__custom-field.--large {
  @apply flex-col !items-start;
}
</style>
