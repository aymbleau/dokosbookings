<script setup>
import { createResource } from "frappe-ui"

const props = defineProps({
  doctype: String,
  name: String,
})

const res = createResource({
  auto: true,
  url: "bookings.ui.api.get_payment_url",
  method: "POST",
  params: {
    doctype: props.doctype,
    name: props.name,
  },
})
</script>

<template>
  <BButton
    :to="res.data"
    :loading="res.loading"
    :theme="res.error ? 'red' : 'gray'"
    size="sm"
    variant="solid"
    icon-left="shopping-cart"
  >
    <span v-if="res.error">{{ __("Error") }}</span>
    <span v-else>{{ __("Pay") }}</span>
  </BButton>
</template>
