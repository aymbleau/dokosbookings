<script setup lang="ts">
import { BBadge, BIcon } from "@/dokos-ui";
defineProps<{
  n: number;
  total: number;
  me: boolean;
}>();
</script>

<template>
  <BBadge size="sm" v-if="me" variant="solid" theme="green">
    {{ __("Registered") }} <BIcon class="size-4 -mt-0.5 -mr-1" name="check" />
  </BBadge>
  <BBadge size="sm" v-else-if="!total" variant="solid" theme="green">
    {{ __("Open") }}
  </BBadge>
  <BBadge size="sm" v-else-if="total && n === total" variant="solid" theme="cyan">
    {{ __("Full ({0})", [total]) }}
  </BBadge>
  <BBadge size="sm" v-else-if="total && n > total" variant="solid" theme="orange">
    {{ __("{0} too many", [n - total]) }}
  </BBadge>
  <BBadge size="sm" v-else-if="total && n < total" variant="solid" theme="purple">
    {{ __("Needs") }} <b>{{ total - n }}</b> <span class="text-[10px] opacity-80">/ {{ total }}</span>
  </BBadge>
  <BBadge size="sm" v-else variant="solid" theme="cyan">
    <b>{{ n }} </b>/ {{ total }}
  </BBadge>
</template>
