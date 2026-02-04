<script setup lang="ts">
import { formatDateTimeRange } from "@/composables/datetime";
import { useCachedResource } from "@/composables/resource";
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import { Badge, ListView, Tabs } from "frappe-ui";
import { item_booking_t } from "@/types";
import { computed, h, ref } from "vue";
import { useRouter } from "vue-router";

const activeTab = ref(0);
const TABS = [
  { label: "À venir", value: "upcoming" },
  { label: "Passées", value: "past" },
];
const filterType = computed(() => TABS[activeTab.value]?.value ?? "upcoming");

const { res: resource } = useCachedResource<item_booking_t[]>(
  "bookings.ui.api.list_bookings",
  computed(() => ({ filter_type: filterType.value })),
);

function getStatusTheme(status: string): string {
  switch (status) {
    case "Not Confirmed":
    case "Non confirmé":
      return "orange";
    case "Confirmed":
    case "Confirmé":
      return "green";
    case "In Cart":
    case "Dans le panier":
    case "Cancelled":
      return "red";
    default:
      return "gray";
  }
}

const COLUMNS = [
  {
    label: "Ressource",
    getLabel: ({ row }) => row.label || row.booking_resource,
  },
  {
    label: "Date",
    getLabel: ({ row }) =>
      formatDateTimeRange(
        new Date(row.starts_on),
        new Date(row.ends_on),
      ),
  },
  {
    label: "Statut",
    prefix: ({ row }) =>
      h(Badge, { label: row.status, theme: getStatusTheme(row.status), variant: "subtle" }),
  },
  {
    label: "Référence",
    getLabel: ({ row }) => row.name,
  },
];

const router = useRouter();

const options = {
  selectable: false,
  showTooltip: false,
  resizeColumn: false,
  emptyState: {
    title: "Aucune réservation",
    description: "Vous n'avez pas encore de réservation.",
  },
  onRowClick: (row) => {
    router.push({
      name: "Booking",
      params: {
        bookingId: row.name,
      },
    });
  },
};
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes réservations" :back-to="{ name: 'Resources' }" />
      <Tabs v-model="activeTab" :tabs="TABS" />
      <ListView
        v-if="resource?.data"
        :columns="COLUMNS"
        :rows="resource.data"
        :options="options"
        row-key="name"
      />
    </BLayoutPage>
  </BLayout>
</template>
