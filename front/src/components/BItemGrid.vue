<script setup lang="ts">
import { website_item_t } from "../types";

defineProps<{ items: website_item_t[] }>();
</script>

<template>
  <div class="grid gap-6 grid-cols-1 md:grid-cols-2 lg:grid-cols-3 xl:grid-cols-4 items-stretch">
    <template v-for="itm in items">
      <BResourceCard :itm="itm" />
    </template>
  </div>
</template>
