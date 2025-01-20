<script setup lang="ts">
defineProps<{
  hidePrice?: boolean;
  isSubscribed?: boolean;
  formattedRate: string;
}>();
</script>

<template>
  <template v-if="isSubscribed">
    {{ "Abonné⋅e" }}
  </template>
  <template v-else-if="formattedRate && !hidePrice">
    <BWithPriceDisplaySuffix>
      {{ formattedRate }}
    </BWithPriceDisplaySuffix>
  </template>
  <template v-else-if="!hidePrice">
    {{ "Gratuit" }}
  </template>
</template>
