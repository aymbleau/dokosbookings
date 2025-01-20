<script setup lang="ts">
import spritesheet from "../../../bookings/www/images/bookings/icons.svg"
const props = defineProps<{ name: string; }>();
</script>

<template>
  <svg class="size-4" alt="">
    <use :xlink:href="`${spritesheet}#${name.replace(' ', '-').toLowerCase()}`" />
  </svg>
</template>
