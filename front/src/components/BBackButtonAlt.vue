<script setup lang="ts">
import { BButton } from "@/dokos-ui";
</script>

<template>
  <div class="BLayoutPage__negate-padding absolute flex p-1">
    <BButton variant="ghost" size="sm" leading-icon="arrow-left">
      <u>{{ __('Back') }}</u>
    </BButton>
  </div>
</template>
