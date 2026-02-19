<script setup lang="ts">
import { formatDateTimeRange } from "@/composables/datetime";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import StatusBadge from "@/components/list/StatusBadge.vue";
import ListFilters from "@/components/list/ListFilters.vue";
import ListLoadMore from "@/components/list/ListLoadMore.vue";
import ListLoading from "@/components/list/ListLoading.vue";
import { ListView, createListResource } from "frappe-ui";
import { h, watch } from "vue";
import { useRouter } from "vue-router";

const nowDate = new Date().toISOString().slice(0, 10);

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
    prefix: ({ row }) => h(StatusBadge, { status: row.status, variant: "subtle" }),
  },
  {
    label: "Référence",
    getLabel: ({ row }) => row.name,
  },
];

const FILTERS = [
  {
    label: "À venir",
    filters: {
      ends_on: [">=", nowDate],
      status: ["not in", ["In cart", "Cancelled"]],
    },
  },
  {
    label: "Passées",
    filters: {
      ends_on: ["<", nowDate],
      status: ["not in", ["In cart"]],
    },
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
      params: { bookingId: row.name },
    });
  },
};

const resource = createListResource({
  url: "bookings.ui.api.get_list",
  cache: ["bookings.ui.api.get_list", "Resource Booking"],
  doctype: "Resource Booking",
  fields: "*",
  pageLength: 25,
});

watch(useSelectedCustomer(), () => resource.reload());
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader title="Mes réservations" :back-to="{ name: 'Resources' }" />
      <ListFilters :resource="resource" :filters="FILTERS" class="mb-4" />
      <ListLoading :resource="resource" />
      <ListView
        v-if="resource.data"
        :columns="COLUMNS"
        :rows="resource.data"
        :options="options"
        row-key="name"
      />
      <ListLoadMore :resource="resource" />
    </BLayoutPage>
  </BLayout>
</template>
