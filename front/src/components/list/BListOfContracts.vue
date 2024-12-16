<script setup lang="ts">
import { ListView, createListResource } from "frappe-ui";
import { h, watch } from "vue";
import StatusBadge from "./StatusBadge.vue";
import DownloadLink from "./DownloadLink.vue";
import ListLoadMore from "./ListLoadMore.vue";
import ListLoading from "./ListLoading.vue";
import BButton from "@/components/BButton.vue";
import { formatDate } from "@/composables/datetime";
import { formatCurrency } from "@/composables/format";
import CancelContractButton from "./CancelContractButton.vue";
import { useSelectedCustomer } from "@/composables/useCustomer";

const nowDate = new Date().toISOString().slice(0, 10);

const isSignable = (row: any) => {
  if (row.status == "Pending" || row.status == "Pending Signature") {
    return true;
  }
  return false;
};

const isCancellable = (row: any) => {
  if (row.status == "Active") {
    return true;
  }
  return false;
};

const rowStatus = (row: any) => {
  return row.status;
};

const COLUMNS = [
  {
    label: "Name",
    width: 3,
    prefix: ({ row }) => {
      return h("div", { class: "flex gap-2" }, [
        h(DownloadLink, { href: row.print_url }, () => [row.name]),
        isSignable(row) &&
          h(BButton, { href: row.sign_url, leadingIcon: "pen-tool" }, () => [
            "Signer",
          ]),
        isCancellable(row) &&
          h(CancelContractButton, {
            name: row.name,
            onDone: () => resource.reload(),
          }),
      ]);
    },
  },
  {
    label: "Status",
    prefix({ row }) {
      return h(StatusBadge, { status: rowStatus(row) });
    },
  },
  {
    label: "Date de début",
    getLabel: ({ row }) =>
      row.contract_start_date
        ? formatDate(new Date(row.contract_start_date))
        : "",
  },
  {
    label: "Date de fin",
    getLabel: ({ row }) =>
      row.contract_end_date ? formatDate(new Date(row.contract_end_date)) : "",
  },
  {
    label: "Signataire",
    getLabel: ({ row }) => row.signatory,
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
  cache: ["bookings.ui.api.get_list", "Booking Contract"],
  doctype: "Booking Contract",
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
