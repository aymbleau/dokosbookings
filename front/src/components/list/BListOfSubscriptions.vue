<script setup lang="ts">
import { formatDateWithYear, ymd } from "@/composables/datetime";
import { formatCurrency } from "@/composables/format";
import { usePortalSettings } from "@/composables/settings";
import { useSelectedCustomer } from "@/composables/useCustomer";
import { createListResource } from "frappe-ui";
import { watch } from "vue";
import BCommitmentCard from "./BCommitmentCard.vue";
import CancelSubscriptionButton from "./CancelSubscriptionButton.vue";
import ListLoading from "./ListLoading.vue";

const bps = usePortalSettings();

const resource = createListResource({
  url: "bookings.ui.api.get_list",
  cache: ["bookings.ui.api.get_list", "Subscription"],
  doctype: "Subscription",
  fields: "*",
  pageLength: 100,
});

const isCancellable = (doc: any) =>
  bps.value?.allow_subscription_cancellation &&
  !doc.cancellation_date &&
  doc.current_invoice_end >= ymd(new Date());

function getNotice(doc: any) {
  if (doc.status == "Unpaid") return { label: __("Unpaid"), tone: "red" as const };
  if (doc.cancellation_date) {
    return { label: __("Terminated", null, "Contract or subscription badge"), tone: "gray" as const };
  }
  if (doc.status == "Trial") return { label: __("Trial period"), tone: "orange" as const };
}

function getDescription(doc: any) {
  if (doc.cancellation_date) {
    return __("Ends on {0}.", [formatDateWithYear(doc.cancellation_date)]);
  }
  if (doc.next_invoice_date) {
    return __("Next invoice on {0}.", [formatDateWithYear(doc.next_invoice_date)]);
  }
  if (doc.current_invoice_end) {
    return __("Current period ends on {0}.", [formatDateWithYear(doc.current_invoice_end)]);
  }
}

watch(useSelectedCustomer(), () => resource.reload());
</script>

<template>
  <ListLoading :resource="resource" />
  <BCommitmentCard
    v-for="doc in resource.data"
    :key="doc.name"
    placeholder-icon="repeat"
    :title="doc.title || doc.name"
    :amount="doc.grand_total ? formatCurrency(doc.grand_total, doc.currency) : undefined"
    :period="doc.recurrence_period"
    :description="getDescription(doc)"
    :notice="getNotice(doc)"
  >
    <template v-if="isCancellable(doc)" #default>
      <CancelSubscriptionButton
        :name="doc.name"
        :end-date="doc.current_invoice_end"
        @done="resource.reload()"
      />
    </template>
  </BCommitmentCard>
</template>
