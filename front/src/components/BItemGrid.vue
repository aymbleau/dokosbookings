<script setup lang="ts">
import { website_item_t } from "../types";

defineProps<{ items: website_item_t[] }>();
</script>

<template>
  <BLayoutGrid class="items-stretch">
    <template v-for="itm in items">
      <BResourceCard :itm="itm" />
    </template>
  </BLayoutGrid>
</template>
