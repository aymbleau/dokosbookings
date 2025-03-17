<script setup lang="ts">
import { ListView, createListResource } from "frappe-ui";
import { h, watch } from "vue";
import StatusBadge from "./StatusBadge.vue";
import ListLoadMore from "./ListLoadMore.vue";
import ListLoading from "./ListLoading.vue";
import { BButton } from "@/dokos-ui";
import { formatDate } from "@/composables/datetime";
import { useSelectedCustomer } from "@/composables/useCustomer";

const nowDate = new Date().toISOString().slice(0, 10);

const rowStatus = (row: any) => {
  return row.status;
};

const COLUMNS = [
  {
    label: "Sujet",
    width: 3,
    prefix: ({ row }) => {
      return h("div", { class: "flex gap-2" }, [
          row.subject,
          h(
            BButton,
            {
              to: { name: "Ticket", params: { id: row.name } },
              // leadingIcon: "pen-tool.-rotate-90",
            },
            () => ["Voir le ticket"],
          ),
      ]);
    },
  },
  {
    label: "Statut",
    prefix({ row }) {
      return h(StatusBadge, { status: rowStatus(row) });
    },
  },
  {
    label: "Date",
    getLabel: ({ row }) => formatDate(new Date(row.creation)),
  },
];

const options = {
  selectable: false,
  showTooltip: false,
  resizeColumn: false,
  emptyState: {
    title: "La liste est vide",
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
  <ListView
    v-if="resource.data"
    :columns="COLUMNS"
    :rows="resource.data"
    :options="options"
    row-key="name"
  />
  <ListLoadMore :resource="resource" />
</template>
