<script setup lang="ts">
import BGenericForm from "./BGenericForm.vue";
import BHeader2 from "./BHeader2.vue";
</script>

<template>
  <BHeader2> Mes informations de contact </BHeader2>
  <BGenericForm url="bookings.ui.api.get_contact_details">
    <template #actions>
      <slot name="actions"></slot>
    </template>
  </BGenericForm>
</template>
