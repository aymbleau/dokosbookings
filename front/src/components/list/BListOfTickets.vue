<script setup lang="ts">
import { ListView, createListResource } from "frappe-ui";
import { h, watch } from "vue";
import StatusBadge from "./StatusBadge.vue";
import ListLoadMore from "./ListLoadMore.vue";
import ListLoading from "./ListLoading.vue";
import { BButton } from "@/dokos-ui";
import { formatDate } from "@/composables/datetime";
import { useSelectedCustomer } from "@/composables/useCustomer";

const rowStatus = (row: any) => {
  return row.status;
};

const COLUMNS = [
  {
    label: __("Subject"),
    width: 3,
    getLabel: ({ row }) => row.subject,
  },
  {
    label: __("Status"),
    prefix({ row }) {
      return h(StatusBadge, { status: rowStatus(row) });
    },
  },
  {
    label: __("Date"),
    getLabel: ({ row }) => formatDate(new Date(row.creation)),
  },
  {
    label: "",
    prefix: ({ row }) => {
      return h(
        BButton,
        {
          to: { name: "Ticket", params: { id: row.name } },
          // leadingIcon: "pen-tool.-rotate-90",
        },
        () => [__("View ticket")],
      )
    },
  },
];

const options = {
  selectable: false,
  showTooltip: false,
  resizeColumn: false,
  emptyState: {
    title: __("The list is empty"),
  },
};

const resource = createListResource({
  url: "bookings.ui.api.get_list",
  cache: ["bookings.ui.api.get_list", "Issue"],
  doctype: "Issue",
  fields: "*",
  pageLength: 20,
});

watch(useSelectedCustomer(), () => resource.reload());
</script>

<template>
  <ListLoading :resource="resource" />
  <ListView v-if="resource.data" :columns="COLUMNS" :rows="resource.data" :options="options" row-key="name" />
  <ListLoadMore :resource="resource" />
</template>
