<script setup lang="ts">
import { useAvailableCustomers, useSelectedCustomer } from "@/composables/useCustomer";
import BGenericForm from "./BGenericForm.vue";
import { BHeader2 } from "@/dokos-ui";
</script>

<template>
  <BHeader2>
    {{ __('Billing information') }}
  </BHeader2>
  <BGenericForm
    url="bookings.ui.api.get_customer_details"
    :params="{ customer: useSelectedCustomer().value }"
    @saved="useAvailableCustomers()"
  />
</template>
