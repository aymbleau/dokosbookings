<script setup lang="ts">
import { useCachedResource } from "@/composables/resource";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { BButton, BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import { ListView } from "frappe-ui";
import { event_registration_t } from "@/types";
import { computed, ref } from "vue";
import { useRouter } from "vue-router";

const nextPage = ref("");

const { res: resource } = useCachedResource<{
  results: event_registration_t[];
  next: string;
}>(
  "bookings.ui.api.list_event_registrations",
  computed(() => ({
    _party: useSelectedCustomer().value,
    after: nextPage.value,
  })),
);

const COLUMNS = [
  {
    label: "Nom",
    getLabel: ({ row }) => row.name,
  },
  {
    label: "Statut du document",
    getLabel: ({ row }) => row.docstatus,
  },
  {
    label: "Montant",
    getLabel: ({ row }) => row.amount,
  },
  {
    label: "Prénom",
    getLabel: ({ row }) => row.first_name,
  },
  {
    label: "Nom de famille",
    getLabel: ({ row }) => row.last_name,
  },
  {
    label: "Statut du paiement",
    getLabel: ({ row }) => row.payment_status,
  },
  {
    label: "Événement",
    getLabel: ({ row }) => row.event,
  },
  {
    label: "Création",
    getLabel: ({ row }) => row.creation,
  },
];

const router = useRouter();

const options = {
  selectable: false,
  showTooltip: false,
  resizeColumn: false,
  emptyState: {
    title: "La liste est vide",
  },
  onRowClick: (row) => {
    router.push({
      name: "Event",
      params: {
        id: row.event,
      },
    });
  },
};
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes inscriptions" :back-to="{ name: 'Events' }" />
      <div v-if="resource?.data">
        <!-- <ListLoading :resource="resource" /> -->
        <ListView
          v-if="resource.data.results"
          :columns="COLUMNS"
          :rows="resource.data.results"
          :options="options"
          row-key="name"
        />
        <div class="text-center" v-if="resource.data.next">
          <BButton @click="nextPage = resource.data.next"> Afficher plus </BButton>
        </div>
      </div>
    </BLayoutPage>
  </BLayout>
</template>
