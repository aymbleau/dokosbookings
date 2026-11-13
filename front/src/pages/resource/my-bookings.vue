<script setup lang="ts">
import { formatDateTimeRange, ymd } from "@/composables/datetime";
import { isPeriodOnDay } from "@/composables/day";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { BHeader, BLayout, BLayoutPage } from "@/dokos-ui";
import StatusBadge from "@/components/list/StatusBadge.vue";
import ListFilters from "@/components/list/ListFilters.vue";
import ListLoadMore from "@/components/list/ListLoadMore.vue";
import ListLoading from "@/components/list/ListLoading.vue";
import { ListView, createListResource } from "frappe-ui";
import { h, watch } from "vue";
import { useRouter } from "vue-router";

const nowDate = ymd(new Date());

const COLUMNS = [
  {
    label: __("Resource"),
    getLabel: ({ row }) => row.label || row.booking_resource,
  },
  {
    label: __("Date"),
    getLabel: ({ row }) => {
      const start = new Date(row.starts_on);
      const end = new Date(row.ends_on);
      const period = formatDateTimeRange(start, end);
      // The date is left out for a booking of the day: say it is today.
      return isPeriodOnDay(start, end) ? __("Today, {0}", [period]) : period;
    },
  },
  {
    label: __("Status"),
    prefix: ({ row }) => h(StatusBadge, { status: row.status, variant: "subtle" }),
  },
  {
    label: __("Reference"),
    getLabel: ({ row }) => row.name,
  },
];

const FILTERS = [
  {
    label: __("Upcoming"),
    filters: {
      ends_on: [">=", nowDate],
      status: ["not in", ["In cart", "Cancelled"]],
    },
  },
  {
    label: __("Past"),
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
    title: __("No bookings"),
    description: __("You have no bookings yet."),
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
      <BHeader :title="__('My bookings')" :back-to="{ name: 'Resources' }" />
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
