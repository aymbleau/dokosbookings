<script setup lang="ts">
import { ListView, createListResource } from "frappe-ui";
import { h, watch, ref } from "vue";
import StatusBadge from "./StatusBadge.vue";
import { BButton } from "@/dokos-ui";
import { formatDate } from "@/composables/datetime";
import { useSelectedCustomer } from "@/composables/useCustomer";
import BListPopover from "@/components/BListPopover.vue";
import BUploadDocumentButton from "./BUploadDocumentButton.vue";

const rowStatus = (row: any) => {
  return row.status;
};

const COLUMNS = [
  {
    label: __("Document"),
    width: 1,
    prefix: ({ row }) => {
      return h("div", { class: "flex gap-2" }, [
        row.template_title,
        h(
          BListPopover,
          {
            content: row.description,
          },
        )
      ]);
    },
  },
  {
    label: __("Status"),
    prefix({ row }) {
      return h(StatusBadge, { status: rowStatus(row) });
    },
  },
  {
    label: __("Document date"),
    getLabel: ({ row }) => row.document_date ? formatDate(new Date(row.document_date)) : "",
  },
  {
    label: __("Expiry date"),
    getLabel: ({ row }) => row.expiration_date ? formatDate(new Date(row.expiration_date)) : "",
  },
  {
    label: "",
    prefix: ({ row }) => {
      return row.document_name ? h("div", { class: "flex gap-2" }, [
        h(
          BButton,
          {
            to: { name: "Document", params: { id: row.document_name } },
            variant: "soft",
            theme: "blue"
          },
          () => [__("View document")],
        ),
        (row.status == "Expired") && h(BUploadDocumentButton, {
          row: row, onDone: () => {
            resource.reload()
          }
        })
      ]) : h(BUploadDocumentButton, {
        row: row, onDone: () => {
          resource.reload()
        }
      });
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
  cache: ["bookings.ui.api.get_list", "Booking Document Template"],
  doctype: "Booking Document Template",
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
