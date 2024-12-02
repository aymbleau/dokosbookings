<script setup lang="ts">
import { useSelectedCustomer } from "@/composables/useCustomer";
import { payment_method_t, Resource } from "@/types";
import { createResource } from "frappe-ui";
import { watchImmediate } from "@vueuse/core";
import BPaymentMethodDisplay from "./BPaymentMethodDisplay.vue";
import BLayoutBasicGrid from "./BLayoutBasicGrid.vue";

const res: Resource<payment_method_t[]> = createResource({
  url: "bookings.ui.api.list_payment_methods",
});
watchImmediate(useSelectedCustomer(), () => res.reload());
</script>

<template>
  <BLayoutBasicGrid v-if="res.data?.length">
    <BPaymentMethodDisplay
      v-bind="pm"
      v-for="pm in res.data"
      @change="res.reload()"
    />
  </BLayoutBasicGrid>
  <div v-else-if="res.loading">
    Chargement…
  </div>
  <div v-else>
    Aucun moyen de paiement enregistré.
  </div>
</template>
