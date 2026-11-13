<script setup lang="ts">
import { ListView, createListResource } from "frappe-ui";
import { h, watch } from "vue";
import StatusBadge from "./StatusBadge.vue";
import DownloadLink from "./DownloadLink.vue";
import ListFilters from "./ListFilters.vue";
import ListLoadMore from "./ListLoadMore.vue";
import ListLoading from "./ListLoading.vue";
import PayButton from "./PayButton.vue";
import { formatDate } from "@/composables/datetime";
import { formatCurrency } from "@/composables/format";
import { useSelectedCustomer } from "@/composables/useCustomer";

const unpaidStatuses = ["Unpaid", "Overdue"];

const isPayable = (row: any) => {
  return unpaidStatuses.includes(row.status);
};

const COLUMNS = [
  {
    label: __("Name"),
    width: 3,
    prefix: ({ row }) => {
      return h("div", { class: "flex gap-2" }, [
        h(DownloadLink, { href: row.print_url }, () => [row.name]),
        isPayable(row) &&
          h(PayButton, { doctype: row.doctype, name: row.name }),
      ]);
    },
  },
  {
    label: __("Status"),
    prefix({ row }) {
      return h(StatusBadge, { status: row.status });
    },
  },
  {
    label: __("Date"),
    getLabel: ({ row }) =>
      row.posting_date && formatDate(new Date(row.posting_date)),
  },
  {
    label: __("Total excl. tax"),
    getLabel: ({ row }) => formatCurrency(row.net_total, row.currency),
  },
  // {
  //   label: "Tax/VAT",
  //   getLabel: ({ row }) => formatCurrency(row.total_taxes_and_charges, row.currency),
  // },
];

const FILTERS = [
  {
    label: __("All", null, "Invoices filter"),
  },
  {
    label: __("Unpaid invoices"),
    filters: {
      status: ["in", unpaidStatuses],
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
  cache: ["bookings.ui.api.get_list", "Sales Invoice"],
  doctype: "Sales Invoice",
  fields: "*",
  pageLength: 10,
});

watch(useSelectedCustomer(), () => resource.reload());
</script>

<template>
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
</template>
