<script setup lang="ts">
import { useAvailableCustomers, useSelectedCustomer } from "@/composables/useCustomer";
import BGenericForm from "./BGenericForm.vue";
import BHeader2 from "./BHeader2.vue";
import BTeamSwitcher from "./BTeamSwitcher.vue";
</script>

<template>
  <BHeader2>
    Informations de facturation
    <span class="sr-only"> pour le client : </span>
    <BTeamSwitcher />
  </BHeader2>
  <BGenericForm
    url="bookings.ui.api.get_customer_details"
    :params="{ customer: useSelectedCustomer().value }"
    @saved="useAvailableCustomers()"
  />
</template>
