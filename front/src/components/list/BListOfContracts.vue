<script setup lang="ts">
import { formatDateWithYear } from "@/composables/datetime";
import { formatCurrency } from "@/composables/format";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { BButton } from "@/dokos-ui";
import { createListResource } from "frappe-ui";
import { computed, watch } from "vue";
import BCommitmentCard from "./BCommitmentCard.vue";
import CancelContractButton from "./CancelContractButton.vue";
import DownloadLink from "./DownloadLink.vue";
import ListLoading from "./ListLoading.vue";

const isSignable = (doc: any) =>
  doc.status == "Pending" || doc.status == "Pending Signature";

const isCancellable = (doc: any) =>
  doc.status == "Active" && !doc.termination_requested;

const resource = createListResource({
  url: "bookings.ui.api.get_list",
  cache: ["bookings.ui.api.get_list", "Booking Contract"],
  doctype: "Booking Contract",
  fields: "*",
  // ponytail: one page, filtered client-side; paginate if a customer ever holds 100+ contracts
  pageLength: 100,
});

const contracts = computed(() =>
  (resource.data || []).filter((doc: any) => isSignable(doc) || doc.status == "Active"),
);

function getNotice(doc: any) {
  if (isSignable(doc)) return { label: __("To sign"), tone: "orange" as const };
  if (doc.termination_requested) {
    return { label: __("Terminated", null, "Contract or subscription badge"), tone: "gray" as const };
  }
}

function getDescription(doc: any) {
  const start = formatDateWithYear(doc.contract_start_date);
  const end = formatDateWithYear(doc.contract_end_date);
  if (isSignable(doc)) return __("Awaiting your signature.");
  if (doc.termination_requested) return __("Ends on {0}.", [end]);
  return end ? __("Since {0}, until {1}.", [start, end]) : __("Since {0}.", [start]);
}

watch(useSelectedCustomer(), () => resource.reload());
</script>

<template>
  <ListLoading :resource="resource" />
  <BCommitmentCard
    v-for="doc in contracts"
    :key="doc.name"
    :icon="doc.icon"
    placeholder-icon="pen-tool"
    :title="doc.contract_type || doc.name"
    :amount="doc.grand_total ? formatCurrency(doc.grand_total, doc.currency) : undefined"
    :period="doc.recurrence_period"
    :description="getDescription(doc)"
    :notice="getNotice(doc)"
  >
    <DownloadLink :href="doc.print_url" class="text-sm text-gray-700">PDF</DownloadLink>
    <BButton
      v-if="isSignable(doc)"
      theme="primary"
      :to="{ name: 'Contract', params: { id: doc.name } }"
      leading-icon="pen-tool.-rotate-90"
    >
      {{ __("Sign") }}
    </BButton>
    <CancelContractButton v-if="isCancellable(doc)" :name="doc.name" @done="resource.reload()" />
  </BCommitmentCard>
</template>
