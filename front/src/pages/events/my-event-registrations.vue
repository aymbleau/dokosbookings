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

const DOCSTATUS_MAP: Record<number, "Draft" | "Confirmed" | "Cancelled"> = {
  0: "Draft",
  1: "Confirmed",
  2: "Cancelled",
};

function docstatusToStatus(docstatus: number) {
  return DOCSTATUS_MAP[docstatus] ?? "Draft";
}

const COLUMNS = [
  {
    label: __("Event"),
    getLabel: ({ row }) => row.event_subject || row.event,
  },
  {
    label: __("Date"),
    getLabel: ({ row }) =>
      row.event_starts_on
        ? formatDateTimeRange(
            new Date(row.event_starts_on),
            row.event_ends_on ? new Date(row.event_ends_on) : undefined,
          )
        : "",
  },
  {
    label: __("Registrant"),
    getLabel: ({ row }) => `${row.first_name} ${row.last_name}`,
  },
  {
    label: __("Status"),
    prefix: ({ row }) => h(StatusBadge, { status: docstatusToStatus(row.docstatus), variant: "subtle" }),
  },
  {
    label: __("Payment"),
    getLabel: ({ row }) => row.payment_status || "-",
  },
];

const FILTERS = [
  {
    label: __("Upcoming"),
    filters: { filter_type: "upcoming" },
  },
  {
    label: __("Past"),
    filters: { filter_type: "past" },
  },
];

const router = useRouter();

const options = {
  selectable: false,
  showTooltip: false,
  resizeColumn: false,
  emptyState: {
    title: __("No registrations"),
    description: __("You have not registered for any event yet."),
  },
  onRowClick: (row) => {
    router.push({
      name: "Event",
      params: { id: row.event },
    });
  },
};

const resource = createListResource({
  url: "bookings.ui.api.list_event_registrations",
  cache: ["bookings.ui.api.list_event_registrations", "Event Registration"],
  doctype: "Event Registration",
  fields: "*",
  pageLength: 25,
});

watch(useSelectedCustomer(), () => resource.reload());
</script>

<template>
  <BLayout>
    <BLayoutPage>
      <BHeader :title="__('My registrations')" :back-to="{ name: 'Events' }" />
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
