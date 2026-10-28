<script setup lang="ts">
import { booking_event_t, Resource } from "@/types";
import { computed } from "vue";
import { createResource } from "frappe-ui";
import { BBadge, BButton, BHeader2 } from "@/dokos-ui";

const props = defineProps<{
  res: Resource<booking_event_t>;
}>();

const myRegistrations = computed(() => {
  return props.res.data?.registrations ?? [];
});

const showRegistrationList = true;
// The event flag is a Check field (0/1); the server refuses cancellation when it is off.
const allowCancellations = computed(() => Boolean(props.res.data?.allow_cancellations));

const __ = (x) => {
  return (
    {
      "My registrations": "Mes inscriptions",
      Cancel: "Annuler",
      Cancelled: "Annulé",
      Refunded: "Remboursé",
      Unpaid: "Non payé",
      Confirmed: "Confirmée",
      Paid: "Payé",
      "Full Name": "Nom complet",
      Status: "Statut",
      Actions: "Actions",
      "In Cart": "Dans le panier",
    }[x] ?? x
  );
};

const actions = {
  cancel: createResource({
    url: "bookings.bookings.doctype.event_registration.event_registration.cancel_registration_by_name",
    onSuccess() {
      props.res.reload();
    },
  }),
};

const loading = computed(() => {
  return Object.values(actions).some((r) => r.loading);
});

function cancelOneRegistration(name) {
  if (confirm("Annuler mon inscription ?")) {
    actions.cancel.fetch({ name });
  }
}
</script>

<template>
  <div v-if="res.data">
    <div
      v-if="myRegistrations && myRegistrations.length && showRegistrationList"
    >
      <BHeader2>
        {{ __("My registrations") }}
      </BHeader2>

      <table class="registration-list">
        <thead>
          <tr class="sr-only">
            <th>{{ __("Full Name") }}</th>
            <th>{{ __("Status") }}</th>
            <th>{{ __("Actions") }}</th>
          </tr>
        </thead>

        <tbody>
          <tr
            v-for="reg in myRegistrations"
            :key="reg.name"
            class="registration-line"
            :data-name="reg.name"
            :data-docstatus="reg.docstatus"
            :data-payment-status="reg.payment_status"
          >
            <td>
              <span class="registration-line__title">
                {{ reg.first_name }} {{ reg.last_name }}
              </span>
            </td>

            <td>
              <template v-if="reg.docstatus === 0">
                <BBadge theme="orange">
                  {{ __("In Cart") }}
                </BBadge>
              </template>
              <template v-if="reg.docstatus === 1">
                <template v-if="reg.amount">
                  <BBadge theme="gray">
                    {{ __(reg.payment_status || "Unpaid") }}
                  </BBadge>
                </template>
                <template v-else>
                  <BBadge theme="green" v-if="reg.docstatus == 1">
                    Confirmée
                  </BBadge>
                </template>
              </template>
              <template v-if="reg.docstatus === 2">
                <BBadge
                  v-if="reg.amount && reg.payment_status === 'Paid'"
                  theme="red"
                >
                  {{ __("Cancelled") }}
                </BBadge>
                <BBadge
                  v-else-if="reg.amount && reg.payment_status === 'Refunded'"
                  theme="green"
                >
                  {{ __("Refunded") }}
                </BBadge>
                <BBadge v-else theme="gray">
                  {{ __("Cancelled") }}
                </BBadge>
              </template>
            </td>

            <td>
              <BButton
                v-if="
                  allowCancellations &&
                  /* reg.docstatus === 0 || */ reg.docstatus === 1
                "
                size="sm"
                theme="red"
                variant="soft"
                trailing-icon="x"
                @click="cancelOneRegistration(reg.name)"
                :disabled="loading"
              >
                {{ __("Cancel") }}
              </BButton>
            </td>
          </tr>
        </tbody>
      </table>
    </div>
  </div>
</template>

<style>
.registration-list {
  @apply block;
}
.registration-list tbody {
  @apply flex flex-col gap-2;
}
.registration-line {
  @apply flex gap-2 p-2 rounded-lg bg-gray-500/5 border;
}
.registration-line__title {
  @apply font-semibold;
}
</style>
