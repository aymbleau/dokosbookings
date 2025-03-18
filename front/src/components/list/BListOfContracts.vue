<script setup lang="ts">
import { formatDate } from "@/composables/datetime";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { BBadge, BButton, BLayoutGrid, BRichCard } from "@/dokos-ui";
import { ListView, createListResource } from "frappe-ui";
import { h, watch } from "vue";
import CancelContractButton from "./CancelContractButton.vue";
import DownloadLink from "./DownloadLink.vue";
import ListLoadMore from "./ListLoadMore.vue";
import ListLoading from "./ListLoading.vue";
import StatusBadge from "./StatusBadge.vue";

const nowDate = new Date().toISOString().slice(0, 10);

const isSignable = (row: any) => {
  if (row.status == "Pending" || row.status == "Pending Signature") {
    return true;
  }
  return false;
};

const isCancellable = (row: any) => {
  if (row.status == "Active" && !row.termination_requested) {
    return true;
  }
  return false;
};

const rowStatus = (row: any) => {
  return row.status;
};

const COLUMNS = [
  {
    label: "Nom",
    width: 3,
    prefix: ({ row }) => {
      return h("div", { class: "flex gap-2" }, [
        h(DownloadLink, { href: row.print_url }, () => [row.name]),
        isSignable(row) &&
          h(
            BButton,
            {
              to: { name: "Contract", params: { id: row.name } },
              leadingIcon: "pen-tool.-rotate-90",
            },
            () => ["Signer"],
          ),
        isCancellable(row) &&
          h(CancelContractButton, {
            name: row.name,
            onDone: () => resource.reload(),
          }),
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
    label: "Date de début",
    getLabel: ({ row }) =>
      row.contract_start_date
        ? formatDate(new Date(row.contract_start_date))
        : "",
  },
  {
    label: "Date de fin",
    prefix: ({ row }) => {
      if (!row.contract_end_date) {
        return null;
      }
      const text = formatDate(new Date(row.contract_end_date));
      if (row.termination_requested) {
        return h(BBadge, { theme: "red" }, () => [text])
      } else {
        return h("div", {"class": "truncate text-base"}, [text]);
      }
    }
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

const isContractPendingSignature = (doc) =>
  doc?.status == "Pending" || doc?.status == "Pending Signature";

watch(useSelectedCustomer(), () => resource.reload());
</script>

<template>
  <BLayoutGrid
    v-if="resource.data?.filter(isContractPendingSignature)"
    class="mb-8"
  >
    <template v-for="doc in resource.data?.filter(isContractPendingSignature)">
      <BRichCard
        :to="{ name: 'Contract', params: { id: doc.name } }"
        hide-top
        title="Contrat à signer"
      >
        <p class="px-2 text-sm">
          {{ doc.name }}
        </p>
        <div class="p-2 flex items-center justify-end">
          <BButton as="div" theme="primary" trailing-icon="pen-tool.-rotate-90">
            Signer mon contrat
          </BButton>
        </div>
      </BRichCard>
    </template>
  </BLayoutGrid>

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
