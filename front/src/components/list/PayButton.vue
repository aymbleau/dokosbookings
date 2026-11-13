<script setup>
import { createResource } from "frappe-ui";

const props = defineProps({
  doctype: String,
  name: String,
})

const res = createResource({
  url: "bookings.ui.api.get_payment_url",
  method: "POST",
  onSuccess(redirectUrl) {
    window.location.href = redirectUrl;
  }
})
</script>

<template>
  <BButton
    @click="res.submit({ doctype: props.doctype, name: props.name })"
    :loading="res.loading"
    class="shadow"
    size="sm"
    theme="gray"
    variant="solid"
    leading-icon="shopping-cart"
  >
    {{ __("Pay") }}
  </BButton>
</template>
