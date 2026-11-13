<script setup lang="ts">
import { BBadge } from "@/dokos-ui";

const props = defineProps<{
  status:
    | "Confirmed"
    | "Not Confirmed"
    | "Open"
    | "Closed"
    | "Completed"
    | "Cancelled";
}>();
</script>

<template>
  <template v-if="!status"></template>
  <BBadge v-else-if="status == 'Cancelled'" theme="red" variant="solid" size="lg">
    {{ __('Cancelled') }}
  </BBadge>
  <!-- <BBadge v-else-if="status == 'Confirmed'" theme="green" variant="solid" size="lg">
    Confirmé
  </BBadge> -->
  <BBadge v-else-if="status == 'Not Confirmed'" theme="orange" variant="solid" size="lg">
    {{ __('Not confirmed') }}
  </BBadge>
  <!-- <BBadge v-else-if="status == 'Open'" theme="blue" variant="solid" size="lg">
    Ouvert
  </BBadge> -->
  <BBadge v-else-if="status == 'Closed'" theme="red" variant="solid" size="lg">
    {{ __('Closed') }}
  </BBadge>
  <BBadge v-else-if="status == 'Completed'" theme="gray" variant="solid" size="lg">
    {{ __('Completed') }}
  </BBadge>
</template>
