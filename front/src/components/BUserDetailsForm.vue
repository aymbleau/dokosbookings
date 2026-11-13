<script setup lang="ts">
import { BHeader2 } from "@/dokos-ui";
import BGenericForm from "./BGenericForm.vue";
</script>

<template>
  <BHeader2> {{ __("My contact information") }} </BHeader2>
  <BGenericForm url="bookings.ui.api.get_contact_details">
    <template #actions>
      <slot name="actions"></slot>
    </template>
  </BGenericForm>
</template>
