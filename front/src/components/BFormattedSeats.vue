<script setup lang="ts">
defineProps<{ n: number; owned: boolean }>();
</script>

<template>
  <template v-if="!n && owned">{{ __('0 seats') }}</template>
  <template v-else-if="!n">{{ __('Unavailable') }}</template>
  <template v-else-if="n == 1">{{ __('1 left') }}</template>
  <template v-else>{{ __('{0} left', [n]) }}</template>
</template>
